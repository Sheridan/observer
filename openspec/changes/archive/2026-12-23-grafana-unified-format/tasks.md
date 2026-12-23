# Tasks

## 1. Rework the grafana input

- [x] 1.1 Replace legacy payload validation with unified-format rejection in `src/observer/input/grafana.py` (plus the minimal `src/observer/webhookhelper.py` adjustment that lets the handler answer a status): a body that is not a valid JSON object, an object without a non-empty `alerts` array, or any alert without `labels.alertname` must produce HTTP 400 and a log entry, with no event created. Replace the legacy cases in `tests/unit/test_grafana.py` with these rejection tests (invalid JSON, missing `alerts`, alert without `alertname`). Verify: `make test` passes with the new unit tests asserting the 400 behaviour and the absence of events.
- [x] 1.2 Implement per-alert fan-out and field mapping in `src/observer/input/grafana.py`: one event per `alerts[]` entry regardless of `status`; each event carries every top-level payload field except `alerts`, overridden by the alert's own fields (per-alert `status` wins); `rule_name` from `labels.alertname` via the existing `make_rule_name` normalization; `full_message` = "[alertname] " + `annotations.summary` falling back to `annotations.description`; resolved alerts delivered like firing ones; evalMatches split delivery removed. Update `tests/unit/test_grafana.py`: fan-out count, group-field inheritance, status override, no `alerts` key on events, rule_name normalization, summary/description fallback, resolved delivery. Verify: `make test` passes with the rewritten unit tests.

## 2. Rebuild integration tests on unified payloads

- [x] 2.1 Rework the `post_grafana_alert` helper in `tests/integration/conftest.py` to build unified-format payloads (top-level group fields plus an `alerts[]` array; single alert by default, fields overridable per call). Verify: the helper's default payload is accepted by the reworked input, checked through one delivery test turning green.
- [x] 2.2 Rewrite `tests/integration/test_grafana_delivery.py` for the unified format: a multi-alert POST fans out into one delivery per alert, `rule_name`/`full_message` derive from `labels.alertname`/`annotations`, a resolved alert is delivered, and no legacy-derived fields (`evalMatches`, `matched_metric`, `matched_value`, `matched_tag_*`) appear. Verify: `make test` passes.
- [x] 2.3 Update the payloads in `tests/integration/test_failure_handling.py` to the unified format so the failure scenarios keep exercising render/delivery failures. Verify: `make test` passes in full.

## Workflow follow-up

- Archive the change after the user reviews the proposal and specs; the lifecycle action commits and pushes the result automatically.