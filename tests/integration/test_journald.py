import re
import shutil
import subprocess
import time
import uuid

import pytest

# Prefix for journal identifiers this module creates, keeping probe and test
# entries traceable and filterable in the real system journal.
IDENTIFIER_PREFIX = 'observer-test-'

# Identifier dedicated to this test run; the injected entry is matched by it.
RUN_IDENTIFIER = IDENTIFIER_PREFIX + uuid.uuid4().hex[:12]

# Message of the probe entry written to check journal readability up front.
PROBE_MESSAGE = 'journald availability probe'

# How long the availability probe waits for its entry to come back.
PROBE_TIMEOUT_SECONDS = 10.0

# Pause between scans over the journal tail during the availability probe.
PROBE_SCAN_INTERVAL_SECONDS = 0.2

# How many recent entries a probe scan walks back through looking for its own.
PROBE_SCAN_DEPTH = 100


def written_entry_is_readable(identifier, message, timeout=PROBE_TIMEOUT_SECONDS):
    """Write a probe entry via logger and check it comes back through a journal reader.

    Walks back from the journal tail the way the production input does, so an
    entry that landed just before the reader's first scan is still found.
    """
    from systemd import journal
    try:
        subprocess.run(['logger', '-t', identifier, message], check=True, timeout=5,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return False
    reader = journal.Reader()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        reader.seek_tail()
        for _ in range(PROBE_SCAN_DEPTH):
            entry = reader.get_previous()
            if not entry:
                break
            if entry.get('SYSLOG_IDENTIFIER') == identifier:
                return True
        time.sleep(PROBE_SCAN_INTERVAL_SECONDS)
    return False


def journald_availability():
    """Return a skip reason when the journald input cannot run here, else None.

    Covers the change's three checks — the systemd journal module imports, a
    journal.Reader constructs, logger is on PATH — plus a readback probe:
    journal files may exist yet be unreadable for the current user, in which
    case injected entries would never be seen and the test would time out
    instead of skipping.
    """
    try:
        import systemd.journal
    except ImportError as error:
        return 'the systemd journal module is not importable: {0}'.format(error)
    try:
        systemd.journal.Reader()
    except Exception as error:
        return 'journal.Reader() cannot be constructed: {0}'.format(error)
    if shutil.which('logger') is None:
        return 'the logger binary is not on PATH'
    probe_identifier = IDENTIFIER_PREFIX + 'probe-' + uuid.uuid4().hex[:12]
    if not written_entry_is_readable(probe_identifier, PROBE_MESSAGE):
        return ('entries written via logger are not readable back from the journal '
                '(check the journal file permissions)')
    return None


_JOURNALD_SKIP_REASON = journald_availability()

# Applied to every test in this module: they need a live, readable journal.
pytestmark = pytest.mark.skipif(
    _JOURNALD_SKIP_REASON is not None,
    reason='journald unavailable: {0}'.format(_JOURNALD_SKIP_REASON),
)


def test_journald_entry_is_delivered(observer, pseudo_bot_api, rendered_message, wait_until):
    """An entry injected into the journal that matches the rule is delivered once."""
    config_path = observer.write_config(inputs={
        'journald': {
            'rules': [{
                'name': 'test_entry',
                'match': {'positive': r'^' + re.escape(RUN_IDENTIFIER) + r': (?P<message>.+)$'},
                'outputs': ['main'],
            }],
        },
    })
    observer.start(config_path)

    # The startup liveness message proves the process is up and the pseudo
    # Bot API reachable before anything is injected.
    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 1)

    subprocess.run(['logger', '-t', RUN_IDENTIFIER, 'disk failure detected'],
                   check=True, timeout=5)

    wait_until(lambda: len(pseudo_bot_api.send_message_posts()) == 2)
    assert len(pseudo_bot_api.send_message_posts()) == 2
    rule_name, fields = rendered_message(pseudo_bot_api.send_message_posts()[1]['form']['text'])
    assert rule_name == 'test_entry'
    assert fields['full_message'] == 'disk failure detected'
    assert fields['identifier'] == RUN_IDENTIFIER
    assert fields['message'] == 'disk failure detected'