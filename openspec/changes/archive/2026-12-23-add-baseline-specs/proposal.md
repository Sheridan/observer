# Proposal

## Why

The project is moving to OpenSpec-managed development: every future behavior change should be planned as a reviewed delta against written specifications. Today the behavior of observer exists only implicitly in ~640 lines of Python and an example config — there are no specs. This change establishes the baseline that captures how the system behaves right now, so subsequent changes (starting with the planned defect fixes) can be proposed against a known contract.

## What Changes

- Adds baseline specifications for ten capabilities, documenting the current observable behavior as implemented ("as-is").
- No code, configuration, or dependency changes — documentation only.
- Defects discovered during exploration are explicitly out of scope here; they will be fixed in follow-up changes that update the affected specs (listed under Impact).

## Capabilities

### New Capabilities

- `configuration`: loading the YAML config file, applying defaults for optional sections, and startup validation.
- `rule-matching`: positive/negative regular-expression rules, first-match-wins semantics, and event production from matches.
- `input-journald`: ingestion of systemd journal entries filtered by rules.
- `input-logfile`: tail-style ingestion of log files with per-rule read positions persisted across restarts.
- `input-grafana`: reception of Grafana alert notifications over an HTTP webhook.
- `output-routing`: delivery of events to named targets across output plugins, plus the startup liveness notification.
- `output-telegram`: delivery of formatted messages to Telegram chats via the Bot API.
- `message-formatting`: template selection with a fallback chain, `{$field}` variable substitution, and `{include}` composition.
- `session-storage`: durable per-plugin state in YAML files.
- `network-proxy`: optional proxying of outbound HTTP(S) traffic.

### Modified Capabilities

None — the project has no existing specs yet.

## Impact

- New specification files only (under `openspec/`); no runtime code, APIs, or dependencies are touched.
- Known defects intentionally **not** fixed by this change; each will be addressed by a follow-up change that updates the affected specs:
  1. `observer/input/grafana.py`: the eval-matches split delivers the base message instead of the per-match message, and dict-shaped alert tags abort processing — the baseline therefore specs only the no-eval-matches delivery path.
  2. `observer/formatter/formatter.py`: rendering removes `timestamp` from the shared event dict, so delivering one event to a second target fails — the baseline does not promise multi-target delivery of a single event.
  3. `observer/output/telegram.py`: a non-200 API response triggers an uncallable `r.content()`, masking the real error text (failures are still reported and non-fatal).
  4. `example/example_config.yaml`: stale schema that no longer matches the code (e.g., `router`, `storage_path` sections).
- Baseline specs describe behavior as implemented, including where the current behavior is limited; nothing in them should be read as endorsing the defects above.