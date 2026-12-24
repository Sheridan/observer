import time

import pytest

from observer import familytransport
from observer.output import OutputTelegram


class FakeResponse:
    """A minimal stand-in for the requests response returned by recorded Bot API calls."""

    status_code = 200
    text = '{"ok": true}'

    def json(self):
        return {'ok': True}


class RecordingSession:
    """A context-managed stand-in for the transport session, recording every post it receives."""

    def __init__(self, posts, preferred_protocol):
        # The list every recorded call appends its request dict to.
        self._posts = posts
        # The address-family preference the output asked the transport for.
        self._preferred_protocol = preferred_protocol

    def __enter__(self):
        """Enter the context the way a requests session does, yielding the session itself."""
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        """Leave the context; nothing to close and nothing to suppress."""
        return False

    def post(self, url, data=None, proxies=None, timeout=None):
        """Record one call and answer with the standard success response."""
        self._posts.append({
            'url': url,
            'data': data,
            'proxies': proxies,
            'timeout': timeout,
            'preferred_protocol': self._preferred_protocol,
        })
        return FakeResponse()


@pytest.fixture
def recorded_posts(monkeypatch):
    """Replace the transport session factory with a recorder so no real HTTP traffic can happen."""
    posts = []
    monkeypatch.setattr(
        familytransport, 'build_session',
        lambda preferred_protocol: RecordingSession(posts, preferred_protocol))
    return posts


@pytest.fixture
def query_recorder(monkeypatch):
    """Factory replacing an output's _query with a recorder, returning the query log."""
    def record(output):
        queries = []

        def fake_query(method, params=None):
            queries.append({'method': method, 'params': params})
            return True

        monkeypatch.setattr(output, '_query', fake_query)
        return queries

    return record


class ControllableBotApi:
    """A switchable fake Bot API: records every call and fails chosen tokens, rooms, or all of them."""

    def __init__(self):
        # One entry per recorded call: the request URL, its form fields, and its proxies.
        self.calls = []
        # Tokens whose calls raise a transport error; empty means no token fails.
        self.failing_tokens = set()
        # Rooms whose calls raise a transport error; empty means no room fails.
        self.failing_rooms = set()
        # When set, every call raises regardless of its token or room.
        self.fail_everything = False

    def handle(self, url, data=None, proxies=None):
        self.calls.append({'url': url, 'data': data, 'proxies': proxies})
        chat_id = data.get('chat_id') if data else None
        if self.fail_everything or bot_token_in_url(url) in self.failing_tokens or chat_id in self.failing_rooms:
            raise ConnectionError('fake Bot API failure')
        return FakeResponse()


class BotApiSession:
    """A context-managed fake transport session routing every post through a ControllableBotApi."""

    def __init__(self, bot_api):
        # The fake Bot API that records the calls and decides which ones fail.
        self._bot_api = bot_api

    def __enter__(self):
        """Enter the context the way a requests session does, yielding the session itself."""
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        """Leave the context; nothing to close and nothing to suppress."""
        return False

    def post(self, url, data=None, proxies=None, timeout=None):
        """Route one call to the fake Bot API, which may raise to simulate a transport failure."""
        return self._bot_api.handle(url, data, proxies)


@pytest.fixture
def bot_api(monkeypatch):
    """A fake Bot API whose failures tests can switch on and off between dispatcher ticks."""
    api = ControllableBotApi()
    monkeypatch.setattr(
        familytransport, 'build_session',
        lambda preferred_protocol: BotApiSession(api))
    return api


@pytest.fixture
def retry_clock(monkeypatch):
    """A manually advanced monotonic clock so retry deadlines are deterministic."""
    clock = {'now': 1000.0}
    monkeypatch.setattr(time, 'monotonic', lambda: clock['now'])
    return clock


@pytest.fixture
def build_output(request):
    """Factory instantiating a telegram output; its dispatcher thread stops with the test."""
    outputs = []

    def build(options, **telegram_options):
        telegram_options.setdefault('token', 'test-token')
        telegram_options.setdefault('targets', [
            {'name': 'main', 'destination': {'rooms': ['1001']}},
        ])
        options['output']['telegram'] = telegram_options
        output = OutputTelegram()
        outputs.append(output)
        return output

    request.addfinalizer(lambda: [output.stop() for output in outputs])
    return build


def bot_token_in_url(url):
    """The bot token carried by a Bot API URL of the form <base>/bot<token>/<method>."""
    return url.split('/bot', 1)[1].split('/', 1)[0]


