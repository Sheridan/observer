import time

import pytest

from observer.messagebuffer import MessageBuffer


class FakeDeliveries:
    """A fake delivery hook: records every attempt and fails the destination keys it is told to fail.

    A target's destination keys are derived from its name (`<target>-1`,
    `<target>-2`), so a test can fail one target's delivery without touching
    another's. On a retry the hook delivers to `previously_failed` only, which
    is what the buffer contract requires of every real hook.
    """

    def __init__(self):
        # One entry per hook call: the text, the target name, and the previously failed destinations.
        self.calls = []
        # Destination keys that fail on every attempt they appear in; empty means nothing fails.
        self.failing_destinations = set()

    def __call__(self, text, target_name, previously_failed):
        """Record the attempt and return its destinations that currently fail, first attempts covering every destination."""
        self.calls.append({'text': text, 'target_name': target_name, 'previously_failed': previously_failed})
        destinations = previously_failed if previously_failed is not None else [target_name + '-1', target_name + '-2']
        return [destination for destination in destinations if destination in self.failing_destinations]


@pytest.fixture
def deliveries():
    """A fresh recording fake delivery hook for one test."""
    return FakeDeliveries()


@pytest.fixture
def build_buffer(request, deliveries):
    """Factory constructing buffers over the recording hook; their dispatcher threads stop with the test."""
    buffers = []

    def build(**settings):
        # A long default flush interval keeps the dispatcher thread silent while
        # tests drive `tick()` manually; tests about the thread itself lower it.
        settings.setdefault('flush_interval', 3600)
        settings.setdefault('retry_timeout', 30)
        # Mirrors the spec default; the production default lives in the plugin's options.
        settings.setdefault('separator', '➿')
        buffers.append(MessageBuffer(deliveries, **settings))
        return buffers[-1]

    request.addfinalizer(lambda: [buffer.stop() for buffer in buffers])
    return build


@pytest.fixture
def retry_clock(monkeypatch):
    """A manually advanced monotonic clock so retry deadlines are deterministic."""
    clock = {'now': 1000.0}
    monkeypatch.setattr(time, 'monotonic', lambda: clock['now'])
    return clock


def wait_until(predicate, attempts=500):
    """Poll the predicate with short real sleeps until it holds or the attempts run out; True when it holds."""
    for _ in range(attempts):
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_messages_wait_for_the_flush(deliveries, build_buffer):
    """Arriving messages are held in the buffer and no delivery is attempted for them."""
    buffer = build_buffer()
    buffer.buffer('hello', 'main')
    buffer.buffer('world', 'main')
    assert deliveries.calls == []
    assert buffer.pending_count() == 0


def test_flush_merges_messages_in_arrival_order_with_the_default_separator(deliveries, build_buffer):
    """One flush delivers a single message holding every buffered message in arrival order."""
    buffer = build_buffer()
    buffer.buffer('first', 'main')
    buffer.buffer('second', 'main')
    buffer.tick()
    assert len(deliveries.calls) == 1
    assert deliveries.calls[0]['text'] == 'first\n➿\nsecond'
    assert deliveries.calls[0]['target_name'] == 'main'


def test_flush_uses_the_configured_separator(deliveries, build_buffer):
    """The configured separator string replaces the default between buffered messages."""
    buffer = build_buffer(separator='----')
    buffer.buffer('first', 'main')
    buffer.buffer('second', 'main')
    buffer.tick()
    assert deliveries.calls[0]['text'] == 'first\n----\nsecond'


def test_empty_buffers_make_no_delivery(deliveries, build_buffer):
    """Ticks with nothing buffered make no delivery for any target."""
    buffer = build_buffer()
    buffer.tick()
    buffer.tick()
    assert deliveries.calls == []


def test_flushed_buffer_is_not_sent_twice(deliveries, build_buffer):
    """A target's messages are delivered once: the second tick finds its buffer empty."""
    buffer = build_buffer()
    buffer.buffer('hello', 'main')
    buffer.tick()
    buffer.tick()
    assert len(deliveries.calls) == 1


def test_dispatcher_flushes_at_the_configured_interval(deliveries, build_buffer):
    """Without any manual tick, the dispatcher thread flushes the buffer on its own at flush_interval."""
    buffer = build_buffer(flush_interval=0.05)
    buffer.buffer('hello', 'main')
    assert wait_until(lambda: len(deliveries.calls) == 1)
    assert deliveries.calls[0]['text'] == 'hello'


def test_pending_retry_fires_only_after_the_retry_timeout(deliveries, build_buffer, retry_clock):
    """A failed batch waits the configured retry_timeout seconds, then goes out again."""
    deliveries.failing_destinations.update(['main-1', 'main-2'])
    buffer = build_buffer(retry_timeout=7)
    buffer.buffer('hello', 'main')
    buffer.tick()
    assert buffer.pending_count() == 1

    # The deadline has not passed yet: the tick leaves the pending batch alone.
    buffer.tick()
    assert len(deliveries.calls) == 1

    retry_clock['now'] += 7
    deliveries.failing_destinations.clear()
    buffer.tick()
    assert buffer.pending_count() == 0
    assert deliveries.calls[1]['text'] == 'hello'
    assert deliveries.calls[1]['previously_failed'] == ['main-1', 'main-2']


