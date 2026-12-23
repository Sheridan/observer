import select
import time
from observer.threadhelper import ThreadHelper
from observer.input.base import InputPlugin

# Remedy suggested whenever the journald input gives up, so the operator
# knows how to stop the failed input from the configuration.
DISABLE_SUGGESTION = "disable the journald input by removing the 'journald' section from the input configuration"


class InputJournald(InputPlugin, ThreadHelper):
    """Input watching the system journal and routing the entries matching its rules."""

    def __init__(self, outputs):
        ThreadHelper.__init__(self)
        InputPlugin.__init__(self, outputs, 'journald')

    def threaded(self):
        """Watch the journal until it becomes unusable, reporting how to disable the input."""
        journal = self.import_journal_module()
        if journal is None:
            return
        reader = self.open_reader(journal)
        if reader is None:
            return
        self.watch_reader(reader, journal)

    def import_journal_module(self):
        """Import the systemd journal bindings at the point of use, or report them missing."""
        try:
            from systemd import journal
        except ImportError as error:
            self.report_unavailable('the systemd python bindings are missing ({0})'.format(error))
            return None
        return journal

    def open_reader(self, journal):
        """Open a reader on the system journal, or report the journal as unreadable."""
        try:
            return journal.Reader()
        except OSError as error:
            self.report_unavailable('the system journal cannot be opened ({0})'.format(error))
            return None

    def watch_reader(self, reader, journal):
        """Deliver matched journal entries until reading the journal fails."""
        while True:
            try:
                self.scan_journal(reader, journal)
            except OSError as error:
                self.report_unavailable('the system journal cannot be read ({0})'.format(error))
                return
            time.sleep(1)

    def scan_journal(self, reader, journal):
        """One scan cycle: wait for appended entries and deliver the matching ones."""
        reader.seek_tail()
        reader.get_previous()

        poller = select.poll()
        poller.register(reader, reader.get_events())

        while poller.poll():
            if reader.process() != journal.APPEND:
                continue
            for entry in reader:
                if entry['MESSAGE']:
                    self.on_entry(entry)

    def report_unavailable(self, reason):
        """Tell the operator the journald input is unusable and how to disable it."""
        print('Journald input unavailable: {0}. {1}.'.format(reason, DISABLE_SUGGESTION), flush=True)

    def on_entry(self, entry):
        """Match one journal entry against the rules and route the matches."""
        identifier = entry['SYSLOG_IDENTIFIER'] if entry['SYSLOG_IDENTIFIER'] is not None else 'Unknown'
        match_text = '{0}: {1}'.format(identifier, entry['MESSAGE'])
        match_result = self.match_rules(match_text)
        if match_result:
            msg = self.make_message(match_result['data'])
            msg['full_message'] = entry['MESSAGE']
            msg['identifier'] = entry['SYSLOG_IDENTIFIER']
            msg['timestamp'] = entry['__REALTIME_TIMESTAMP']
            msg['host'] = entry['_HOSTNAME']
            self.send_message_to_router(msg, match_result['rule']['outputs'])