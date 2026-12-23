"""Asynchronous message buffering mechanics for output plugins.

A buffering output owns one MessageBuffer and delegates its `send_message` to
`buffer()` and its `send_immediate` to `deliver_now()`. The buffer holds the
rendered messages per target, merges each target's waiting messages into one
delivery joined with the separator on its own line, retries undelivered batches
after `retry_timeout` seconds, and never blocks the calling thread on delivery.

Delivery hook contract: the buffer calls `deliver(text, target_name,
previously_failed)` for every delivery attempt and expects two things from the
implementation. It returns the list of undelivered destination keys for that
attempt — destination keys are opaque to the buffer (telegram passes chat room
ids, a file output could pass file paths); on a first attempt
`previously_failed` is None and the hook delivers to all of the target's
destinations, on a retry it holds exactly the keys the hook reported as
undelivered last time and the hook delivers to those only, so delivered
destinations never receive the message twice. It never raises: delivery
failures are reported inside the hook implementation (status lines, logging),
which keeps them non-fatal for the buffer, its dispatcher, and every other
output.

Locking rules: one lock guards the per-target buffers and the pending batch
queue. The delivery hook is always called outside that lock, so the hook may
acquire its own locks (telegram takes its token-cursor lock inside the hook)
without deadlocking the dispatcher.
"""

import threading
import time


class MessageBuffer:
    """Per-target message buffers, the dispatcher thread, and the pending retry queue."""

    def __init__(self, deliver, flush_interval, retry_timeout, separator):
        # The delivery hook called for every attempt; see the module docstring.
        self._deliver = deliver
        # Seconds between two dispatcher passes that flush the non-empty buffers.
        self._flush_interval = flush_interval
        # Seconds an undelivered batch waits before its next retry attempt.
        self._retry_timeout = retry_timeout
        # Separator line placed between the messages merged into one delivery.
        self._separator = separator
        # Guards the per-target buffers and the pending queue; the delivery hook
        # is never called while it is held.
        self._lock = threading.Lock()
        # Rendered messages awaiting their target's next flush, keyed by target name.
        self._buffers = {}
        # Batches with undelivered destinations, each kept with its text, target
        # name, undelivered destination keys, and the monotonic timestamp when it
        # becomes due for another retry; never persisted.
        self._pending_batches = []
        # Ends the dispatcher loop between ticks when stop() is called.
        self._stop_event = threading.Event()
        self._dispatcher = threading.Thread(target=self._dispatch_loop, daemon=True)
        self._dispatcher.start()

    def buffer(self, msg, target_name):
        """Hold a message for the target until its next flush; no delivery happens yet."""
        with self._lock:
            self._buffers.setdefault(target_name, []).append(msg)

    def deliver_now(self, text, target_name):
        """Deliver a message right away without entering the buffer; its undelivered destinations enter the pending queue."""
        self._deliver_or_queue(text, target_name, None)

    def tick(self):
        """One dispatcher pass: retry the pending batches whose deadline passed, then flush every non-empty buffer."""
        self._retry_pending_batches()
        for target_name in self._buffered_target_names():
            self._flush_target(target_name)

    def stop(self):
        """Signal the dispatcher to end after its current tick and wait for it to finish."""
        self._stop_event.set()
        self._dispatcher.join(timeout=5)

    def pending_count(self):
        """The number of batches currently kept for retry."""
        with self._lock:
            return len(self._pending_batches)

    def _dispatch_loop(self):
        """Tick once per flush interval; the daemon flag ends the thread together with the process."""
        while not self._stop_event.wait(self._flush_interval):
            self.tick()

    def _buffered_target_names(self):
        """Names of the targets that currently hold buffered messages."""
        with self._lock:
            return [name for name, messages in self._buffers.items() if messages]

    def _flush_target(self, target_name):
        """Merge one target's buffered messages in arrival order and deliver them as one message."""
        with self._lock:
            messages = self._buffers.pop(target_name, [])
        if not messages:
            return
        merged = ('\n{0}\n'.format(self._separator)).join(messages)
        self._deliver_or_queue(merged, target_name, None)

    def _deliver_or_queue(self, text, target_name, previously_failed):
        """Deliver one message and keep its undelivered destinations for a later retry."""
        failed_destinations = self._deliver(text, target_name, previously_failed)
        if failed_destinations:
            self._queue_for_retry(text, target_name, failed_destinations)

    def _queue_for_retry(self, text, target_name, failed_destinations):
        """Keep a message with undelivered destinations for a later retry tick."""
        with self._lock:
            self._pending_batches.append({
                'text': text,
                'target_name': target_name,
                'destinations': list(failed_destinations),
                'deadline': time.monotonic() + self._retry_timeout,
            })
        print('Delivery to destinations {0} failed; the message is kept for retry'.format(failed_destinations))

    def _retry_pending_batches(self):
        """Re-deliver the pending batches whose deadline has passed, oldest first."""
        now = time.monotonic()
        with self._lock:
            due_batches = [batch for batch in self._pending_batches if batch['deadline'] <= now]
            self._pending_batches = [batch for batch in self._pending_batches if batch['deadline'] > now]
        for batch in due_batches:
            failed_destinations = self._deliver(batch['text'], batch['target_name'], batch['destinations'])
            if failed_destinations:
                self._requeue_failed_batch(batch, failed_destinations)

    def _requeue_failed_batch(self, batch, failed_destinations):
        """Reschedule a pending batch that failed again, keeping only its undelivered destinations."""
        with self._lock:
            batch['destinations'] = failed_destinations
            batch['deadline'] = time.monotonic() + self._retry_timeout
            self._pending_batches.append(batch)