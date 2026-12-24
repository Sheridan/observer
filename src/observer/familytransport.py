"""Preferred address-family transport chain for outbound HTTP sessions.

The telegram output dials the Bot API host over the address family named by
its `preferred_protocol` option: the A and AAAA records of the host are
resolved together and the preferred family is dialed first, falling back to
the other family when the preferred attempt fails to connect. The ordering is
implemented by subclassing the requests/urllib3 extension points — no
attribute of an external library is ever reassigned:

    requests.Session
      -> PreferredHTTPAdapter (init_poolmanager override)
      -> PreferredPoolManager (pool_classes_by_scheme + _new_pool override)
      -> PreferredHTTP(S)ConnectionPool (ConnectionCls)
      -> PreferredHTTP(S)Connection (_new_conn override: ordered dialing)

The preference is injected in the _new_pool override, after the fixed-field
pool key has been built from the request context: the value lands in the
pool's conn_kw and from there in ConnectionCls(...). It cannot travel through
connection_pool_kw instead — the pool-key normalizer rejects unknown context
keys. The proxy path stays stock: proxy_manager_for is not overridden, so
proxied connections are dialed by the standard urllib3 chain and the proxy
determines the target addressing.

The dialing override mirrors urllib3 2.8.1's own create_connection +
_new_conn, so downstream retry and error semantics are unchanged:
getaddrinfo(AF_UNSPEC), per-address socket options / timeout / source_address
handling, and the same error wrapping (NameResolutionError /
ConnectTimeoutError / NewConnectionError). Every failed dial attempt is
reported to the operational log — one stdout line per address carrying the
dialed address, its family label, the failure reason, and a continuation
note — which keeps fallbacks visible even when a later attempt succeeds; a
connection that succeeds on its first address prints nothing.
"""

import socket
import sys

import requests
from requests.adapters import DEFAULT_POOLBLOCK, HTTPAdapter

from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool
from urllib3.exceptions import ConnectTimeoutError, NameResolutionError, NewConnectionError
from urllib3.poolmanager import PoolManager

# urllib3 aliases socket.timeout as SocketTimeout; the dialing code catches it
# under that name to mirror the stock _new_conn wrapping exactly.
SocketTimeout = socket.timeout

# The address-family socket constant for each accepted preferred_protocol value.
FAMILY_BY_PREFERRED_PROTOCOL = {'ipv6': socket.AF_INET6, 'ipv4': socket.AF_INET}

# The operational-log label of each dialable address family.
FAMILY_LABEL_BY_FAMILY = {socket.AF_INET: 'ipv4', socket.AF_INET6: 'ipv6'}


def order_addresses(infos, preferred_protocol):
    """Split resolver results preferred-family-first: the preferred family's addresses keep their resolver order and come first, every other address follows in its resolver order."""
    preferred_family = FAMILY_BY_PREFERRED_PROTOCOL[preferred_protocol]
    preferred = [info for info in infos if info[0] == preferred_family]
    other = [info for info in infos if info[0] != preferred_family]
    return preferred + other


def _apply_socket_options(sock, socket_options):
    """Apply a urllib3-style per-socket option list to a freshly created socket."""
    if socket_options is None:
        return
    for option in socket_options:
        sock.setsockopt(*option)


def _report_failed_dial(address_family, socket_address, failure, has_next_address):
    """Print one operational log line for a failed dial attempt, so fallbacks stay visible in production runs."""
    family_label = FAMILY_LABEL_BY_FAMILY.get(address_family, str(address_family))
    continuation = ('trying the next resolved address' if has_next_address
                    else 'no resolved addresses left')
    print('Failed to connect to {0} ({1}): {2}; {3}'.format(
        socket_address[0], family_label, failure, continuation), flush=True)


class _OrderedDialMixin:
    """Dialing behavior shared by the HTTP and HTTPS connection classes: resolve both families of the host and dial them preferred-family-first."""

    # Preference fallback for a connection constructed outside the pool chain;
    # the pools always inject the configured value on construction.
    _preferred_protocol = 'ipv6'

    def _dial_preferred_family_first(self):
        """Dial the resolved addresses preferred-family-first, reporting every failed attempt to the operational log."""
        host = self._dns_host
        # Bracketed IPv6 literals reach getaddrinfo without their brackets, exactly like the stock create_connection.
        if host.startswith('['):
            host = host.strip('[]')
        resolved_addresses = socket.getaddrinfo(host, self.port, socket.AF_UNSPEC, socket.SOCK_STREAM)
        ordered_addresses = order_addresses(resolved_addresses, self._preferred_protocol)
        last_error = None
        for position, (family, socktype, protocol, _canonname, sockaddr) in enumerate(ordered_addresses):
            sock = None
            try:
                sock = socket.socket(family, socktype, protocol)
                _apply_socket_options(sock, self.socket_options)
                sock.settimeout(self.timeout)
                if self.source_address:
                    sock.bind(self.source_address)
                sock.connect(sockaddr)
                return sock
            except OSError as error:
                last_error = error
                if sock is not None:
                    sock.close()
                _report_failed_dial(family, sockaddr, error, position < len(ordered_addresses) - 1)
        if last_error is not None:
            try:
                raise last_error
            finally:
                # Break the reference cycle through the exception's traceback, as the stock create_connection does.
                last_error = None
        else:
            raise OSError('getaddrinfo returns an empty list')

    def _new_conn(self):
        """Establish the socket connection with the preferred-family-first dialing and the stock urllib3 error wrapping."""
        try:
            sock = self._dial_preferred_family_first()
        except socket.gaierror as error:
            raise NameResolutionError(self.host, self, error) from error
        except SocketTimeout as error:
            raise ConnectTimeoutError(
                self,
                'Connection to {0} timed out. (connect timeout={1})'.format(self.host, self.timeout),
            ) from error
        except OSError as error:
            raise NewConnectionError(
                self, 'Failed to establish a new connection: {0}'.format(error)
            ) from error
        sys.audit('http.client.connect', self, self.host, self.port)
        return sock


