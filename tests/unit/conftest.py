import pytest

from observer import st


@pytest.fixture
def options(tmp_path):
    """A fresh options dict, injected into the shared singleton for one test.

    Plugins read their configuration through `st.ST.options()`, so tests tweak
    the yielded dict instead of touching `sys.argv`. The singleton's private
    attributes are poked on purpose — no production test-seam API exists. The
    previously held state is restored afterwards, so cached singletons built
    from the injected options never leak into other tests.
    """
    injected = {
        'debug': False,
        'proxy': {'enabled': False},
        'input': {},
        'output': {},
        'formatter': {'templates_path': str(tmp_path / 'templates')},
        'session_storage': {'storage_folder': str(tmp_path / 'storage')},
    }
    previous_options = st.ST._options
    previous_debugger = st.ST._debugger
    previous_proxy = st.ST._proxy
    st.ST._options = injected
    st.ST._debugger = None
    st.ST._proxy = None
    yield injected
    st.ST._options = previous_options
    st.ST._debugger = previous_debugger
    st.ST._proxy = previous_proxy


class FakeOutputRouter:
    """A test double for OutputRouter that records deliveries instead of sending them."""

    def __init__(self):
        # One entry per send_message call: the message dict and the target names.
        self.deliveries = []

    def send_message(self, message, targets):
        """Record the delivery instead of rendering and sending it."""
        self.deliveries.append({'message': message, 'targets': targets})


@pytest.fixture
def fake_router():
    """A recording fake output router for tests that trigger message delivery."""
    return FakeOutputRouter()