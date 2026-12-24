"""Integration tests for the preferred-family transport chain over real sockets.

The chain dials for real here: dual-stack localhost servers on 127.0.0.1 and
::1 (same port) prove the preference overrides the OS address order in both
directions, the fallback when the preferred family refuses, the wrapped
transport error when both families are down, the unchanged wire format, and
the stock proxy path for http (absolute-URI) and https (CONNECT tunnel); the
failed-dial reports are asserted through captured stdout. The dual-stack tests
skip cleanly when loopback IPv6 is unavailable, the TLS tests when the openssl
CLI cannot generate a test certificate.
"""

import http.server
import json
import shutil
import socket
import ssl
import subprocess
import threading
import urllib.parse

import pytest
import requests

from observer import familytransport

# Prefix of every operational report line a failed dial attempt prints.
FAILED_DIAL_REPORT_PREFIX = 'Failed to connect to'

# Request timeout every test uses, mirroring the telegram output's bounded connect.
REQUEST_TIMEOUT = (5, 5)


class _RecordingHandler(http.server.BaseHTTPRequestHandler):
    """Serves one ping response and records each request's path and headers on its server."""

    def do_GET(self):
        body = json.dumps({'server': self.server.tag}).encode()
        self.server.recorded.append({'path': self.path, 'headers': dict(self.headers.items())})
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        """Stay silent: the servers record requests themselves, stdout noise would drown the report assertions."""


class _V4Server(http.server.ThreadingHTTPServer):
    """Threading HTTP server bound to an IPv4 address."""

    address_family = socket.AF_INET
    daemon_threads = True


class _V6Server(http.server.ThreadingHTTPServer):
    """Threading HTTP server bound to an IPv6 address."""

    address_family = socket.AF_INET6
    daemon_threads = True


class DualStackOrigin:
    """Dual-stack localhost test origin: one HTTP server on 127.0.0.1 and one on ::1, same port."""

    def __init__(self, port, servers):
        # The port both server sockets listen on.
        self.port = port
        # The IPv4 and IPv6 server instances, each recording its own requests under its family tag.
        self.servers = {server.tag: server for server in servers}

    @property
    def url(self):
        """The localhost URL both servers answer on."""
        return 'http://localhost:{0}/ping'.format(self.port)

    def stop(self, family_tag):
        """Shut the server of one family down and release its socket."""
        server = self.servers[family_tag]
        server.shutdown()
        server.server_close()

    def recorded_requests(self, family_tag):
        """The requests the server of one family recorded, in arrival order."""
        return self.servers[family_tag].recorded


class MiniProxy:
    """Minimal HTTP proxy: absolute-URI forwarding for http, CONNECT tunnel for https."""

    def __init__(self):
        # The listening socket on an ephemeral loopback port and the request lines the proxy has seen.
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(('127.0.0.1', 0))
        self.sock.listen(16)
        self.port = self.sock.getsockname()[1]
        self.recorded = []
        # Set by stop() to break the accept loop.
        self._stopping = False

    def start(self):
        """Begin accepting proxy connections on a daemon thread."""
        threading.Thread(target=self._accept_loop, daemon=True).start()

    def stop(self):
        """Close the listening socket and end the accept loop."""
        self._stopping = True
        try:
            self.sock.close()
        except OSError:
            pass

    def _accept_loop(self):
        """Accept connections until stop() closes the listening socket."""
        while not self._stopping:
            try:
                connection, _ = self.sock.accept()
            except OSError:
                break
            threading.Thread(target=self._handle_connection, args=(connection,), daemon=True).start()

    @staticmethod
    def _pipe(source, destination):
        """Copy bytes one way until the source ends, then half-close the destination."""
        try:
            while True:
                data = source.recv(65536)
                if not data:
                    break
                destination.sendall(data)
        except OSError:
            pass
        finally:
            try:
                destination.shutdown(socket.SHUT_WR)
            except OSError:
                pass

    def _handle_connection(self, connection):
        """Serve one proxy connection: CONNECT tunnels bytes both ways, anything else is forwarded absolute-URI."""
        try:
            head = b''
            while b'\r\n\r\n' not in head:
                chunk = connection.recv(65536)
                if not chunk:
                    return
                head += chunk
            header_block, _, body = head.partition(b'\r\n\r\n')
            first_line = header_block.split(b'\r\n', 1)[0].decode('latin1')
            self.recorded.append(first_line)
            method, target, _version = first_line.split(' ', 2)
            if method == 'CONNECT':
                self._tunnel(connection, target)
            else:
                self._forward(connection, method, target, header_block, body)
        except Exception:
            # The proxy must never kill the test: a malformed or interrupted connection is simply dropped.
            pass
        finally:
            try:
                connection.close()
            except OSError:
                pass

    def _tunnel(self, connection, target):
        """Answer a CONNECT with 200 and pipe bytes between client and target until either side ends."""
        host, port = target.rsplit(':', 1)
        upstream = socket.create_connection((host, int(port)), timeout=5)
        connection.sendall(b'HTTP/1.1 200 Connection established\r\n\r\n')
        to_upstream = threading.Thread(target=self._pipe, args=(connection, upstream), daemon=True)
        to_client = threading.Thread(target=self._pipe, args=(upstream, connection), daemon=True)
        to_upstream.start()
        to_client.start()
        to_upstream.join()
        to_client.join()
        upstream.close()

    def _forward(self, connection, method, target, header_block, body):
        """Forward an absolute-URI request to its origin in origin form and copy the response back."""
        parsed = urllib.parse.urlparse(target)
        upstream = socket.create_connection((parsed.hostname, parsed.port or 80), timeout=5)
        origin_form = '{0} {1}{2} HTTP/1.1\r\n'.format(
            method, parsed.path or '/', ('?' + parsed.query) if parsed.query else '')
        upstream.sendall(origin_form.encode() + header_block.split(b'\r\n', 1)[1] + b'\r\n\r\n' + body)
        while True:
            data = upstream.recv(65536)
            if not data:
                break
            connection.sendall(data)
        upstream.close()


