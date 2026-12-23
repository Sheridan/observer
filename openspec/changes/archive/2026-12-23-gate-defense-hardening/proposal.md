# Proposal

## Why

The baseline specs (change `2026-12-23-add-baseline-specs`) documented four defects that were intentionally left unfixed, and exploration of the working tree surfaced a fifth: the Grafana alert split delivers the wrong message and crashes on dict-shaped tags, formatting mutates the shared event so a second delivery target fails, a Telegram non-200 report masks the real API error, and the Telegram plugin crashes at startup when the optional `ipv4` option is absent. These are observable-behavior bugs in core delivery paths, so they are fixed now against the documented baseline.

## What Changes

- Fix the Grafana eval-matches split: deliver the per-match message (with `matched_metric`, `matched_value`, and tags) instead of the base message, and iterate alert tags as key/value pairs so dict-shaped tags no longer abort processing.
- Fix message formatting to stop mutating the caller's event: each delivery renders from its own copy, so delivering one event to multiple targets no longer fails with a missing `timestamp`.
- Fix the Telegram failure report: a non-200 Bot API response now prints the response body instead of raising an internal "bytes is not callable" error that masks it.
- Make the Telegram `ipv4` option optional: omitting it disables IPv4-only mode instead of raising `KeyError` at startup.
- Fix the logfile read-error report so the underlying OS error text is actually printed (the placeholder was missing).
- Update the affected specs: specify the eval-matches split behavior (previously marked defective and unspecified), clarify the Telegram failure report and the `ipv4`-absent default, and specify that one event delivered to several targets renders correctly each time.

Out of scope (explicitly deferred): the example config schema mismatch (working tree carries an abandoned 2022 redesign; keeping it as-is for now), latent edge cases in variable substitution for non-string values, `prepare_rules` returning `None` when no rules are configured, and friendly validation for missing top-level config sections.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `input-grafana`: the eval-matches split becomes specified behavior — one message per eval match carrying that match's metric, value, and tags, delivered to the input's configured outputs; the "currently defective, intentionally unspecified" note is removed.
- `output-telegram`: the failure report for non-200 responses must include the response details (no internal error masking); a missing `ipv4` option means IPv4-only mode is disabled rather than a startup failure.
- `message-formatting`: rendering an event SHALL NOT mutate the event, so delivering the same event to multiple targets renders each delivery correctly.

## Impact

- Code: `observer/input/grafana.py`, `observer/formatter/formatter.py`, `observer/output/telegram.py`, `observer/input/logfile.py`.
- Specs: delta files for `input-grafana`, `output-telegram`, `message-formatting`.
- No configuration schema changes, no new dependencies, no API changes; the working tree's existing typo fix (`make_rile_name` → `make_rule_name`) is preserved as part of the touched Grafana code.
- The example config remains in its current (mismatched) state by decision; aligning it is deferred to a separate change.