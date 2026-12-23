"""Tests for the journald input giving up gracefully when the journal is unusable."""

import importlib
import sys
import types

from observer.input import journald as journald_module
from observer.input.logfile import InputLogfile

# A journald rule mirroring the example configuration's session rule. The
# tests inject no journal entries; the rule only proves the input was
# configured with rules of the shape the production code expects.
JOURNALD_RULE = {
    'name': 'new_session',
    'match': {'positive': r'^Started Session (?P<session_id>\S+) of user (?P<user>\S+)\.$'},
    'outputs': ['main'],
}


def configure_inputs(options, fake_router, tmp_path):
    """Configure a journald input plus a logfile input watching a fresh temp file.

    Returns the two input plugins and the path of the watched logfile.
    """
    watched_log = tmp_path / 'watched.log'
    watched_log.write_text('')
    options['input']['journald'] = {'rules': [JOURNALD_RULE]}
    options['input']['logfile'] = {'rules': [{
        'name': 'probe',
        'match': {'positive': r'^probe (?P<word>\S+)$'},
        'path': str(watched_log),
        'outputs': ['main'],
    }]}
    return journald_module.InputJournald(fake_router), InputLogfile(fake_router), watched_log


def install_fake_systemd_bindings(monkeypatch, reader_factory):
    """Replace the systemd package with a fake whose journal.Reader is reader_factory."""
    fake_journal = types.ModuleType('systemd.journal')
    fake_journal.Reader = reader_factory
    # The production code compares reader.process() against this constant; the
    # failure paths never reach that comparison, the value only has to exist.
    fake_journal.APPEND = 2
    fake_systemd = types.ModuleType('systemd')
    fake_systemd.journal = fake_journal
    monkeypatch.setitem(sys.modules, 'systemd', fake_systemd)
    monkeypatch.setitem(sys.modules, 'systemd.journal', fake_journal)


def feed_logfile_input(logfile_input, watched_log):
    """Push one probe line through the logfile input's check cycle.

    The input tails each file from its end: the first cycle records the
    current position, the second reads the appended line.
    """
    for rule in logfile_input._rules:
        logfile_input.check_log_streams(rule)
    watched_log.write_text('probe hello\n')
    for rule in logfile_input._rules:
        logfile_input.check_log_streams(rule)


def test_missing_bindings_report_suggestion_and_keep_other_inputs_running(options, fake_router, capsys, monkeypatch, tmp_path):
    """Without importable systemd bindings the journald input gives up with a disabling suggestion while another input keeps delivering."""
    # A None entry in sys.modules halts `import systemd`, exactly as when the
    # bindings are not installed at all.
    monkeypatch.setitem(sys.modules, 'systemd', None)
    # Reload the input module so a top-level systemd import would surface as
    # an ImportError here instead of passing silently.
    importlib.reload(journald_module)

    journald_input, logfile_input, watched_log = configure_inputs(options, fake_router, tmp_path)
    journald_input.threaded()

    output = capsys.readouterr().out
    assert 'Journald input unavailable' in output
    assert 'systemd python bindings are missing' in output
    assert 'disable the journald input' in output

    feed_logfile_input(logfile_input, watched_log)
    assert len(fake_router.deliveries) == 1


def test_unreadable_journal_report_suggestion_and_keep_other_inputs_running(options, fake_router, capsys, monkeypatch, tmp_path):
    """A journal that cannot be opened is reported with the disabling suggestion while another input keeps delivering."""
    def unreadable_reader():
        """Every reader construction fails, like a journal the user cannot open."""
        raise PermissionError('journal files are not readable')

    install_fake_systemd_bindings(monkeypatch, unreadable_reader)
    journald_input, logfile_input, watched_log = configure_inputs(options, fake_router, tmp_path)
    journald_input.threaded()

    output = capsys.readouterr().out
    assert 'Journald input unavailable' in output
    assert 'the system journal cannot be opened' in output
    assert 'disable the journald input' in output

    feed_logfile_input(logfile_input, watched_log)
    assert len(fake_router.deliveries) == 1


class UnreadableJournal:
    """Journal fake whose reads fail, like a journal that became unreadable mid-run."""

    def seek_tail(self):
        """Every read attempt fails."""
        raise OSError('journal read failed')


def test_journal_read_failure_report_suggestion_and_keep_other_inputs_running(options, fake_router, capsys, monkeypatch, tmp_path):
    """A journal that fails mid-read is reported with the disabling suggestion while another input keeps delivering."""
    install_fake_systemd_bindings(monkeypatch, UnreadableJournal)
    journald_input, logfile_input, watched_log = configure_inputs(options, fake_router, tmp_path)
    journald_input.threaded()

    output = capsys.readouterr().out
    assert 'Journald input unavailable' in output
    assert 'the system journal cannot be read' in output
    assert 'disable the journald input' in output

    feed_logfile_input(logfile_input, watched_log)
    assert len(fake_router.deliveries) == 1