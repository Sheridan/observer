import requests
from observer.output.base import OutputPlugin
from observer import st

import socket
import requests.packages.urllib3.util.connection as urllib3_cn

# Base address of the public Telegram Bot API, used when `api_url` is not configured.
DEFAULT_API_URL = 'https://api.telegram.org'


def allowed_gai_family():
    family = socket.AF_INET # force IPv4
    return family


class OutputTelegram(OutputPlugin):
    def __init__(self):
        OutputPlugin.__init__(self, 'telegram')
        if self._options['ipv4']:
            self.set_ipv4_only()

    def check_options(self):
        """Default the optional IPv4-only and API base URL settings so configurations without them start normally."""
        if 'ipv4' not in self._options:
            self._options['ipv4'] = False
        if 'api_url' not in self._options:
            self._options['api_url'] = DEFAULT_API_URL

    def set_ipv4_only(self):
        urllib3_cn.allowed_gai_family = allowed_gai_family

    def _query(self, method, params=None):
        """Call a Bot API method, reporting transport and status failures without interrupting delivery."""
        url = '{0}/bot{1}/{2}'.format(self._options['api_url'], self._options['token'], method)
        try:
            st.ST.debugger().print('Sending', params)
            r = requests.post(url, data=params, proxies=st.ST.proxy().requests_proxy())
            if r.status_code == 200:
                st.ST.debugger().print('Api return:', r.json())
            else:
                print('API returned status {0}: {1}'.format(r.status_code, r.text))
        except Exception as e:
            print('Exception {0}'.format(e))

    def send_message(self, msg, target_name):
        for target in self._options['targets']:
            if target['name'] == target_name:
                for room in target['destination']['rooms']:
                    self._query('sendMessage', {
                                'chat_id': room,
                                'text': msg,
                                'disable_web_page_preview': True,
                                'parse_mode': 'HTML'})
                return
