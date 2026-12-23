# Proposal

## Why

The project has no tests at all: logic is verified only by manually running the
service against real Grafana, journald, and Telegram. We need a repeatable test
strategy with two layers — unit tests for isolated logic and integration tests
that run the whole observer as a real process with a prepared configuration and
pseudo services emulating its external endpoints. The integration layer is
currently impossible for the telegram output because the Bot API base URL is
hardcoded, so test messages can never be intercepted without contacting the
real Telegram.

## What Changes

- Add a configurable Bot API base URL option (`api_url`) to the telegram output,
  defaulting to `https://api.telegram.org`; the integration tests point it at a
  local pseudo Bot API server.
- Add unit tests under `tests/unit` covering pure logic without external
  services: formatter (template resolution, includes, variable substitution),
  rule matching, config defaults, proxy URL building, session storage, and the
  grafana webhook message derivation with a recording fake router.
- Add integration tests under `tests/integration`: the observer is started as a
  subprocess with a generated test configuration; events are injected through
  each input (HTTP POST to the grafana webhook, appends to a temp logfile,
  injection into the running system journal) and results are asserted through
  the pseudo Bot API server. Includes a skip guard for environments without an
  accessible journald.
- Record the integration test location (`tests/integration`) in the project
  layout section of `openspec/config.yaml`.
- Add a `make test` target and the pytest development dependency.

## Capabilities

### New Capabilities

<!-- None: the test suite is tooling, not system behavior; specs are not
     required for it. -->

### Modified Capabilities

- `output-telegram`: the Bot API endpoint becomes configurable through a new
  `api_url` option; when omitted, the plugin keeps calling the public Telegram
  API, so existing configurations are unaffected.

## Impact

- `src/observer/output/telegram.py`: read the new `api_url` option (with a
  default in `check_options`) and build request URLs from it.
- `openspec/config.yaml`: layout section mentions `tests/integration`.
- `Makefile`: new `test` target; pytest added as a development dependency.
- New trees `tests/unit` and `tests/integration` (fixtures: test configurations,
  templates, pseudo Bot API harness).
- No behavior change for existing configurations: `api_url` is optional and its
  default preserves current behavior.