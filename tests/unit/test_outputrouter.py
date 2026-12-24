import datetime

import pytest

from observer import familytransport
from observer.outputrouter import OutputRouter


class FakeResponse:
    """A minimal stand-in for the Bot API response returned by recorded posts."""

    status_code = 200
    text = '{"ok": true}'

    def json(self):
        return {'ok': True}


class RecordingSession:
    """A context-managed stand-in for the transport session, recording every post's form fields."""

    def __init__(self, posts):
        # The list every recorded call appends its form fields to.
        self._posts = posts

    def __enter__(self):
        """Enter the context the way a requests session does, yielding the session itself."""
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        """Leave the context; nothing to close and nothing to suppress."""
        return False

    def post(self, url, data=None, proxies=None, timeout=None):
        """Record one call's form fields and answer with the standard success response."""
        self._posts.append(data)
        return FakeResponse()


@pytest.fixture
def delivered_posts(monkeypatch):
    """Replace the transport session factory with a recorder so no real HTTP traffic can happen."""
    posts = []
    monkeypatch.setattr(
        familytransport, 'build_session',
        lambda preferred_protocol: RecordingSession(posts))
    return posts


@pytest.fixture
def router(options, delivered_posts, request):
    """An OutputRouter wired to one telegram target, with its startup posts recorded."""
    options['output']['telegram'] = {
        'token': 'test-token',
        'targets': [{'name': 'main', 'destination': {'rooms': ['1001']}}],
    }
    output = OutputRouter()
    request.addfinalizer(lambda: [plugin_output.stop() for plugin_output in output._outputs])
    return output


def test_startup_sends_the_liveness_message_immediately(router, delivered_posts):
    """The liveness request is issued during OutputRouter construction, not deferred to a flush."""
    assert len(delivered_posts) == 1
    assert 'I am alive' in delivered_posts[0]['text']


def test_render_failure_skips_delivery_and_router_keeps_working(router, delivered_posts, tmp_path):
    """A message that cannot render is skipped without raising, and later messages still deliver."""
    # The startup liveness delivery already happened during router construction.
    posts_after_startup = len(delivered_posts)

    # No template exists anywhere, so this message fails to render and must be skipped silently.
    router.send_message({'rule_name': 'missing', 'timestamp': datetime.datetime.now()}, ['main'])
    assert len(delivered_posts) == posts_after_startup

    # Once a template exists, the very next message renders and reaches the output's buffer
    # instead of going out immediately; the flush then delivers it as usual.
    templates = tmp_path / 'templates'
    templates.mkdir()
    (templates / 'default.j2').write_text('rendered {{ rule_name }}')
    router.send_message({'rule_name': 'present', 'timestamp': datetime.datetime.now()}, ['main'])
    assert len(delivered_posts) == posts_after_startup
    router._outputs[0]._buffer.tick()
    assert len(delivered_posts) == posts_after_startup + 1
    assert delivered_posts[-1]['text'] == 'rendered present'