def wait_for_recorded_posts(posts, count, timeout=5.0):
    """Poll the recorded posts until the expected count arrives; True when it does."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if len(posts) >= count:
            return True
        time.sleep(0.01)
    return False


def wait_until(predicate, attempts=500):
    """Poll the predicate with short real sleeps until it holds or the attempts run out; True when it holds.

    Unlike wait_for_recorded_posts it does not read the monotonic clock, so it
    stays bounded while the retry_clock fixture has that clock patched.
    """
    for _ in range(attempts):
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_api_url_defaults_to_the_public_telegram_api(options, recorded_posts, build_output):
    """Without the option configured, Bot API calls go to the public Telegram address."""
    output = build_output(options)
    output._query('sendMessage', {'chat_id': '1001', 'text': 'hi'})
    assert recorded_posts[0]['url'] == 'https://api.telegram.org/bottest-token/sendMessage'


def test_custom_api_url_is_used_as_configured(options, recorded_posts, build_output):
    """Requests honour the base URL from the configuration instead of the public one."""
    output = build_output(options, api_url='http://127.0.0.1:8088')
    output._query('getMe')
    assert recorded_posts[0]['url'] == 'http://127.0.0.1:8088/bottest-token/getMe'


@pytest.mark.parametrize('api_url', [
    'https://api.telegram.org',
    'http://127.0.0.1:8088',
    'https://bot.example.com/telegram',
])
def test_standard_path_is_appended_to_any_base_url(options, recorded_posts, build_output, api_url):
    """The /bot<token>/<method> path structure is preserved for every configured base URL."""
    output = build_output(options, api_url=api_url)
    output._query('sendMessage', {'chat_id': '1001', 'text': 'hi'})
    assert recorded_posts[0]['url'] == api_url + '/bottest-token/sendMessage'


def test_query_builds_the_session_with_the_configured_preferred_protocol(options, recorded_posts, build_output):
    """Bot API calls dial through a transport session carrying the configured preferred_protocol."""
    output = build_output(options, preferred_protocol='ipv4')
    output._query('getMe')
    assert recorded_posts[0]['preferred_protocol'] == 'ipv4'


def test_query_bounds_the_connect_phase_and_never_bounds_the_read(options, recorded_posts, build_output):
    """Bot API calls pass a bounded connect timeout with an unbounded read timeout."""
    output = build_output(options)
    output._query('getMe')
    assert recorded_posts[0]['timeout'] == (5, None)


def test_preferred_protocol_defaults_to_ipv6(options, build_output):
    """Configurations without the preferred_protocol setting initialize with the IPv6 preference."""
    output = build_output(options)
    assert output._options['preferred_protocol'] == 'ipv6'


@pytest.mark.parametrize('preferred_protocol', ['IPv6', 'v6', 'dual', ''])
def test_invalid_preferred_protocol_fails_startup_with_a_clear_message(options, build_output, preferred_protocol):
    """A preferred_protocol value outside ipv6/ipv4 refuses startup and names the value together with the accepted ones."""
    with pytest.raises(ValueError, match="accepts 'ipv6' or 'ipv4', got '{0}'".format(preferred_protocol)):
        build_output(options, preferred_protocol=preferred_protocol)


@pytest.mark.parametrize('ipv4_value', [True, False])
def test_removed_ipv4_key_fails_startup_pointing_at_preferred_protocol(options, build_output, ipv4_value):
    """A configuration still defining the removed ipv4 key refuses startup, whatever its value, and points at preferred_protocol."""
    with pytest.raises(ValueError, match="no longer supports the 'ipv4' option"):
        build_output(options, ipv4=ipv4_value)


def test_single_token_config_normalizes_to_a_one_entry_list(options, build_output):
    """A single `token` stays valid and behaves as a one-entry token list."""
    output = build_output(options, token='solo-token')
    assert output._options['tokens'] == ['solo-token']


def test_tokens_list_config_is_used_as_configured(options, build_output):
    """A `tokens` list is accepted and kept as the output's token list."""
    output = build_output(options, tokens=['token-a', 'token-b'])
    assert output._options['tokens'] == ['token-a', 'token-b']


def test_tokens_list_wins_when_both_token_options_are_set(options, build_output):
    """With both options present, `tokens` is preferred over the single `token`."""
    output = build_output(options, token='single-token', tokens=['token-a', 'token-b'])
    assert output._options['tokens'] == ['token-a', 'token-b']