def _loopback_ipv6_available():
    """Whether this host can bind an IPv6 loopback address."""
    try:
        with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as probe:
            probe.bind(('::1', 0))
            return True
    except OSError:
        return False


def _localhost_resolves_both_families():
    """Whether 'localhost' resolves to both an IPv4 and an IPv6 address on this host."""
    try:
        resolved_families = {info[0] for info in socket.getaddrinfo('localhost', 80, socket.AF_UNSPEC, socket.SOCK_STREAM)}
    except socket.gaierror:
        return False
    return {socket.AF_INET, socket.AF_INET6} <= resolved_families


def _free_port():
    """An ephemeral port this host is not currently listening on."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


def _failed_dial_reports(capsys):
    """The operational report lines the failed dial attempts printed, in order."""
    return [line for line in capsys.readouterr().out.splitlines()
            if line.startswith(FAILED_DIAL_REPORT_PREFIX)]


@pytest.fixture
def dual_stack_origin():
    """Dual-stack localhost origin on one ephemeral port; skips when this host cannot serve or resolve both families on loopback."""
    if not _loopback_ipv6_available():
        pytest.skip('loopback IPv6 is unavailable on this host')
    if not _localhost_resolves_both_families():
        pytest.skip("'localhost' does not resolve to both address families on this host")
    port = _free_port()
    servers = []
    for server_class, address, family_tag in ((_V4Server, '127.0.0.1', 'ipv4'),
                                              (_V6Server, '::1', 'ipv6')):
        server = server_class((address, port), _RecordingHandler)
        server.tag = family_tag
        server.recorded = []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
    origin = DualStackOrigin(port, servers)
    yield origin
    for server in origin.servers.values():
        server.shutdown()
        server.server_close()


@pytest.fixture
def v4_origin():
    """Single-family HTTP origin on 127.0.0.1 with an ephemeral port."""
    port = _free_port()
    server = _V4Server(('127.0.0.1', port), _RecordingHandler)
    server.tag = 'ipv4'
    server.recorded = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture(scope='session')
def localhost_certificate(tmp_path_factory):
    """A self-signed certificate for localhost generated with the openssl CLI; tests skip without it."""
    if shutil.which('openssl') is None:
        pytest.skip('the openssl CLI is unavailable; no test certificate can be generated')
    folder = tmp_path_factory.mktemp('tls')
    certificate_path = folder / 'cert.pem'
    key_path = folder / 'key.pem'
    generated = subprocess.run(
        ['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
         '-keyout', str(key_path), '-out', str(certificate_path),
         '-days', '1', '-subj', '/CN=localhost',
         '-addext', 'subjectAltName=DNS:localhost'],
        capture_output=True,
    )
    if generated.returncode != 0:
        pytest.skip('openssl could not generate a test certificate')
    return str(certificate_path), str(key_path)


@pytest.fixture
def v4_tls_origin(localhost_certificate):
    """Single-family HTTPS origin on 127.0.0.1 serving the generated localhost certificate."""
    certificate_path, key_path = localhost_certificate
    port = _free_port()
    server = _V4Server(('127.0.0.1', port), _RecordingHandler)
    server.tag = 'ipv4-tls'
    server.recorded = []
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certificate_path, key_path)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def mini_proxy():
    """A minimal local HTTP proxy on 127.0.0.1, torn down with the test."""
    proxy = MiniProxy()
    proxy.start()
    yield proxy
    proxy.stop()


def test_ipv6_preference_overrides_the_os_address_order(dual_stack_origin):
    """With the ipv6 preference the IPv6 server answers even when the OS presents the IPv4 address first."""
    response = familytransport.build_session('ipv6').get(dual_stack_origin.url, timeout=REQUEST_TIMEOUT)
    assert response.json()['server'] == 'ipv6'


def test_ipv4_preference_overrides_the_os_address_order(dual_stack_origin):
    """With the ipv4 preference the IPv4 server answers even when the OS presents the IPv6 address first."""
    response = familytransport.build_session('ipv4').get(dual_stack_origin.url, timeout=REQUEST_TIMEOUT)
    assert response.json()['server'] == 'ipv4'


def test_wire_format_is_unchanged(dual_stack_origin):
    """The preference reorders dialing only: the server sees the stock Host header and path."""
    familytransport.build_session('ipv6').get(dual_stack_origin.url, timeout=REQUEST_TIMEOUT)
    recorded = dual_stack_origin.recorded_requests('ipv6')[-1]
    assert recorded['headers'].get('Host') == 'localhost:{0}'.format(dual_stack_origin.port)
    assert recorded['path'] == '/ping'


def test_fallback_when_the_preferred_family_refuses(dual_stack_origin, capsys):
    """With the preferred family's server down the call lands on the other family, and the failed attempt is reported."""
    dual_stack_origin.stop('ipv6')
    response = familytransport.build_session('ipv6').get(dual_stack_origin.url, timeout=REQUEST_TIMEOUT)
    assert response.json()['server'] == 'ipv4'
    reports = _failed_dial_reports(capsys)
    assert any('::1' in report and 'ipv6' in report for report in reports)


