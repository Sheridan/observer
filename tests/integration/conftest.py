import http.server
import json
import os
import socket
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs

import pytest
import requests
import yaml

# Repository root and source tree the observer subprocess is launched from.
REPOSITORY_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SOURCE_PATH = os.path.join(REPOSITORY_ROOT, 'src')

# Suffix of the Bot API path used for message deliveries, to filter recorded posts.
SEND_MESSAGE_SUFFIX = '/sendMessage'

# Prefix of the path segment that carries the bot token: /bot<token>/<method>.
TOKEN_PATH_PREFIX = 'bot'

# Answer served by the pseudo Bot API until a test switches it to something else.
DEFAULT_RESPONSE = (200, b'{"ok": true, "result": {"message_id": 1}}')

# Answer body served for a non-200 status without an explicit body.
FAILURE_RESPONSE_BODY = b'{"ok": false, "description": "pseudo Bot API failure"}'

# Bot token in generated configs; the pseudo Bot API accepts any token.
FAKE_BOT_TOKEN = 'integration-test-token'

# Path the grafana input serves its webhook on.
GRAFANA_WEBHOOK_PATH = '/grafana/'

# Fallback template every event renders through when no rule-specific one exists.
DEFAULT_TEMPLATE_CONTENT = '{{ rule_name }}\n{{ _all_ }}'

# Generous default so thread- and subprocess-based delivery has time to settle.
DEFAULT_TIMEOUT_SECONDS = 20.0

# Flush interval the generated configs use so buffered messages reach the pseudo
# Bot API quickly instead of the 40-second production default. It stays wide
# enough that messages arriving back-to-back reliably share one flush window.
TEST_FLUSH_INTERVAL_SECONDS = 1.0

# Polling interval used by the waiting helpers.
POLL_INTERVAL_SECONDS = 0.1


def bot_token_from_path(path):
    """Extract the bot token carried by a Bot API path of the form /bot<token>/<method>."""
    segments = path.strip('/').split('/')
    if len(segments) < 2 or not segments[0].startswith(TOKEN_PATH_PREFIX):
        return None
    return segments[0][len(TOKEN_PATH_PREFIX):]


class _BotApiHandler(http.server.BaseHTTPRequestHandler):
    """Serves the pseudo Bot API: records each POST on its server and answers as configured."""

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        status_code, response_body = self.server.bot_api.configured_response()
        self.server.bot_api.record_request(self.path, body, status_code)
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(response_body)))
        self.end_headers()
        self.wfile.write(response_body)

    def log_message(self, format, *args):
        """Stay silent: the fixture records requests itself, stdout noise helps nobody."""


class PseudoBotApi:
    """A test double for the Telegram Bot API recording every POST it receives."""

    def __init__(self):
        # One entry per POST: the request path, its form fields as single values,
        # and the status code the pseudo API answered with.
        self.recorded_posts = []
        # Status code and body the handler answers with; switchable via set_response().
        self._response = DEFAULT_RESPONSE
        self._lock = threading.Lock()
        self._httpd = None
        self._thread = None

    def start(self):
        """Serve the fake Bot API on 127.0.0.1 with an ephemeral port until stop()."""
        self._httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), _BotApiHandler)
        self._httpd.bot_api = self
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self):
        """Shut the server down and wait for its serving thread to finish."""
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    @property
    def base_url(self):
        """Address an observer can point its telegram `api_url` option at."""
        return 'http://127.0.0.1:{0}'.format(self._httpd.server_port)

    def set_response(self, status_code, body=None):
        """Switch the reply used for subsequent requests, e.g. 500 to simulate failures."""
        if body is None:
            body = DEFAULT_RESPONSE[1] if status_code == 200 else FAILURE_RESPONSE_BODY
        self._response = (status_code, body)

    def record_request(self, path, body, response_status):
        """Store one POST: its path, its bot token, its form fields, and the status answered with."""
        form = {key: values[0] for key, values in parse_qs(body.decode('utf-8')).items()}
        with self._lock:
            self.recorded_posts.append({
                'path': path,
                'token': bot_token_from_path(path),
                'form': form,
                'response_status': response_status,
            })

    def configured_response(self):
        """The status code and body the handler should answer with right now."""
        return self._response

    def send_message_posts(self):
        """Recorded sendMessage calls in arrival order."""
        return [post for post in self.recorded_posts if post['path'].endswith(SEND_MESSAGE_SUFFIX)]

    def send_message_posts_for_token(self, token):
        """Recorded sendMessage calls made with the given bot token, in arrival order."""
        return [post for post in self.recorded_posts
                if post['token'] == token and post['path'].endswith(SEND_MESSAGE_SUFFIX)]


