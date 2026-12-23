# Proposal

## Why

The grafana input only understands the legacy Grafana webhook payload — a
single-alert JSON object with `ruleName` and `evalMatches` fields. That format
came from legacy dashboard alerts, which recent Grafana versions removed.
Current Grafana (unified alerting, the default since Grafana 9) sends an
Alertmanager-style batch payload: one POST carries an `alerts[]` array, and
each alert has `labels`, `annotations`, and its own `status`. A POST from a
current Grafana raises `KeyError` in the handler and answers HTTP 500, so
every alert is silently lost.

## What Changes

- **BREAKING**: the grafana input parses the unified alerting webhook payload
  instead of the legacy one. Legacy payloads are no longer accepted; there is
  no backward compatibility and no format detection.
- One event per alert: each POST is fanned out over the `alerts[]` array. Each
  event carries every top-level payload field except `alerts` itself (the
  group context — `receiver`, `orgId`, `commonLabels`, `commonAnnotations`,
  `groupLabels`, `groupKey`, `externalURL`, `version`, `truncatedAlerts`,
  `state`, `title`, `message`) overridden by that alert's own fields
  (`status`, `labels`, `annotations`, `startsAt`, `endsAt`, `values`,
  `generatorURL`, `fingerprint`, `silenceURL`, `dashboardURL`, `panelURL`,
  `imageURL`); the per-alert `status` wins over the group-level `status`.
- `rule_name` is derived from `labels.alertname` with the existing
  normalization (lowercase, runs of non-alphanumeric characters become
  underscores) and keeps selecting the notification template.
- `full_message` becomes `"[alertname] <text>"`, where `<text>` is
  `annotations.summary`, falling back to `annotations.description` (proposed
  default — confirm on review).
- Alerts with `status: resolved` are delivered too; the input does not filter
  by status.
- The evalMatches split delivery is removed: the concept does not exist in the
  unified format (its closest relative, `values`, is a plain map, not a list).
- A malformed payload (invalid JSON, missing or empty `alerts[]`, or an alert
  without `labels.alertname`) is answered with HTTP 400 and logged instead of
  crashing the request handler with an unhandled 500 (proposed default —
  confirm on review).
- HMAC signature verification and webhook authentication stay out of scope.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `input-grafana`: the event-derivation requirement is reworked for the
  unified payload (one event per alert, group-field inheritance, new
  `rule_name`/`full_message` sources); the two evalMatches delivery
  requirements are removed; a grouped-payload fan-out requirement and a
  malformed-payload rejection requirement are added.

## Impact

- `src/observer/input/grafana.py`: payload parsing and event construction
  are rewritten.
- `src/observer/webhookhelper.py`: minimal change so the handler can answer
  400 for a malformed payload while staying generic for other inputs.
- Tests rebuilt on unified-format payloads: `tests/unit/test_grafana.py`,
  `tests/integration/test_grafana_delivery.py`,
  `tests/integration/test_failure_handling.py`,
  `tests/integration/conftest.py`.
- No configuration change (`listen`, `outputs` stay as they are); example
  configs and templates are unaffected.
- External contract: a Grafana webhook contact point must point at this
  service's `/grafana/` URL; nothing to change on the observer side.