def test_missing_token_options_fail_startup_with_a_clear_message(options):
    """Without any token the output refuses to start and says what is missing."""
    options['output']['telegram'] = {'targets': []}
    with pytest.raises(ValueError, match="requires a 'token' or a non-empty 'tokens' list"):
        OutputTelegram()


def test_consecutive_calls_rotate_tokens(options, recorded_posts, build_output):
    """Every Bot API call advances the round-robin cursor over the token list."""
    output = build_output(options, tokens=['token-a', 'token-b'])
    for _ in range(3):
        output._query('getMe')
    assert [bot_token_in_url(post['url']) for post in recorded_posts] == ['token-a', 'token-b', 'token-a']


def test_fresh_plugin_starts_rotation_at_the_first_token(options, recorded_posts, build_output):
    """A newly constructed plugin begins rotating from the first configured token."""
    output = build_output(options, tokens=['token-a', 'token-b'])
    output._query('getMe')
    assert bot_token_in_url(recorded_posts[0]['url']) == 'token-a'


def test_send_message_buffers_without_any_api_call(options, recorded_posts, build_output):
    """An arriving message only enters the target's buffer; no Bot API request happens."""
    output = build_output(options)
    output.send_message('hello', 'main')
    output.send_message('world', 'main')
    assert recorded_posts == []


def test_flush_sends_one_merged_message_per_room(options, query_recorder, build_output):
    """A flush joins the buffered messages and sends one request per room of the target."""
    output = build_output(options, targets=[
        {'name': 'main', 'destination': {'rooms': ['1001', '1002']}},
    ])
    queries = query_recorder(output)
    output.send_message('first', 'main')
    output.send_message('second', 'main')
    assert queries == []
    output._buffer.tick()
    assert queries == [
        {'method': 'sendMessage', 'params': {
            'chat_id': '1001',
            'text': 'first\n➿\nsecond',
            'disable_web_page_preview': True,
            'parse_mode': 'HTML',
        }},
        {'method': 'sendMessage', 'params': {
            'chat_id': '1002',
            'text': 'first\n➿\nsecond',
            'disable_web_page_preview': True,
            'parse_mode': 'HTML',
        }},
    ]


def test_flush_uses_the_configured_separator(options, query_recorder, build_output):
    """The configured separator string replaces the default between buffered messages."""
    output = build_output(options, separator='----')
    queries = query_recorder(output)
    output.send_message('first', 'main')
    output.send_message('second', 'main')
    output._buffer.tick()
    assert queries[0]['params']['text'] == 'first\n----\nsecond'


def test_dispatcher_flushes_at_the_configured_interval(options, recorded_posts, build_output):
    """The dispatcher thread flushes on its own at the configured flush_interval."""
    output = build_output(options, flush_interval=0.05)
    output.send_message('hello', 'main')
    assert wait_for_recorded_posts(recorded_posts, 1)
    assert recorded_posts[0]['data']['text'] == 'hello'


def test_empty_buffers_are_not_sent(options, recorded_posts, build_output):
    """Ticks with nothing buffered make no Bot API request for any target."""
    output = build_output(options)
    output._buffer.tick()
    output._buffer.tick()
    assert recorded_posts == []


def test_flushed_buffer_is_not_sent_twice(options, recorded_posts, build_output):
    """A target's messages are delivered once: the second tick finds its buffer empty."""
    output = build_output(options)
    output.send_message('hello', 'main')
    output._buffer.tick()
    output._buffer.tick()
    assert len(recorded_posts) == 1


def test_send_immediate_bypasses_the_buffer(options, recorded_posts, build_output):
    """An immediately delivered message goes out right away and never enters the buffer."""
    output = build_output(options)
    output.send_immediate('alive', 'main')
    assert len(recorded_posts) == 1
    assert recorded_posts[0]['data']['text'] == 'alive'
    output._buffer.tick()
    assert len(recorded_posts) == 1


def test_messages_to_unknown_targets_are_not_buffered(options, recorded_posts, build_output):
    """Messages addressed to a target the plugin does not define are silently skipped."""
    output = build_output(options)
    output.send_message('hello', 'nonexistent')
    output._buffer.tick()
    assert recorded_posts == []


def test_target_exists_matches_configured_targets(options, build_output):
    """Only target names present in the configuration are recognized."""
    output = build_output(options, targets=[
        {'name': 'main', 'destination': {'rooms': ['1001']}},
        {'name': 'ops', 'destination': {'rooms': ['2001']}},
    ])
    assert output.target_exists('main') is True
    assert output.target_exists('ops') is True
    assert output.target_exists('nonexistent') is False


