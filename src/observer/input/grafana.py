from observer.webhookhelper import WebhookHelper
from observer.input.base import InputPlugin
from observer import st
import json

LISTEN_INTERFACE = '0.0.0.0'
LISTEN_PORT = 3214


class InputGrafana(InputPlugin, WebhookHelper):
    def __init__(self, outputs):
        InputPlugin.__init__(self, outputs, 'grafana')
        WebhookHelper.__init__(self,
                               self._options['listen']['interface'],
                               self._options['listen']['port'],
                               '/grafana/')

    def check_options(self):
        if 'listen' not in self._options:
            self._options['listen'] = {
                'interface': LISTEN_INTERFACE,
                'port': LISTEN_PORT
            }
        else:
            if 'interface' not in self._options['listen']:
                self._options['listen']['interface'] = LISTEN_INTERFACE
            if 'port' not in self._options['listen']:
                self._options['listen']['port'] = LISTEN_PORT

    def webhook(self, body):
        """Fan a unified-alerting payload out into one event per alert; reject malformed payloads with HTTP 400."""
        payload = self.parse_payload(body)
        if payload is None:
            return 400
        st.ST.debugger().print('Grafana incoming', payload)
        for alert in payload['alerts']:
            self.send_message_to_router(self.make_event(payload, alert), self._options['outputs'])

    def parse_payload(self, body):
        """Parse the webhook body into a unified-alerting payload, logging the reason and returning None when it must be rejected."""
        try:
            payload = json.loads(body)
        except ValueError:
            self.reject('body is not valid JSON')
            return None
        if not isinstance(payload, dict):
            self.reject('body is not a JSON object')
            return None
        alerts = payload.get('alerts')
        if not isinstance(alerts, list) or not alerts:
            self.reject('payload carries no non-empty alerts array')
            return None
        for index, alert in enumerate(alerts):
            if self.alert_name(alert) is None:
                self.reject('alert #{0} carries no labels.alertname'.format(index))
                return None
        return payload

    def reject(self, reason):
        """Log why a payload is rejected; the webhook answers such requests with HTTP 400."""
        print('Rejecting grafana webhook payload: {0}'.format(reason), flush=True)

    def alert_name(self, alert):
        """The alert's labels.alertname when it is a non-empty string, otherwise None."""
        labels = alert.get('labels') if isinstance(alert, dict) else None
        alertname = labels.get('alertname') if isinstance(labels, dict) else None
        return alertname if isinstance(alertname, str) and alertname else None

    def make_event(self, payload, alert):
        """Build one event for an alert: every group field except the alerts array, overridden by the alert's own fields."""
        event = {key: value for key, value in payload.items() if key != 'alerts'}
        event.update(alert)
        event = self.make_message(event)
        alertname = self.alert_name(alert)
        event['rule_name'] = self.make_rule_name(alertname)
        annotations = alert.get('annotations') or {}
        text = annotations.get('summary') or annotations.get('description')
        event['full_message'] = '[{0}] {1}'.format(alertname, text) if text else '[{0}]'.format(alertname)
        return event