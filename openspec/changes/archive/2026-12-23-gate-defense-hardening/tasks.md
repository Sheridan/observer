# Tasks

## 1. Formatter: non-mutating rendering

- [x] 1.1 Copy the event at `Formatter.format()` entry so the `timestamp` pop inside `replace_variables` stays local to the rendering call (design decision 1). Verify with a throwaway snippet: a temporary templates folder with a `default.tpl` containing `{$timestamp}`, format the same event dict twice via two simulated deliveries — both renders succeed and the original dict still contains `timestamp` afterwards.

## 2. Grafana: eval-matches split

- [x] 2.1 In `split_msg_and_send_parts`, deliver the per-match copy (`eval_msg`) instead of the base message, iterate tags with `.items()`, and read tags via `eval_match.get('tags')` with an empty fallback (design decision 2). Verify with a throwaway snippet: a stubbed router captures one message per eval match from a two-match payload where the first match has dict-shaped tags and the second has no `tags` key — captured messages are distinct and carry `matched_metric`, `matched_value`, and `matched_tag_*` fields; no exception is raised.

## 3. Telegram: failure report and ipv4 default

- [x] 3.1 Print `r.text` instead of calling `r.content()` in the non-200 branch of `_query` (design decision 3). Verify with a throwaway snippet: `requests.post` stubbed to return a fake 400 response with a body — the report prints the status and the body text, and no `TypeError` is raised or swallowed.
- [x] 3.2 Add a `check_options` override to `OutputTelegram` that defaults `ipv4` to false when absent, following the `InputGrafana` pattern (design decision 4). Verify with a throwaway snippet: options injected into `st.ST` without an `ipv4` key — `OutputTelegram()` initializes without `KeyError`, and with `ipv4: true` the IPv4 forcing is still applied.

## 4. Logfile: error report

- [x] 4.1 Add the missing `{1}` placeholder to the read-error print in `check_log_streams` (design decision 5). Verify with a throwaway snippet: calling `check_log_streams` with a nonexistent path prints both the path and the `OSError` text, and polling continues.

## 5. Integration check

- [x] 5.1 Byte-compile all changed modules (`python3 -m py_compile`) and run the app end-to-end with a throwaway config in the temp folder (fake token, logfile input with a temp log path, telegram output without `ipv4`): the system starts without `KeyError`, reports the liveness send attempt (transport failure is acceptable offline and non-fatal), and keeps running. Never read, copy, or print the real root `config.yaml`.

## Workflow follow-up

- Commit the code fixes together with the existing working-tree typo fix (`make_rile_name` → `make_rule_name`); commit messages in English per the project language policy.
- Archive the change once implementation and verification are accepted.
- After archiving, check `openspec/specs/input-grafana/spec.md` and `openspec/specs/output-telegram/spec.md`: remove the stale "currently defective / masks response details" notes if the archive merge leaves them behind, since the behavior is now specified by this change.