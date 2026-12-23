import datetime

import pytest
import requests

from observer.outputrouter import OutputRouter


class FakeResponse:
    """A minimal stand-in for the Bot API response returned by recorded posts."""

    status_code = 200
    text = '{"ok": true}'

    def json(self):
        return {'ok': True}


@pytest.fixture
def delivered_posts(monkeypatch):
    """Replace requests.post with a recorder so no real HTTP traffic can happen."""
    posts = []

    def fake_post(url, data=None, proxies=None):
        posts.append(data)
        return FakeResponse()

    monkeypatch.setattr(requests, 'post', fake_post)
    return posts


@pytest.fixture
def router(options, delivered_posts):
    """An OutputRouter wired to one telegram target, with its startup posts recorded."""
    options['output']['telegram'] = {
        'token': 'test-token',
        'targets': [{'name': 'main', 'destination': {'rooms': ['1001']}}],
    }
    return OutputRouter()


def test_render_failure_skips_delivery_and_router_keeps_working(router, delivered_posts, tmp_path):
    """A message that cannot render is skipped without raising, and later messages still deliver."""
    # The startup liveness delivery already happened during router construction.
    posts_after_startup = len(delivered_posts)

    # No template exists anywhere, so this message fails to render and must be skipped silently.
    router.send_message({'rule_name': 'missing', 'timestamp': datetime.datetime.now()}, ['main'])
    assert len(delivered_posts) == posts_after_startup

    # Once a template exists, the very next message renders and delivers as usual.
    templates = tmp_path / 'templates'
    templates.mkdir()
    (templates / 'default.j2').write_text('rendered {{ rule_name }}')
    router.send_message({'rule_name': 'present', 'timestamp': datetime.datetime.now()}, ['main'])
    assert len(delivered_posts) == posts_after_startup + 1
    assert delivered_posts[-1]['text'] == 'rendered present'