import threading

from observer.output.base import OutputPlugin
from observer.messagebuffer import MessageBuffer
from observer import st
from observer import familytransport

# Base address of the public Telegram Bot API, used when `api_url` is not configured.
DEFAULT_API_URL = 'https://api.telegram.org'

# The preferred_protocol value applied when the option is not configured.
DEFAULT_PREFERRED_PROTOCOL = 'ipv6'

# The address-family values the preferred_protocol option accepts.
PREFERRED_PROTOCOLS = ('ipv6', 'ipv4')

# Seconds between two dispatcher flush ticks when `flush_interval` is not configured.
DEFAULT_FLUSH_INTERVAL = 40

# Seconds a fully failed batch waits before its next retry when `retry_timeout` is not configured.
DEFAULT_RETRY_TIMEOUT = 30

# Separator line placed between buffered messages inside one merged batch.
DEFAULT_SEPARATOR = '➿'

# Seconds a Bot API connection attempt may take to establish; the read side stays unbounded.
CONNECT_TIMEOUT_SECONDS = 5


class OutputTelegram(OutputPlugin):
    def __init__(self):
        OutputPlugin.__init__(self, 'telegram')
        # Guards the round-robin token cursor, which the dispatcher thread and
        # the immediate-delivery send share; the message buffer takes its own
        # lock inside the delivery hook, never while this one is held.
        self._lock = threading.Lock()
        # Normalized bot tokens and the in-memory round-robin cursor over them;
        # the cursor starts at the first token on every restart and is not persisted.
        self._tokens = self._options['tokens']
        self._token_cursor = 0
        # All asynchronous delivery: per-target buffers, the dispatcher thread,
        # separator-joined flushes, and pending retries of failed batches.
        self._buffer = MessageBuffer(
            deliver=self._deliver,
            flush_interval=self._options['flush_interval'],
            retry_timeout=self._options['retry_timeout'],
            separator=self._options['separator'],
        )

    def check_options(self):
        """Default the optional settings and normalize the bot token list so configurations start normally."""
        # The removed ipv4 key must fail loudly at startup instead of being mapped
        # silently: the migration to preferred_protocol is explicit.
        if 'ipv4' in self._options:
            raise ValueError(
                "telegram output no longer supports the 'ipv4' option; use 'preferred_protocol' ('ipv6' or 'ipv4') instead"
            )
        if 'preferred_protocol' not in self._options:
            self._options['preferred_protocol'] = DEFAULT_PREFERRED_PROTOCOL
        elif self._options['preferred_protocol'] not in PREFERRED_PROTOCOLS:
            raise ValueError(
                "telegram output 'preferred_protocol' accepts {0}, got '{1}'".format(
                    ' or '.join("'{0}'".format(value) for value in PREFERRED_PROTOCOLS),
                    self._options['preferred_protocol'],
                )
            )
        if 'api_url' not in self._options:
            self._options['api_url'] = DEFAULT_API_URL
        # A single `token` stays valid as a one-entry list; `tokens` wins when both are set.
        if 'tokens' not in self._options and 'token' in self._options:
            self._options['tokens'] = [self._options['token']]
        if not self._options.get('tokens'):
            raise ValueError("telegram output requires a 'token' or a non-empty 'tokens' list")
        if 'flush_interval' not in self._options:
            self._options['flush_interval'] = DEFAULT_FLUSH_INTERVAL
        if 'retry_timeout' not in self._options:
            self._options['retry_timeout'] = DEFAULT_RETRY_TIMEOUT
        if 'separator' not in self._options:
            self._options['separator'] = DEFAULT_SEPARATOR

    def stop(self):
        """Signal the dispatcher to end after its current tick and wait for it to finish."""
        self._buffer.stop()

    def _next_token(self):
        """Return the token for the next Bot API call and advance the round-robin cursor."""
        with self._lock:
            token = self._tokens[self._token_cursor]
            self._token_cursor = (self._token_cursor + 1) % len(self._tokens)
        return token

    def _query(self, method, params=None):
        """Call a Bot API method with the next rotating token, reporting failures; True when the API accepted the call."""
        url = '{0}/bot{1}/{2}'.format(self._options['api_url'], self._next_token(), method)
        try:
            st.ST.debugger().print('Sending', params)
            # A fresh session per call mirrors the old requests.post semantics; the
            # bounded connect keeps a blackholed preferred family from stalling delivery.
            with familytransport.build_session(self._options['preferred_protocol']) as session:
                r = session.post(url, data=params, proxies=st.ST.proxy().requests_proxy(),
                                 timeout=(CONNECT_TIMEOUT_SECONDS, None))
            if r.status_code == 200:
                st.ST.debugger().print('Api return:', r.json())
                return True
            print('API returned status {0}: {1}'.format(r.status_code, r.text))
        except Exception as e:
            print('Exception {0}'.format(e))
        return False

    def _rooms_for(self, target_name):
        """The chat rooms configured for a target, or None when no target has that name."""
        for target in self._options['targets']:
            if target['name'] == target_name:
                return target['destination']['rooms']
        return None

    def _deliver(self, text, target_name, previously_failed):
        """The buffer's delivery hook: send one text to the target's rooms, or on a retry only to the rooms listed in previously_failed, and return the rooms that failed."""
        rooms = previously_failed or self._rooms_for(target_name)
        failed_rooms = []
        for room in rooms:
            if not self._deliver_to_room(text, room):
                failed_rooms.append(room)
        return failed_rooms

    def _deliver_to_room(self, text, room):
        """Try sendMessage to one room through the rotating tokens, exactly one attempt per token."""
        params = {
            'chat_id': room,
            'text': text,
            'disable_web_page_preview': True,
            'parse_mode': 'HTML',
        }
        # One attempt per configured token; _query selects the token and advances the cursor per call.
        for _ in self._tokens:
            if self._query('sendMessage', params):
                return True
        return False

    def send_message(self, msg, target_name):
        """Buffer a rendered message for the target; it reaches the Bot API on the next flush."""
        if self._rooms_for(target_name) is None:
            return
        self._buffer.buffer(msg, target_name)

    def send_immediate(self, msg, target_name):
        """Deliver a message to the target's rooms right away, bypassing the buffer."""
        if self._rooms_for(target_name) is None:
            return
        self._buffer.deliver_now(msg, target_name)