def test_delivery_falls_back_to_the_next_bot(options, bot_api, build_output):
    """When one token's call fails, the same message goes out through the next token, once each."""
    bot_api.failing_tokens.add('token-a')
    output = build_output(options, tokens=['token-a', 'token-b'])
    output.send_immediate('hello', 'main')
    assert [bot_token_in_url(call['url']) for call in bot_api.calls] == ['token-a', 'token-b']
    assert bot_api.calls[1]['data']['text'] == 'hello'
    assert output._buffer.pending_count() == 0


def test_a_fully_failed_delivery_tries_every_token_once_without_repeats(options, bot_api, build_output):
    """With all bots failing, the attempt stops after the last token and never repeats one."""
    bot_api.fail_everything = True
    output = build_output(options, tokens=['token-a', 'token-b', 'token-c'])
    output.send_message('hello', 'main')
    output._buffer.tick()
    assert [bot_token_in_url(call['url']) for call in bot_api.calls] == ['token-a', 'token-b', 'token-c']
    assert output._buffer.pending_count() == 1


def test_pending_batch_is_retried_only_after_the_retry_timeout(options, bot_api, retry_clock, build_output):
    """A failed batch waits retry_timeout seconds, then goes out through the rotation again."""
    bot_api.fail_everything = True
    output = build_output(options, tokens=['token-a', 'token-b'], retry_timeout=30)
    output.send_message('hello', 'main')
    output._buffer.tick()
    assert len(bot_api.calls) == 2

    # The deadline has not passed yet: the tick leaves the pending batch alone.
    output._buffer.tick()
    assert len(bot_api.calls) == 2

    retry_clock['now'] += 30
    bot_api.fail_everything = False
    output._buffer.tick()
    assert [bot_token_in_url(call['url']) for call in bot_api.calls[2:]] == ['token-a']
    assert output._buffer.pending_count() == 0


def test_a_partially_failed_batch_is_retried_to_its_failed_room_only(options, bot_api, retry_clock, build_output):
    """A batch that failed for one room is retried to that room only: the delivered room never gets a duplicate."""
    bot_api.failing_rooms.add('1002')
    output = build_output(options, targets=[
        {'name': 'main', 'destination': {'rooms': ['1001', '1002']}},
    ])
    output.send_message('hello', 'main')
    output._buffer.tick()
    # The flush reaches both rooms; only room 1002's failure stays pending.
    assert [call['data']['chat_id'] for call in bot_api.calls] == ['1001', '1002']
    assert output._buffer.pending_count() == 1

    # With the API healthy again, the retry goes only to the failed room.
    bot_api.failing_rooms.clear()
    retry_clock['now'] += 30
    output._buffer.tick()
    assert [call['data']['chat_id'] for call in bot_api.calls] == ['1001', '1002', '1002']
    assert output._buffer.pending_count() == 0


def test_pending_batches_are_not_persisted_across_restarts(options, bot_api, build_output):
    """A freshly constructed output starts with an empty pending queue: nothing survives a restart."""
    bot_api.fail_everything = True
    output = build_output(options)
    output.send_message('hello', 'main')
    output._buffer.tick()
    assert output._buffer.pending_count() == 1
    restarted = build_output(options)
    assert restarted._buffer.pending_count() == 0


def test_total_api_outage_never_kills_buffering_or_the_dispatcher(options, bot_api, retry_clock, build_output):
    """Failing Bot API calls are reported without killing the dispatcher; delivery resumes after the outage."""
    bot_api.fail_everything = True
    # A short flush interval makes the dispatcher thread itself do every flush
    # and retry, so the test observes the thread surviving the whole outage.
    output = build_output(options, flush_interval=0.05)
    output.send_message('first', 'main')
    assert wait_until(lambda: len(bot_api.calls) == 1)
    assert wait_until(lambda: output._buffer.pending_count() == 1)

    output.send_message('second', 'main')
    assert wait_until(lambda: len(bot_api.calls) == 2)
    assert wait_until(lambda: output._buffer.pending_count() == 2)

    # After the outage ends, the very same dispatcher thread delivers both retries.
    bot_api.fail_everything = False
    retry_clock['now'] += 30
    assert wait_until(lambda: len(bot_api.calls) == 4)
    assert output._buffer.pending_count() == 0
    assert {call['data']['text'] for call in bot_api.calls} == {'first', 'second'}