# Tasks

All code follows the naming and comment conventions in `openspec/config.yaml`
(descriptive names, a brief purpose comment on every class, function, field,
and module-level constant; prose in English).

## 1. Test tooling and scaffolding

- [x] 1.1 Create `requirements-dev.txt` with `pytest` (the only new dependency;
  `requests` is already a runtime dependency of the app). Verify:
  `pip install -r requirements-dev.txt` succeeds and `pytest --version` runs.
- [x] 1.2 Create `tests/conftest.py` that puts `src` on `sys.path` so tests can
  `import observer` without installation. Verify:
  `python -m pytest tests --collect-only` starts without import errors (exit
  code 5 "no tests collected" is acceptable at this stage).
- [x] 1.3 Create `tests/unit/conftest.py` with two fixtures: one that injects a
  plain options dict into `st.ST._options` and restores the previous value
  afterwards, and one recording fake output router (records every
  `send_message(message, targets)` call). Verify: add a smoke test
  `tests/unit/test_state.py` asserting `st.ST.options()` returns the injected
  dict and that the fake router records calls; `pytest tests/unit` passes.
- [x] 1.4 Add a `test` target to the `Makefile` running `pytest tests`. Verify:
  `make test` runs the smoke test from 1.3 and passes.

## 2. Telegram `api_url` option and output unit tests

- [x] 2.1 Implement the `api_url` option in `src/observer/output/telegram.py`:
  default it to `https://api.telegram.org` in `check_options`, and build the
  request URL in `_query` from the option plus the standard `/bot<token>/<method>`
  path. Add unit tests (monkeypatched `requests.post` recording calls) for:
  default when `api_url` is omitted, custom base URL used as configured, and
  path structure preserved. Verify: those unit tests pass.
- [x] 2.2 Add unit tests for existing telegram behavior: `check_options`
  defaults `ipv4` to `False`; `send_message` finds the named target and calls
  `_query` once per room with `chat_id`, `text`, `parse_mode: HTML`,
  `disable_web_page_preview: True`; `target_exists` matches configured targets.
  `_query` is monkeypatched to record calls. Verify: tests pass without network
  access.

## 3. Unit tests for core logic

- [x] 3.1 Formatter (`src/observer/formatter/formatter.py`): write unit tests
  using a temp templates folder and the options fixture — template resolution
  order (plugin/rule → global/rule → plugin/default → global/default), `{include
  X}` expansion, variable substitution (`{$Ymd}`-style timestamp parts, plain
  keys, `__all__` as JSON), and that `format` does not mutate the caller's
  message dict. Verify: tests pass.
- [x] 3.2 Rule matching (`src/observer/input/base/inputplugin.py`): write unit
  tests instantiating `InputPlugin` with injected options — positive match
  returns groupdict plus `rule_name`, negative pattern suppresses a positive
  match, empty negative pattern compiles to `None`, `match_rules` returns the
  first matching rule, `make_rule_name` sanitizes ("High CPU > 90%" →
  "high_cpu_90_"). Verify: tests pass.
- [x] 3.3 Config defaults (`src/observer/configuration/configparser.py`): write
  unit tests that a minimal YAML config gets `proxy.enabled: False` and
  `debug: False` defaults, and that a config with `proxy` lacking `enabled`
  defaults it to `True`. Verify: tests pass.
- [x] 3.4 Proxy URL building (`src/observer/configuration/netproxy.py`): write
  unit tests for the requests proxy dict with credentials (user/pass quoted),
  without credentials, and disabled (empty dict). Verify: tests pass.
- [x] 3.5 Session storage (`src/observer/configuration/sessionstorage.py`):
  write unit tests that `load` returns `{}` for a missing file and that
  `store`/`load` round-trip data into `<folder>/<type>_<name>.yaml` under a
  temp folder. Verify: tests pass.
