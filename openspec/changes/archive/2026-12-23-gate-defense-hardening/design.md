# Design

## Context

See proposal.md — Why. The four defects live in independent modules (`observer/input/grafana.py`, `observer/formatter/formatter.py`, `observer/output/telegram.py`, `observer/input/logfile.py`) with no shared state between them; each fix is local. The project has no test framework, so verification is by targeted manual runs. The working tree already carries an unrelated typo fix (`make_rile_name` → `make_rule_name`) in the Grafana code path; it stays.

## Goals / Non-Goals

**Goals:**

- Make each fix minimal and local, preserving the existing code style (explicit `if key not in` defaults, `str.format` logging).
- Keep the observable contracts of untouched paths (single-target delivery, no-eval-matches delivery, proxy behavior) byte-identical.

**Non-Goals:**

- No config schema changes (the example config mismatch is deferred by decision).
- No hardening of latent edge cases listed in the proposal's out-of-scope paragraph, except where the defect itself creates the crash path (Grafana tags, see Decisions).
- No test framework introduction.

## Decisions

1. **Formatter: shallow-copy the event at `format()` entry.** `replace_variables` pops `timestamp` from its argument; copying once at the top of `format()` keeps the mutation local to the rendering call and fixes every multi-delivery path at once. Alternative considered: stop popping and build a timestamp-free dict only for the `{$__all__}` dump — rejected as a larger rewrite of `replace_variables` for the same effect. The router sets `output_plugin_name` on the shared dict before calling `format()`, so the copy still sees it; no caller reads the event after delivery, so nothing depends on the current mutation.

2. **Grafana split: deliver `eval_msg`, iterate tags as pairs.** Replace `send_message_to_router(msg, ...)` with the per-match copy, and `for key, value in eval_match['tags']` with iteration over `.items()`. Read tags via `eval_match.get('tags')` with an empty fallback: a missing `tags` key is the same "dict-shaped/absent tags abort processing" defect, so guarding it is part of this fix, not new scope.

3. **Telegram report: print `r.text`, not `r.content()`.** `.content` is a property (bytes) — calling it was the bug; `.text` additionally decodes the body, which is what a human-readable report needs.

4. **Telegram `ipv4` default: fill it in `check_options`, following the existing plugin pattern.** `InputGrafana` already demonstrates the convention — the plugin's `check_options` fills missing option defaults during `ObserverPlugin.__init__`. `OutputTelegram.check_options` sets `ipv4: false` when absent, keeping the direct `self._options['ipv4']` access style uniform. Alternative considered: `self._options.get('ipv4')` at the use site — rejected as inconsistent with the codebase's own defaults convention.

5. **Logfile error report: add the missing `{1}` placeholder** so the caught `OSError` text is printed; no behavior change beyond the message content.

## Risks / Trade-offs

- [Split messages now carry new fields (`matched_metric`, `matched_value`, `matched_tag_*`)] → Templates that previously rendered without them will now substitute real values; this is the intended fix, and no template could have depended on the broken shape.
- [Formatter copy is shallow] → Nested values remain shared, but nothing in the rendering path mutates nested structures; verified by reading `replace_variables`/`replace_includes`.
- [Startup smoke runs touch the network] → Verification uses a throwaway config with a fake token in the temp folder; Telegram transport errors are already caught and reported non-fatally, so an offline run still exercises the fixed paths. The real root `config.yaml` (gitignored, contains secrets) is never read, copied, or printed.