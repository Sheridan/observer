from observer.output import OutputTelegram
from observer.formatter import Formatter
import sys
import socket
from observer import st


class OutputRouter:
    def __init__(self):
        options = st.ST.options()
        self._outputs = []
        if 'telegram' in options['output']:
            self._outputs.append(OutputTelegram())
        if not self._outputs:
            print("You forgot to define any output plugin")
            sys.exit()
        self._formatter = Formatter()
        self.send_alive()

    def send_message(self, message, output_targets):
        """Render and deliver an event to every matching target, skipping the whole message on a render error."""
        try:
            for target_output in self._outputs:
                for target_name in output_targets:
                    if target_output.target_exists(target_name):
                        message['output_plugin_name'] = target_output.plugin_name()
                        target_output.send_message(self._formatter.format(message), target_name)
        except Exception as error:
            # A rendering failure (missing field, template syntax error, missing template) must not
            # kill the process: log it with the rule, output plugin, and event, then skip delivery.
            # The flush keeps the failure visible immediately rather than waiting for a buffer fill.
            print("Skipping delivery: failed to render event for rule {0!r} on output {1!r}: {2}".format(
                message.get('rule_name'), message.get('output_plugin_name'), error), flush=True)
            st.ST.debugger().print("Render failure", message)

    def send_alive(self):
        """Send the startup liveness message to every target of every output without waiting for buffering."""
        for target_output in self._outputs:
            for target_name in target_output.targets():
                target_output.send_immediate('🤖 I am alive at host <code>{0}</code>!'.format(socket.gethostname()), target_name)
