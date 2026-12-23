import requests
from observer.output.base import OutputPlugin
from observer import st

import socket
import threading
import time
import requests.packages.urllib3.util.connection as urllib3_cn

# Base address of the public Telegram Bot API, used when `api_url` is not configured.
DEFAULT_API_URL = 'https://api.telegram.org'

# Seconds between two dispatcher flush ticks when `flush_interval` is not configured.
DEFAULT_FLUSH_INTERVAL = 40

# Seconds a fully failed batch waits before its next retry when `retry_timeout` is not configured.
DEFAULT_RETRY_TIMEOUT = 30

# Separator line placed between buffered messages inside one merged batch.
DEFAULT_SEPARATOR = '➿'


def allowed_gai_family():
    family = socket.AF_INET # force IPv4
    return family


class OutputTelegram(OutputPlugin):
    def __init__(self):
        OutputPlugin.__init__(self, 'telegram')
        if self._options['ipv4']:
            self.set_ipv4_only()
        # Guards the rotation cursor and the per-target buffers, which are shared
        # between input threads, the startup liveness send, and the dispatcher thread.
        self._lock = threading.Lock()
        # Normalized bot tokens and the in-memory round-robin cursor over them;
        # the cursor starts at the first token on every restart and is not persisted.
        self._tokens = self._options['tokens']
        self._token_cursor = 0
        # Flush period, retry timeout, and merge separator read once from the configuration.
        self._flush_interval = self._options['flush_interval']
        self._retry_timeout = self._options['retry_timeout']
        self._separator = self._options['separator']
        # Rendered messages awaiting their target's flush, keyed by target name.
        self._buffers = {}
        # Batches that failed on every bot, each kept with its text, undelivered rooms,
        # and the monotonic timestamp when it becomes due for another retry; never persisted.
        self._pending_batches = []
        # Ends the dispatcher loop between ticks when stop() is called.
        self._stop_event = threading.Event()
        self._dispatcher = threading.Thread(target=self._dispatch_loop, daemon=True)
        self._dispatcher.start()

    def check_options(self):
        """Default the optional settings and normalize the bot token list so configurations start normally."""
        if 'ipv4' not in self._options:
            self._options['ipv4'] = False
        if 'api_url' not in self._options:
            self._options['api_url'] = DEFAULT_API_URL
        # A single `token` stays valid as a one-entry list; `tokens` wins when both are set.
        if 'tokens' not in self._options and 'token' in self._options:
            self._options['tokens'] = [self._options['token']]
        if not self._options.get('tokens'):
            raise ValueError("telegram output requires a 'token' or a non-empty 'tokens' list")
        if 'flush_interval' not in self._options:
            self._options['flush_interval'] = DEFAULT_FLUSH_INTERVAL
        if 'retry_timeout' not in self._options:
            self._options['retry_timeout'] = DEFAULT_RETRY_TIMEOUT
        if 'separator' not in self._options:
            self._options['separator'] = DEFAULT_SEPARATOR

    def set_ipv4_only(self):
        urllib3_cn.allowed_gai_family = allowed_gai_family

    def stop(self):
        """Signal the dispatcher to end after its current tick and wait for it to finish."""
        self._stop_event.set()
        self._dispatcher.join(timeout=5)

    def _next_token(self):
        """Return the token for the next Bot API call and advance the round-robin cursor."""
        with self._lock:
            token = self._tokens[self._token_cursor]
            self._token_cursor = (self._token_cursor + 1) % len(self._tokens)
        return token

    def _query(self, method, params=None):
        """Call a Bot API method with the next rotating token, reporting failures; True when the API accepted the call."""
        url = '{0}/bot{1}/{2}'.format(self._options['api_url'], self._next_token(), method)
        try:
            st.ST.debugger().print('Sending', params)
            r = requests.post(url, data=params, proxies=st.ST.proxy().requests_proxy())
            if r.status_code == 200:
                st.ST.debugger().print('Api return:', r.json())
                return True
            print('API returned status {0}: {1}'.format(r.status_code, r.text))
        except Exception as e:
            print('Exception {0}'.format(e))
        return False

    def _rooms_for(self, target_name):
        """The chat rooms configured for a target, or None when no target has that name."""
        for target in self._options['targets']:
            if target['name'] == target_name:
                return target['destination']['rooms']
        return None

    def _dispatch_loop(self):
        """Tick once per flush interval; the daemon flag ends the thread together with the process."""
        while not self._stop_event.wait(self._flush_interval):
            self._tick()

    def _tick(self):
        """One dispatcher pass: retry due pending batches, then flush every non-empty buffer."""
        self._retry_pending_batches()
        for target_name in self._buffered_target_names():
            self._flush_target(target_name)

    def _buffered_target_names(self):
        """Names of the targets that currently hold buffered messages."""
        with self._lock:
            return [name for name, messages in self._buffers.items() if messages]

    def _flush_target(self, target_name):
        """Merge one target's buffered messages in arrival order and deliver them to its rooms."""
        with self._lock:
            messages = self._buffers.pop(target_name, [])
        if not messages:
            return
        merged = ('\n{0}\n'.format(self._separator)).join(messages)
        self._deliver_or_queue(merged, self._rooms_for(target_name))

    def _deliver_or_queue(self, text, rooms):
        """Deliver one message to its rooms; rooms failing on every bot enter the pending queue."""
        failed_rooms = self._deliver_batch(text, rooms)
        if failed_rooms:
            self._queue_for_retry(text, failed_rooms)

    def _deliver_batch(self, text, rooms):
        """Send one text to every room, trying each bot once per room; return the rooms that failed on all bots."""
        failed_rooms = []
        for room in rooms:
            if not self._deliver_to_room(text, room):
                failed_rooms.append(room)
        return failed_rooms

    def _deliver_to_room(self, text, room):
        """Try sendMessage to one room through the rotating tokens, exactly one attempt per token."""
        params = {
            'chat_id': room,
            'text': text,
            'disable_web_page_preview': True,
            'parse_mode': 'HTML',
        }
        # One attempt per configured token; _query selects the token and advances the cursor per call.
        for _ in self._tokens:
            if self._query('sendMessage', params):
                return True
        return False

    def _queue_for_retry(self, text, rooms):
        """Keep a message that failed on every bot for a later retry tick."""
        with self._lock:
            self._pending_batches.append({
                'text': text,
                'rooms': list(rooms),
                'deadline': time.monotonic() + self._retry_timeout,
            })
        print('Delivery to rooms {0} failed on every bot; the message is kept for retry'.format(rooms))

    def _retry_pending_batches(self):
        """Re-deliver the pending batches whose deadline has passed, oldest first."""
        now = time.monotonic()
        with self._lock:
            due_batches = [batch for batch in self._pending_batches if batch['deadline'] <= now]
            self._pending_batches = [batch for batch in self._pending_batches if batch['deadline'] > now]
        for batch in due_batches:
            failed_rooms = self._deliver_batch(batch['text'], batch['rooms'])
            if failed_rooms:
                self._requeue_failed_batch(batch, failed_rooms)

    def _requeue_failed_batch(self, batch, failed_rooms):
        """Reschedule a pending batch that failed again, keeping only its undelivered rooms."""
        with self._lock:
            batch['rooms'] = failed_rooms
            batch['deadline'] = time.monotonic() + self._retry_timeout
            self._pending_batches.append(batch)

    def send_message(self, msg, target_name):
        """Buffer a rendered message for the target; it reaches the Bot API on the next flush."""
        rooms = self._rooms_for(target_name)
        if rooms is None:
            return
        with self._lock:
            self._buffers.setdefault(target_name, []).append(msg)

    def send_immediate(self, msg, target_name):
        """Deliver a message to the target's rooms right away, bypassing the buffer."""
        rooms = self._rooms_for(target_name)
        if rooms is None:
            return
        self._deliver_or_queue(msg, rooms)