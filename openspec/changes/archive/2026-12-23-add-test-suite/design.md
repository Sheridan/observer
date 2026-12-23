# Design

## Context

See proposal.md — Why. Constraints that shape the approach:

- The whole app shares one lazily initialized singleton `st.ST`
  (`src/observer/st.py`) that loads config from `sys.argv[1]`; every plugin
  reads options through it.
- `src/observer/output/telegram.py` hardcodes `https://api.telegram.org` when
  building request URLs.
- Inputs run in daemon-less threads started by `ThreadHelper.start()`; the
  grafana input serves its webhook with an embedded Bottle server.
- The journald input reads the real systemd journal with `seek_tail()`, so it
  only sees entries present at or after reader start.
- There are no test dependencies, no pytest configuration, and the Makefile
  only has a `start` target.

## Goals / Non-Goals

**Goals:**

- Two test layers: `tests/unit` (isolated logic, no network, no subprocesses)
  and `tests/integration` (observer running as a real process, events injected
  through real inputs, results asserted through pseudo services).
- Integration tests are deterministic and self-contained: per-test temporary
  configurations, templates, storage folders, log files, and ephemeral ports.
- Journald integration tests skip gracefully where no journal is accessible.

**Non-Goals:**

- CI pipeline setup (runner choice and configuration are deferred).
- Testing the proxy feature against a real proxy; `api_url` plus the existing
  `proxy` option cover the transport seam sufficiently for tests.
- Refactoring the application for testability beyond the `api_url` option
  (for example, dependency injection for `journal.Reader` or `st.ST`).
- Performance or load testing.

## Decisions

### 1. Observer runs as a subprocess in integration tests

Tests launch `PYTHONPATH=src python -m observer <generated-config>` via
`subprocess.Popen`, capture stdout/stderr to per-test files for debugging, and
terminate the process in fixture teardown. This is true black-box testing and
matches production startup exactly.

Alternative considered: in-process execution. Rejected — it would require
replacing the `st.ST` singleton and `sys.argv` handling, and it would not
exercise the real entry point.

### 2. Pseudo Telegram Bot API as a pytest fixture

A fixture starts a small HTTP server (stdlib `http.server` in a thread) on
`127.0.0.1` with an ephemeral port. It records every `POST` (path and form
fields) and replies with a configurable response — `200` with an `ok` JSON body
by default, switchable to `500` to test the non-fatal failure requirement. The
generated test config sets `api_url` to the fixture's address and uses a fake
token; no real Telegram traffic is possible.

### 3. Generated per-test configurations and templates

The integration harness writes the observer config and templates into the
pytest `tmp_path` directory for each test: ephemeral webhook port (found by
binding a socket to port 0 and releasing it), temporary log file path,
temporary storage folder (created — `SessionStorage.store` does not create
missing directories), and a minimal `default.tpl`. Generating configs avoids
port/path collisions between tests and keeps every test independent. Static
fixture configs were rejected for this reason.

Test configs never set `ipv4` on the telegram output: the plugin mutates a
global urllib3 setting when enabled, which would leak across tests in one
interpreter.

The logfile input seeks to the end of the file when no position is stored, so
lines written before the process starts would be silently skipped. The harness
pre-seeds the session storage file (`input_logfile.yaml`) with the rule's
position set to `0`, making log content written before startup deterministic
input for the first scan.

### 4. Assertions poll instead of sleeping

A `wait_until(predicate, timeout)` helper polls the pseudo Bot API's recorded
requests (and storage files) until the expected state appears or the timeout
expires. No fixed `sleep` in assertions; timeouts are generous (seconds, not
milliseconds) because delivery goes through threads and a subprocess. The same
helper waits for the grafana webhook port to accept connections before a test
POSTs to it, since the Bottle server starts in a thread after process spawn.

### 5. Journald: inject into the real system journal, skip when unavailable

Injection uses `logger -t <identifier> "<message>"` with a dedicated
per-run identifier (e.g. `observer-test-<uuid>`); the input rule's positive
pattern matches `"<identifier>: <message>"`, so matching is deterministic.
The injection happens after the observer process is up (the harness first
waits for the startup "I am alive" delivery, which proves the process and the
pseudo Bot API are reachable). Because the journal reader uses `seek_tail()`
plus an initial `get_previous()`, an entry that lands just before reader start
is still picked up as the newest entry, so the ordering is safe.

A skip guard checks journal accessibility (the `systemd` journal module
imports and a `journal.Reader()` can be constructed); tests that need it are
skipped with a reason otherwise.

Trade-off accepted: tests write to the real system journal. Entries carry the
dedicated test identifier and are harmless; this matches the decision to run
against the working system journald rather than fake the reader.

### 6. Unit tests inject options through the singleton

A `tests/unit` fixture sets `st.ST._options` to a plain dict before each test
and restores the previous value afterwards. `st.ST.options()` then returns the
injected dict without touching `sys.argv`. No production test-seam API is
added; the fixture documents that it pokes a private attribute on purpose.

Plugin behavior is tested at the smallest seam: rule matching through
`InputPlugin.match_rules`/`match_rule` with compiled patterns from injected
options; grafana derivation through `InputGrafana.webhook(body)` with a
recording fake output router; telegram delivery through `OutputTelegram` with
`_query` monkeypatched to record calls.

### 7. Tooling: pytest, shared conftest, Makefile target

- `requirements-dev.txt` adds pytest as the only new dependency.
- `tests/conftest.py` puts `src` on `sys.path` so tests import `observer`
  without installation; `tests/unit/conftest.py` holds the options-injection
  and fake-router fixtures; `tests/integration/conftest.py` holds the pseudo
  Bot API, observer process, and journald helpers.
- Makefile gains a `test` target running `pytest tests`.
- The README gains a short "Tests" section (install dev requirements, run
  `make test`, journald skip note).
- `openspec/config.yaml` layout section gains the line: integration tests live
  in `tests/integration`.

### 8. Integration scenarios

Covered end-to-end flows, each asserting on messages recorded by the pseudo
Bot API:

1. Startup: the "I am alive" message is delivered to every configured target.
2. Grafana alert without `evalMatches`: exactly one message with the rendered
   template content.
3. Grafana alert with `evalMatches`: one message per match, each carrying its
   own matched fields.
4. Logfile: a rule match delivers one message and the read position is written
   to the session storage file.
5. Journald: an injected entry matching the rule delivers one message
   (skip-guarded).
6. Failure handling: with the pseudo Bot API answering `500`, the observer
   stays alive and keeps delivering subsequent messages.

## Risks / Trade-offs

- [Ephemeral port race: the harness releases a port, then Bottle binds it
  later] → window is tiny; a bind failure fails the test loudly and the port
  can be re-picked on retry.
- [Subprocess tests are slower and more brittle than unit tests] → keep the
  integration scenario list short (six scenarios), poll with generous timeouts,
  and capture process output to files so failures are diagnosable.
- [Journald tests depend on host state (accessible journal, `logger` present)]
  → skip guard with a clear reason; unit tests cover matching logic
  independently.
- [Tests writing to the real journal pollute it] → dedicated per-run
  identifier makes entries traceable and filterable.
- [Formatter calls `sys.exit()` when no template resolves] → the harness always
  writes a `default.tpl`, so resolution never falls through in tests.
- [`api_url` is a new production option] → optional with a default equal to the
  previous hardcoded URL; existing configs behave identically.

## Migration Plan

Additive change; no data migration. Rollback is a revert of the commit — the
only production-facing change is the optional `api_url` option.

## Open Questions

None — all decisions above are settled for this change.