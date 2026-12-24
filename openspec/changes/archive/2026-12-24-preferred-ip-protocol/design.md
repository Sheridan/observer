# Design

## Context

See proposal.md — Why. Constraints that shape the approach:

- The current `ipv4` option works by reassigning `urllib3.util.connection.allowed_gai_family`
  (a monkey-patch of an external library), which is not allowed anymore.
- Installed and pinned stack: Python 3.14, urllib3 2.8.1, requests 2.34.2
  (`uv.lock`; the Gentoo ebuild tracks the system packages).
- A throwaway prototype of the chosen approach ran against this exact stack
  (disposable scripts under `trash/` or `/tmp`, never committed): preferred-family-first
  dialing over real dual-stack sockets, fallback when the preferred family refuses,
  TLS/SNI and hostname verification intact, the stock proxy path working for both
  http and https, unchanged wire format, and a real `api.telegram.org` round trip.
- The only outbound HTTP traffic in the system is the telegram output's Bot API calls;
  the proxy section is global and assembled once (`network-proxy` capability).

## Goals / Non-Goals

**Goals:**

- Config-driven address-family preference (`preferred_protocol`, default `ipv6`)
  with automatic fallback to the other family.
- Zero reassignment of external-library attributes; subclassing only.
- Preserve everything the delivery path already guarantees: wire format,
  TLS verification, proxy behavior, non-fatal failure handling, retry queue.
- Bounded connection-establishment delay so a blackholed preferred family
  cannot stall delivery for the OS TCP timeout.
- Failed connection attempts visible in the operational log — including the
  ones that end in a successful fallback, which urllib3 would otherwise
  collapse into the single final error.

**Non-Goals:**

- Connection pooling / keep-alive optimization (today's `requests.post` already
  creates a session per call; parity is enough).
- Happy-eyeballs-style parallel racing of families (the requirement is ordered
  attempts, not racing).
- Per-request or per-target protocol overrides; changing proxy semantics.
- Making the connect-timeout constant configurable.

## Decisions

1. **Transport mechanism: subclass chain over the requests/urllib3 extension
   points.** `requests.Session` → custom `HTTPAdapter` (override
   `init_poolmanager`, a documented subclassing point) → custom `PoolManager`
   (override `pool_classes_by_scheme` at instance level — `PoolManager.__init__`
   says "Locally set the pool classes and keys so other PoolManagers can
   override them") → custom `HTTP(S)ConnectionPool` (class attribute
   `ConnectionCls`) → custom `HTTP(S)Connection` overriding `_new_conn`.
   The overridden `_new_conn` resolves with `getaddrinfo(AF_UNSPEC)`, stably
   reorders the addresses preferred-family-first, and dials them in order with
   the same per-address socket handling and error wrapping
   (`NameResolutionError` / `ConnectTimeoutError` / `NewConnectionError`) that
   urllib3 2.8.1's own `create_connection` + `_new_conn` produce, so retry and
   error semantics downstream are unchanged.
   *Alternatives:* monkey-patching `allowed_gai_family` (forbidden); rewriting
   the URL to a pinned IP plus `server_hostname` injection plus plugin-level
   retries (touches URL/Host/SNI semantics, many proxy edge cases — rejected);
   replacing `requests` with a hand-rolled transport (reimplementation cost —
   rejected).

2. **The preference reaches connections through a `_new_pool` override, not
   through `connection_pool_kw`.** The pool key is a fixed-field namedtuple
   built from the whole request context before `_new_pool` runs; the prototype
   showed any extra context key dies with
   `TypeError: PoolKey.__new__() got an unexpected keyword argument
   'key_preferred_protocol'`. `PoolManager._new_pool` is documented "intended
   to be overridden for customization" and runs after the key is built, so the
   override copies the request context, adds `preferred_protocol`, and calls
   the parent — the value lands in the pool's `conn_kw` and from there in
   `ConnectionCls(...)`. Stock `ProxyManager` pools never see the key.

3. **New module `src/observer/familytransport.py`.** The chain (~150 lines:
   pure `order_addresses(infos, preferred_protocol)` plus the six classes plus
   the `build_session(preferred_protocol)` factory) is transport plumbing, not
   telegram policy; `messagebuffer.py` is the precedent for top-level plumbing
   modules. `telegram.py` keeps option handling, buffering, and delivery.
   Socket options are applied with a small inline helper instead of importing
   urllib3's private `_set_socket_options`, trimming the private surface to
   `_new_conn` and `_dns_host` (both unavoidable — they are where the dial
   happens).

4. **One session per Bot API call, built by `build_session`.** `_query` replaces
   `requests.post(url, ...)` with
   `with familytransport.build_session(...) as session: session.post(...)`.
   This mirrors today's semantics exactly (the module-level `requests.post`
   creates and closes a session per call), so there is no shared `Session`
   state to reason about across the dispatcher thread and the immediate-delivery
   sender — including the cookie-jar edge a custom `api_url` could introduce.
   *Alternative:* one shared session per plugin (keep-alive for free, but
   `requests.Session` carries no thread-safety guarantee and the plugin is
   called from two threads); rejected for this change, revisit together with
   a pooling task if connection churn ever matters.
   The factory is also the single test seam: unit tests monkeypatch
   `familytransport.build_session` with a recording fake session, replacing the
   current `requests.post` patches.