class PreferredHTTPConnection(_OrderedDialMixin, HTTPConnection):
    """Plain HTTP connection dialing the preferred address family first."""

    def __init__(self, host, port=None, *, preferred_protocol='ipv6', **kwargs):
        # The pool carries the configured preference through conn_kw on construction.
        self._preferred_protocol = preferred_protocol
        super().__init__(host, port, **kwargs)


class PreferredHTTPSConnection(_OrderedDialMixin, HTTPSConnection):
    """HTTPS connection dialing the preferred address family first; the stock connect() wraps the dialed socket in TLS."""

    def __init__(self, host, port=None, *, preferred_protocol='ipv6', **kwargs):
        # The pool carries the configured preference through conn_kw on construction.
        self._preferred_protocol = preferred_protocol
        super().__init__(host, port, **kwargs)


class PreferredHTTPConnectionPool(HTTPConnectionPool):
    """Plain HTTP connection pool handing out connections that dial the preferred family first."""

    # Swapping the pool's connection class is what makes every connection the
    # pool dials use the ordered-dialing connection.
    ConnectionCls = PreferredHTTPConnection


class PreferredHTTPSConnectionPool(HTTPSConnectionPool):
    """HTTPS connection pool handing out connections that dial the preferred family first."""

    # Swapping the pool's connection class is what makes every connection the
    # pool dials use the ordered-dialing connection.
    ConnectionCls = PreferredHTTPSConnection


class PreferredPoolManager(PoolManager):
    """Pool manager handing out preferred-family pools: every pool it creates carries the preference into its connections."""

    def __init__(self, num_pools=10, headers=None, preferred_protocol='ipv6', **connection_pool_kw):
        # The preference every pool of this manager injects into its connections.
        self._preferred_protocol = preferred_protocol
        super().__init__(num_pools, headers, **connection_pool_kw)
        # Documented extension point: PoolManager.__init__ copies the module-level pool classes onto the instance "so other PoolManagers can override them".
        self.pool_classes_by_scheme = {
            'http': PreferredHTTPConnectionPool,
            'https': PreferredHTTPSConnectionPool,
        }

    def _new_pool(self, scheme, host, port, request_context=None):
        """Create a pool carrying the preferred protocol, leaving the pool key untouched.

        The pool key is a fixed-field namedtuple built from the request context before this runs, so the preference cannot travel through the key or connection_pool_kw; it is injected here, after the key is built: the value lands in the pool's conn_kw and from there in ConnectionCls(...). Stock ProxyManager pools never see the key.
        """
        if request_context is None:
            request_context = self.connection_pool_kw.copy()
        else:
            request_context = dict(request_context)
        request_context['preferred_protocol'] = self._preferred_protocol
        return super()._new_pool(scheme, host, port, request_context)


class PreferredHTTPAdapter(HTTPAdapter):
    """Requests adapter mounting preferred-family pool managers for both schemes."""

    def __init__(self, preferred_protocol='ipv6', **kwargs):
        # The preference handed to every pool manager this adapter builds.
        self._preferred_protocol = preferred_protocol
        super().__init__(**kwargs)

    def init_poolmanager(self, connections, maxsize, block=DEFAULT_POOLBLOCK, **pool_kwargs):
        """Build the preferred-family pool manager instead of the stock one, keeping the base class's bookkeeping."""
        # The base bookkeeping: proxy_manager_for and pickling read these attributes.
        self._pool_connections = connections
        self._pool_maxsize = maxsize
        self._pool_block = block
        self.poolmanager = PreferredPoolManager(
            num_pools=connections,
            maxsize=maxsize,
            block=block,
            preferred_protocol=self._preferred_protocol,
            **pool_kwargs,
        )


def build_session(preferred_protocol):
    """A requests.Session whose direct connections dial the preferred address family first; the proxy path stays stock."""
    session = requests.Session()
    adapter = PreferredHTTPAdapter(preferred_protocol=preferred_protocol)
    session.mount('http://', adapter)
    session.mount('https://', adapter)
    return session