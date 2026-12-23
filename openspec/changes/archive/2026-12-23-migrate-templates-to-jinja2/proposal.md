# Proposal

## Why

Message rendering relies on a hand-rolled ~90-line template engine (`src/observer/formatter/formatter.py`) with its own `{$field}` and `{include name}` syntax. It cannot render non-string field values (a referenced integer field raises `TypeError`), it has no notion of conditionals or escaping control, template resolution errors kill the whole process via `sys.exit()` (contradicting the `message-formatting` spec, which only requires that the message is not delivered), and Jinja2 — the standard for this job — would remove the maintenance burden of a bespoke dialect.

## What Changes

- **BREAKING**: Replace the custom template syntax with Jinja2:
  - `{$field}` becomes `{{ field }}`; `{$timestamp}` and the `{$Y}`–`{$S}` component placeholders are gone — templates receive the `timestamp` event field as a `datetime` and format it with `.strftime(...)`;
  - `{$__all__}` becomes `{{ _all_ }}` — a context variable holding the sorted, indented JSON dump of the event's fields without the timestamp;
  - `{include <name>}` becomes the native `{% include "<name>" %}`, still resolved through the template fallback chain.
- **BREAKING**: Template files use the `.j2` extension instead of `.tpl`; every position of the selection chain and every include lookup changes accordingly.
- Missing event fields are now a rendering error instead of a literal placeholder passthrough (`StrictUndefined`); conditional guards in templates are written `{% if field is defined %}`.
- Rendering failures (undefined field, template not found, template syntax error) are logged and the message is skipped; the process keeps running. The `sys.exit()` on missing templates is removed, bringing the code in line with the existing spec.
- Add Jinja2 as a runtime dependency; formalize the already-imported runtime dependencies (bottle, requests, PyYAML) in a declared requirements file.
- Update `examples/basic/templates/` to the new syntax and extension; rewrite formatter unit tests for Jinja2 behavior.
- Autoescaping stays off: templates embed hand-written Telegram HTML.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `message-formatting`: the template language changes from the custom `{$field}`/`{include}` dialect to Jinja2 (variable expressions, `timestamp` as datetime, `_all_`, `{% include %}`); the fallback chain and include resolution keep their semantics but use `.j2` files; missing fields become a rendering error (`StrictUndefined`) instead of literal passthrough; template-not-found and rendering failures become "log and skip delivery" instead of process exit; rendering remains non-mutating.

## Impact

- Code: `src/observer/formatter/formatter.py` (rewritten on Jinja2), `src/observer/outputrouter.py` (per-delivery error handling).
- Tests: `tests/unit/test_formatter.py` rewritten for the new syntax and error behavior; integration tests updated where they assert template files or rendering.
- Examples: `examples/basic/templates/*.tpl` renamed to `.j2` and rewritten.
- Dependencies: new runtime requirements file declaring jinja2 plus the currently undeclared runtime imports (bottle, requests, PyYAML); `requirements-dev.txt` unaffected.
- User-facing break: existing deployments' `.tpl` templates stop working and must be converted to `.j2` Jinja2 syntax.