- [x] 3.6 Grafana webhook derivation (`src/observer/input/grafana.py`): write
  unit tests calling `InputGrafana.webhook(body)` with the recording fake
  router — an alert without `evalMatches` produces one message with derived
  `rule_name` and `full_message` "[ruleName] message"; an alert with two
  `evalMatches` (one with tags) produces one message per match carrying
  `matched_metric`, `matched_value`, and `matched_tag_<key>` fields and no
  `evalMatches`. Verify: tests pass.

## 4. Integration harness

- [x] 4.1 Create `tests/integration/conftest.py` with the pseudo Telegram Bot
  API fixture: a stdlib HTTP server on `127.0.0.1` with an ephemeral port that
  records every POST (path and form fields) and replies with a configurable
  response (default `200` with an `ok` JSON body, switchable to `500`), torn
  down with the test. Verify: add a harness smoke test that POSTs to the
  fixture and sees the recorded request; `pytest tests/integration` passes.
- [x] 4.2 Extend the integration conftest with the observer process fixture and
  helpers: a config/template generator writing into the pytest `tmp_path`
  (free-port helper binding port 0, temp logfile path, created temp storage
  folder, `default.tpl`, telegram `api_url` pointing at the pseudo Bot API with
  a fake token, `session_storage` folder, `templates_path`); a `subprocess.Popen`
  runner using `PYTHONPATH=src python -m observer <config>` with stdout/stderr
  captured to per-test files and the process terminated in teardown; a
  `wait_until(predicate, timeout)` polling helper; and a webhook-readiness
  wait for the grafana port. Verify: add the startup scenario test — observer
  starts and the "I am alive" message is recorded by the pseudo Bot API for
  every configured target; the test passes.
- [x] 4.3 Add the `tests/integration` line to the project layout section of
  `openspec/config.yaml` (integration tests live in `tests/integration`).
  Verify: the line is present and `openspec validate add-test-suite` passes.

## 5. Integration scenarios

- [x] 5.1 Grafana single delivery: start the observer with a grafana input and
  a telegram target; wait for webhook readiness; POST an alert JSON without
  `evalMatches`. Assert exactly one `sendMessage` is recorded whose text is the
  rendered template content for the alert. Verify: test passes.
- [x] 5.2 Grafana split delivery: POST an alert with two `evalMatches` (one
  carrying tags). Assert two `sendMessage` calls are recorded, each rendering
  its own matched metric/value (and tag) fields. Verify: test passes.
- [x] 5.3 Logfile delivery: generate a config with one logfile rule, pre-write
  the temp logfile with a matching line, and pre-seed the session storage file
  with the rule position `0` (per design decision 3). Start the observer.
  Assert one message is delivered and the storage file still holds the
  position. Verify: test passes.
- [x] 5.4 Journald delivery: add a journald availability guard (the `systemd`
  journal module imports, a `journal.Reader()` constructs, and `logger` is on
  PATH); skip the test with a clear reason when unavailable. When available:
  generate a config with a rule matching a dedicated per-run identifier
  (`observer-test-<uuid>`), start the observer, wait for the startup message,
  inject one matching entry via `logger -t <identifier> "<message>"`, and
  assert one message is delivered. Verify: test passes on a host with an
  accessible journal and skips elsewhere.
- [x] 5.5 Non-fatal delivery failures: set the pseudo Bot API response to `500`,
  start the observer, and POST a grafana alert. Assert the process is still
  running and the failed `sendMessage` attempt is recorded; then switch the
  response back to `200` and assert a second alert is still delivered. Verify:
  test passes.

## 6. Final verification and documentation

- [x] 6.1 Run the full suite via `make test`: all unit and integration tests
  pass (journald tests pass or skip with a reason depending on the host).
  Record the outcome. Verify: green run.
- [x] 6.2 Add a short "Tests" section to `README.md`: install dev
  requirements, run `make test`, what the two layers cover (`tests/unit` vs
  `tests/integration`), and the journald skip note. Verify: the documented
  commands run as written.

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.