5. **`check_options`: default, validate, reject the legacy key.**
   `preferred_protocol` absent → `ipv6`; a value other than `ipv6`/`ipv4` →
   `ValueError` naming the value and the accepted ones; the removed `ipv4` key
   present → `ValueError` stating it is no longer supported and pointing at
   `preferred_protocol`. No silent compatibility mapping — the user decision
   was "no backward compatibility", and a loud startup error matches the
   existing gate-hardening pattern (missing tokens raise `ValueError`).

6. **Bounded connect timeout: `timeout=(CONNECT_TIMEOUT_SECONDS, None)` with
   the constant 5 in `telegram.py`.** The new `ipv6`-first default can turn a
   previously working v4 delivery into a stall when a network blackholes IPv6
   (packets dropped, no RST): without a bound, each attempt waits the OS TCP
   timeout (~2 minutes on Linux) before falling back. `requests` maps the tuple
   to `Timeout(connect=5, read=None)` — connect is bounded, the read side stays
   unbounded exactly as today (verified against the installed stack). A refused
   or unreachable preferred family fails fast regardless and falls back
   immediately. *Flagged as vetoable:* if the team prefers zero behavior
   change beyond the option itself, drop the timeout and accept the stall risk.

7. **The proxy path stays stock.** `proxy_manager_for` is not overridden: when
   a proxy is enabled, the proxy determines the target's addressing (and for
   socks5 the socks library does), so the local preference only orders direct
   connections — ordering the connection to the proxy host itself would add
   risk with no user-visible gain. The spec scenario covers the interaction.

8. **`urllib3` becomes a declared direct dependency, bounded `>=2,<3`.** The
   new code imports urllib3 modules directly; today it arrives only
   transitively through `requests`. The bound reflects that the chain subclasses
   urllib3 2.x internals validated against 2.8.1; a 3.x major may rearrange
   them. `pyproject.toml` gains `urllib3>=2,<3`; the Gentoo ebuild RDEPEND
   gains `dev-python/urllib3` (matching the existing bare-name style); `uv.lock`
   refreshes with `uv lock`.

9. **Tests follow the prototype's proven checks.** Unit: `order_addresses`
   stable splits on fake resolver output; `check_options` default/validation/
   legacy-key rejections; existing telegram tests re-pointed at the
   `build_session` seam. Integration (`tests/integration`): real sockets —
   dual-stack `localhost` servers on `127.0.0.1` + `::1`, preference overrides
   the OS order, fallback when the preferred family is down, both-down produces
   the wrapped non-fatal transport error; skipped cleanly when loopback IPv6 is
   unavailable. The prototype scripts are the source material (recreated under
   `trash/` if needed — they are not committed).

10. **Every failed dial attempt is reported as an operational log line.**
    The `_new_conn` override prints one line per failed address with
    `print(..., flush=True)` — the project's always-visible operational
    channel (the same one `telegram.py` uses for API failures and
    `MessageBuffer` uses for delivery failures); the debugger channel is
    debug-only and would hide fallbacks in production runs. The line carries
    the dialed address, its family label (`ipv4`/`ipv6`), the failure reason,
    and a continuation note ("trying the next resolved address" or "no
    resolved addresses left"). `familytransport` reports directly in the
    project's print-based style — no callback plumbing into the chain. A
    connection that succeeds on its first address prints nothing.

## Risks / Trade-offs

- [Private urllib3 seams: `_new_conn`, `_dns_host`] → version bound `>=2,<3`;
  integration tests dial for real, so a library upgrade that moves the seams
  fails the suite loudly instead of silently reverting to OS ordering.
- [IPv6 blackhole stalls delivery before fallback] → decision 6 bounds connect
  to 5 seconds; refused/unreachable families already fail fast.
- [Per-attempt reports on persistently degraded networks] → one line per
  failed address per delivery attempt, bounded by the flush and retry cadence;
  a first-attempt success prints nothing.
- [Hosts without IPv6 or with single-family records] → `getaddrinfo` returns
  only what exists; the preference is a no-op and behavior matches today's
  unpatched default.
- [Many resolved addresses per family] → within-family order from the resolver
  is preserved; every address of both families is still tried in order.
- [Existing test fixtures patch `requests.post`] → single `build_session` seam,
  mechanical fixture update (decision 4, 9).
- [Legacy configs fail at startup] → intended: no backward compatibility; the
  error message names the replacement option.

## Migration Plan

1. Operators using `ipv4: true` replace it with `preferred_protocol: ipv4`
   (IPv6 becomes the fallback) or delete the key (IPv6 preferred, IPv4
   fallback — the new default).
2. Restart the service; no state or data migration (tokens, rotation, and
   pending batches are unaffected).
3. Rollback is a revert of the change commit: the old `ipv4` semantics return,
   and configs written for the new option fail the old `check_options` loudly.

## Open Questions

- Whether the option should later accept an explicit full ordering
  (e.g. `protocol_priority: [ipv6, ipv4]`); the current single-value contract
  is what the specs describe, and extending it later does not change this
  design's approach.
- Tuning of the 5-second connect constant after real-world observation of
  fallback latency on affected networks.
