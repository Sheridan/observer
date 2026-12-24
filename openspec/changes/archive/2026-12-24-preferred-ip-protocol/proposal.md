# Proposal

## Why

The telegram output's `ipv4` option is all-or-nothing: forcing IPv4 gives up
working IPv6 connectivity, and leaving it off hands address ordering to the
operating system, which is not configurable and on typical dual-stack hosts
prefers IPv4 anyway. The option is also implemented by monkey-patching
urllib3's `allowed_gai_family` hook — reassigning an attribute of an external
library, which this project does not allow.

## What Changes

- **BREAKING**: remove the telegram output's `ipv4` option, with no backward
  compatibility: a configuration that still sets `ipv4` fails at startup with
  an error pointing at the replacement option, instead of silently changing
  behavior.
- Add a `preferred_protocol` option to the telegram output, accepting `ipv6`
  or `ipv4` and defaulting to `ipv6`. Outbound Bot API connections resolve
  both the A and AAAA records of the API host, dial the preferred family
  first, and fall back to the other family when the preferred attempt fails
  to connect. Every failed connection attempt is reported to the operational
  log (attempted address, address family, failure reason), so fallback and
  connectivity problems stay visible even when a later attempt succeeds. When
  all attempts fail, the existing failure handling applies unchanged (report,
  batch retry queue).
- Replace the urllib3 monkey-patch with subclassing of the requests/urllib3
  extension points (adapter, pool manager, connection pools, connection
  class); no attribute of an external library is reassigned. The approach was
  validated by a throwaway prototype against the pinned urllib3 2.8.1 /
  requests 2.34.2: preferred-family-first dialing, fallback, TLS/SNI
  integrity, the stock proxy path, and unchanged wire format all hold.
- Declare `urllib3` as a direct dependency in `pyproject.toml` and the Gentoo
  ebuild RDEPEND: the new code imports urllib3 directly, but today it is only
  pulled in transitively through `requests`.
- Update `doc/configuration.md` and `doc/output-telegram.md` for the removed
  and new option (neither the bundled example configs nor the packaged config
  carry `ipv4`, so they need no edit).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `output-telegram`: the "Optional IPv4-only mode" requirement is replaced by
  a "Preferred IP protocol" requirement — the `preferred_protocol` option
  (`ipv6`/`ipv4`, default `ipv6`), preferred-family-first dialing of resolved
  addresses with fallback to the other family, operational-log reporting of
  every failed connection attempt, unchanged all-fail handling, the proxy
  interaction (the proxy determines target addressing), and startup rejection
  of the removed `ipv4` key and of invalid `preferred_protocol` values.

## Impact

- Code: `src/observer/output/telegram.py` (option handling; requests through
  a per-plugin session instead of the `requests.post` module function) and a
  new transport module under `src/observer/` holding the preferred-family
  chain (address ordering, adapter, pool manager, pools, connection classes).
- Dependencies: `pyproject.toml`, `packaging/gentoo/app-admin/observer/observer-9999.ebuild`
  (direct `urllib3`).
- Tests: `tests/unit/test_telegram.py` (replace the `ipv4` default test; add
  option-validation and address-ordering tests), plus integration tests for
  the real dialing order, fallback, and the failed-attempt reports.
- Documentation: `doc/configuration.md`, `doc/output-telegram.md`.
- Specs: delta file for `output-telegram`; the main spec syncs on archive.