def test_only_undelivered_destinations_are_retried(deliveries, build_buffer, retry_clock):
    """A partially failed batch is retried for its failed destination only, across repeated failures."""
    deliveries.failing_destinations.add('main-2')
    buffer = build_buffer(retry_timeout=7)
    buffer.buffer('hello', 'main')
    buffer.tick()
    assert buffer.pending_count() == 1

    # The retry fails again for the same destination and stays pending, narrowed to it.
    retry_clock['now'] += 7
    buffer.tick()
    assert buffer.pending_count() == 1
    assert deliveries.calls[1]['previously_failed'] == ['main-2']

    # A healthy hook now delivers the retry; the delivered destination never reappears.
    deliveries.failing_destinations.clear()
    retry_clock['now'] += 7
    buffer.tick()
    assert buffer.pending_count() == 0
    assert deliveries.calls[2]['previously_failed'] == ['main-2']


def test_immediate_delivery_bypasses_the_buffer(deliveries, build_buffer):
    """A message delivered through the immediate path goes out right away and never enters the buffer."""
    buffer = build_buffer()
    buffer.deliver_now('alive', 'main')
    assert len(deliveries.calls) == 1
    assert deliveries.calls[0]['text'] == 'alive'
    buffer.tick()
    assert len(deliveries.calls) == 1


def test_failed_immediate_delivery_enters_the_pending_queue(deliveries, build_buffer, retry_clock):
    """An immediate delivery that fails is kept for retry after retry_timeout seconds."""
    deliveries.failing_destinations.add('main-2')
    buffer = build_buffer(retry_timeout=7)
    buffer.deliver_now('alive', 'main')
    assert buffer.pending_count() == 1

    retry_clock['now'] += 7
    deliveries.failing_destinations.clear()
    buffer.tick()
    assert buffer.pending_count() == 0
    assert deliveries.calls[1]['text'] == 'alive'
    assert deliveries.calls[1]['previously_failed'] == ['main-2']


def test_repeated_delivery_failures_keep_the_dispatcher_alive(deliveries, build_buffer, retry_clock):
    """The dispatcher keeps flushing and retrying through repeated failures instead of dying."""
    deliveries.failing_destinations.update(['main-1', 'main-2'])
    buffer = build_buffer(flush_interval=0.05, retry_timeout=10)
    buffer.buffer('first', 'main')
    assert wait_until(lambda: len(deliveries.calls) == 1)
    assert wait_until(lambda: buffer.pending_count() == 1)

    buffer.buffer('second', 'main')
    assert wait_until(lambda: len(deliveries.calls) == 2)
    assert wait_until(lambda: buffer.pending_count() == 2)

    # After the outage ends, the very same dispatcher thread delivers both retries.
    deliveries.failing_destinations.clear()
    retry_clock['now'] += 10
    assert wait_until(lambda: len(deliveries.calls) == 4)
    assert buffer.pending_count() == 0
    retry_texts = [call['text'] for call in deliveries.calls if call['previously_failed'] is not None]
    assert retry_texts == ['first', 'second']


def test_a_pending_retry_arrives_late_without_disturbing_newer_batches(deliveries, build_buffer, retry_clock):
    """A batch pending retry is still retried after a newer batch delivered, and the newer delivery is not repeated."""
    deliveries.failing_destinations.add('main-2')
    buffer = build_buffer(retry_timeout=10)
    buffer.buffer('old', 'main')
    buffer.tick()
    assert buffer.pending_count() == 1

    deliveries.failing_destinations.clear()
    buffer.buffer('new', 'main')
    buffer.tick()
    new_calls = [call for call in deliveries.calls if call['text'] == 'new']
    assert len(new_calls) == 1
    assert new_calls[0]['previously_failed'] is None

    retry_clock['now'] += 10
    buffer.tick()
    assert buffer.pending_count() == 0
    old_calls = [call for call in deliveries.calls if call['text'] == 'old']
    assert [call['previously_failed'] for call in old_calls] == [None, ['main-2']]
    assert len([call for call in deliveries.calls if call['text'] == 'new']) == 1


def test_a_fresh_buffer_carries_no_pending_state(deliveries, build_buffer):
    """A freshly constructed buffer starts with an empty pending queue: nothing survives a restart."""
    deliveries.failing_destinations.add('main-2')
    buffer = build_buffer()
    buffer.buffer('hello', 'main')
    buffer.tick()
    assert buffer.pending_count() == 1

    restarted = build_buffer()
    assert restarted.pending_count() == 0
    restarted.tick()
    assert len(deliveries.calls) == 1