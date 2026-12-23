import pytest
import requests

from observer.output import OutputTelegram


class FakeResponse:
    """A minimal stand-in for the requests response returned by recorded Bot API calls."""

    status_code = 200
    text = '{"ok": true}'

    def json(self):
        return {'ok': True}


@pytest.fixture
def recorded_posts(monkeypatch):
    """Replace requests.post with a recorder so no real HTTP traffic can happen."""
    posts = []

    def fake_post(url, data=None, proxies=None):
        posts.append({'url': url, 'data': data, 'proxies': proxies})
        return FakeResponse()

    monkeypatch.setattr(requests, 'post', fake_post)
    return posts


@pytest.fixture
def query_recorder(monkeypatch):
    """Factory replacing an output's _query with a recorder, returning the query log."""
    def record(output):
        queries = []

        def fake_query(method, params=None):
            queries.append({'method': method, 'params': params})

        monkeypatch.setattr(output, '_query', fake_query)
        return queries

    return record


def build_output(options, **telegram_options):
    """Install a telegram output section on the injected options and instantiate the plugin."""
    telegram_options.setdefault('token', 'test-token')
    telegram_options.setdefault('targets', [
        {'name': 'main', 'destination': {'rooms': ['1001']}},
    ])
    options['output']['telegram'] = telegram_options
    return OutputTelegram()


def test_api_url_defaults_to_the_public_telegram_api(options, recorded_posts):
    """Without the option configured, Bot API calls go to the public Telegram address."""
    output = build_output(options)
    output._query('sendMessage', {'chat_id': '1001', 'text': 'hi'})
    assert recorded_posts[0]['url'] == 'https://api.telegram.org/bottest-token/sendMessage'


def test_custom_api_url_is_used_as_configured(options, recorded_posts):
    """Requests honour the base URL from the configuration instead of the public one."""
    output = build_output(options, api_url='http://127.0.0.1:8088')
    output._query('getMe')
    assert recorded_posts[0]['url'] == 'http://127.0.0.1:8088/bottest-token/getMe'


@pytest.mark.parametrize('api_url', [
    'https://api.telegram.org',
    'http://127.0.0.1:8088',
    'https://bot.example.com/telegram',
])
def test_standard_path_is_appended_to_any_base_url(options, recorded_posts, api_url):
    """The /bot<token>/<method> path structure is preserved for every configured base URL."""
    output = build_output(options, api_url=api_url)
    output._query('sendMessage', {'chat_id': '1001', 'text': 'hi'})
    assert recorded_posts[0]['url'] == api_url + '/bottest-token/sendMessage'


def test_check_options_defaults_ipv4_to_disabled(options):
    """Configurations without the ipv4 setting initialize with IPv4-only mode off."""
    output = build_output(options)
    assert output._options['ipv4'] is False


def test_send_message_queries_once_per_room(options, query_recorder):
    """Each room of the addressed target receives its own sendMessage call."""
    output = build_output(options, targets=[
        {'name': 'main', 'destination': {'rooms': ['1001', '1002']}},
    ])
    queries = query_recorder(output)
    output.send_message('hello', 'main')
    assert queries == [
        {'method': 'sendMessage', 'params': {
            'chat_id': '1001',
            'text': 'hello',
            'disable_web_page_preview': True,
            'parse_mode': 'HTML',
        }},
        {'method': 'sendMessage', 'params': {
            'chat_id': '1002',
            'text': 'hello',
            'disable_web_page_preview': True,
            'parse_mode': 'HTML',
        }},
    ]


def test_send_message_to_unknown_target_does_not_query(options, query_recorder):
    """Messages addressed to a target the plugin does not define are silently skipped."""
    output = build_output(options)
    queries = query_recorder(output)
    output.send_message('hello', 'nonexistent')
    assert queries == []


def test_target_exists_matches_configured_targets(options):
    """Only target names present in the configuration are recognized."""
    output = build_output(options, targets=[
        {'name': 'main', 'destination': {'rooms': ['1001']}},
        {'name': 'ops', 'destination': {'rooms': ['2001']}},
    ])
    assert output.target_exists('main') is True
    assert output.target_exists('ops') is True
    assert output.target_exists('nonexistent') is False