def test_both_families_down_raises_the_wrapped_transport_error(dual_stack_origin, capsys):
    """With every resolved address refusing, the call fails with the stock wrapped error and one report per failed attempt."""
    dual_stack_origin.stop('ipv4')
    dual_stack_origin.stop('ipv6')
    resolved_count = len(socket.getaddrinfo('localhost', dual_stack_origin.port,
                                            socket.AF_UNSPEC, socket.SOCK_STREAM))
    with pytest.raises(requests.exceptions.ConnectionError) as caught:
        familytransport.build_session('ipv6').get(dual_stack_origin.url, timeout=REQUEST_TIMEOUT)
    assert 'Failed to establish a new connection' in str(caught.value)
    assert len(_failed_dial_reports(capsys)) == resolved_count


def test_first_attempt_success_produces_no_failure_report(dual_stack_origin, capsys):
    """A connection accepted on its first resolved address prints no connection-failure report."""
    familytransport.build_session('ipv6').get(dual_stack_origin.url, timeout=REQUEST_TIMEOUT)
    assert FAILED_DIAL_REPORT_PREFIX not in capsys.readouterr().out


def test_http_through_the_proxy_keeps_the_stock_absolute_uri_form(v4_origin, mini_proxy):
    """An http call through the proxy reaches the proxy with the absolute-URI request line and is forwarded to the origin in origin form."""
    response = familytransport.build_session('ipv6').get(
        'http://localhost:{0}/ping'.format(v4_origin.server_port),
        proxies={'http': 'http://127.0.0.1:{0}'.format(mini_proxy.port)},
        timeout=REQUEST_TIMEOUT,
    )
    assert response.status_code == 200
    assert mini_proxy.recorded[0] == 'GET http://localhost:{0}/ping HTTP/1.1'.format(v4_origin.server_port)
    assert v4_origin.recorded[-1]['path'] == '/ping'


def test_direct_https_call_goes_through_the_chain(v4_tls_origin, localhost_certificate):
    """A direct https call dials through the chain's HTTPS connection classes and verifies the hostname; this is the production Bot API path."""
    certificate_path, _ = localhost_certificate
    response = familytransport.build_session('ipv6').get(
        'https://localhost:{0}/ping'.format(v4_tls_origin.server_port),
        verify=certificate_path,
        timeout=REQUEST_TIMEOUT,
    )
    assert response.status_code == 200


def test_https_through_the_proxy_uses_the_stock_connect_tunnel(v4_tls_origin, mini_proxy, localhost_certificate):
    """An https call through the proxy reaches the proxy as a CONNECT tunnel and the TLS handshake completes inside it."""
    certificate_path, _ = localhost_certificate
    response = familytransport.build_session('ipv6').get(
        'https://localhost:{0}/ping'.format(v4_tls_origin.server_port),
        proxies={'https': 'http://127.0.0.1:{0}'.format(mini_proxy.port)},
        verify=certificate_path,
        timeout=REQUEST_TIMEOUT,
    )
    assert response.status_code == 200
    assert any(line.startswith('CONNECT localhost:') for line in mini_proxy.recorded)