class ObserverRunner:
    """Runs the observer as a subprocess against a per-test generated configuration."""

    def __init__(self, bot_api, tmp_path):
        self._bot_api = bot_api
        # Root for every file the runner creates for this test (config, logs, output).
        self._tmp_path = tmp_path
        # Storage folder the observer persists session state into; created here
        # because SessionStorage.store does not create missing directories.
        self._storage_folder = tmp_path / 'storage'
        self._storage_folder.mkdir()
        # Templates folder holding the fallback template every event renders through.
        self._templates_folder = tmp_path / 'templates'
        self._templates_folder.mkdir()
        (self._templates_folder / 'default.j2').write_text(DEFAULT_TEMPLATE_CONTENT + '\n')
        self._process = None
        self._stdout_file = None
        self._stderr_file = None

    @property
    def storage_folder(self):
        """Folder the observer persists session state into."""
        return str(self._storage_folder)

    @property
    def templates_folder(self):
        """Folder holding the templates the observer renders events through."""
        return self._templates_folder

    def free_port(self):
        """Bind port 0 and release it, returning a port the observer can likely bind."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind(('127.0.0.1', 0))
            return probe.getsockname()[1]

    def log_file_path(self):
        """Path of a fresh empty log file for logfile input tests to pre-fill."""
        path = self._tmp_path / 'watched.log'
        path.write_text('')
        return str(path)

    def write_config(self, inputs, targets=None, tokens=None):
        """Write a generated configuration into the temp folder and return its path."""
        if targets is None:
            targets = [{'name': 'main', 'rooms': ['1001']}]
        telegram_output = {
            'api_url': self._bot_api.base_url,
            'flush_interval': TEST_FLUSH_INTERVAL_SECONDS,
            'targets': [
                {'name': target['name'], 'destination': {'rooms': target['rooms']}}
                for target in targets
            ],
        }
        # A single token keeps the classic configuration shape; a token list
        # exercises the multi-bot rotation.
        if tokens is None:
            telegram_output['token'] = FAKE_BOT_TOKEN
        else:
            telegram_output['tokens'] = list(tokens)
        config = {
            'session_storage': {'storage_folder': self.storage_folder},
            'formatter': {'templates_path': str(self._templates_folder)},
            'output': {'telegram': telegram_output},
            'input': inputs,
        }
        path = self._tmp_path / 'config.yaml'
        path.write_text(yaml.safe_dump(config))
        return str(path)

    def start(self, config_path):
        """Launch the observer subprocess with its output captured to per-test files."""
        self._stdout_file = open(self._tmp_path / 'observer-stdout.log', 'w')
        self._stderr_file = open(self._tmp_path / 'observer-stderr.log', 'w')
        environment = dict(os.environ, PYTHONPATH=SOURCE_PATH)
        self._process = subprocess.Popen(
            [sys.executable, '-m', 'observer', config_path],
            stdout=self._stdout_file,
            stderr=self._stderr_file,
            env=environment,
            cwd=REPOSITORY_ROOT,
        )

    def is_running(self):
        """Whether the observer process is still alive."""
        return self._process is not None and self._process.poll() is None

    def stop(self):
        """Terminate the observer process if it is still running, then release the log files."""
        if self._process is not None and self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait(timeout=5)
        for stream in (self._stdout_file, self._stderr_file):
            if stream is not None:
                stream.close()


def wait_until(predicate, timeout=DEFAULT_TIMEOUT_SECONDS, interval=POLL_INTERVAL_SECONDS):
    """Poll the predicate until it returns truthy; fail with the last value when time runs out."""
    deadline = time.monotonic() + timeout
    last_value = None
    while time.monotonic() < deadline:
        last_value = predicate()
        if last_value:
            return last_value
        time.sleep(interval)
    raise AssertionError('Timed out after {0}s; last value: {1!r}'.format(timeout, last_value))


def wait_for_webhook(port, timeout=DEFAULT_TIMEOUT_SECONDS):
    """Poll until the observer's webhook port accepts connections."""
    def port_accepts_connections():
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=0.5):
                return True
        except OSError:
            return False

    return wait_until(port_accepts_connections, timeout=timeout)


def rendered_message(text):
    """Split a default-template rendering into its rule name line and JSON field dump."""
    rule_name, payload = text.split('\n', 1)
    return rule_name, json.loads(payload)


def unified_alert(alertname='Test rule', summary='something happened', **alert_fields):
    """Build one unified-format alert carrying the given alertname and summary annotation, overridable per call."""
    alert = {
        'labels': {'alertname': alertname},
        'annotations': {'summary': summary},
    }
    alert.update(alert_fields)
    return alert


def unified_payload(alerts=None, **group_fields):
    """Build a unified-alerting webhook payload: group fields plus an alerts array holding one alert by default."""
    if alerts is None:
        alerts = [unified_alert()]
    payload = {'receiver': 'webhook', 'orgId': 1, 'status': 'firing', 'alerts': alerts}
    payload.update(group_fields)
    return payload


def post_grafana_alert(webhook_port, alerts=None, **group_fields):
    """POST a unified-format payload to the observer's grafana webhook, requiring an accepted response."""
    response = requests.post(
        'http://127.0.0.1:{0}{1}'.format(webhook_port, GRAFANA_WEBHOOK_PATH),
        json=unified_payload(alerts=alerts, **group_fields),
        timeout=5,
    )
    response.raise_for_status()


@pytest.fixture
def pseudo_bot_api():
    """A pseudo Telegram Bot API on localhost recording every POST, torn down with the test."""
    api = PseudoBotApi()
    api.start()
    yield api
    api.stop()


@pytest.fixture
def observer(pseudo_bot_api, tmp_path):
    """Per-test observer runner generating configs and launching the process for teardown."""
    runner = ObserverRunner(pseudo_bot_api, tmp_path)
    yield runner
    runner.stop()


@pytest.fixture(name='wait_until')
def wait_until_helper():
    """Polling helper: waits until the predicate is truthy or the test fails on timeout."""
    return wait_until


@pytest.fixture(name='wait_for_webhook')
def wait_for_webhook_helper():
    """Readiness helper: waits until the observer's webhook port accepts connections."""
    return wait_for_webhook


@pytest.fixture(name='rendered_message')
def rendered_message_helper():
    """Parser for the default template's rendering: rule name line plus JSON fields."""
    return rendered_message


@pytest.fixture(name='post_alert')
def post_alert_helper():
    """Poster for unified-format grafana webhook payloads with sensible default fields."""
    return post_grafana_alert


@pytest.fixture(name='unified_alert')
def unified_alert_helper():
    """Builder for single unified-format alerts with sensible default fields."""
    return unified_alert