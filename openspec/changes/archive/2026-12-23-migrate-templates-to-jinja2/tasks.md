# Tasks

## 1. Dependencies

- [x] 1.1 Create `requirements.txt` declaring the runtime dependencies (jinja2, bottle, requests, PyYAML) and verify with `pip install -r requirements.txt` into a clean virtualenv followed by `python -c "import jinja2, bottle, requests, yaml"`

## 2. Formatter on Jinja2

- [x] 2.1 Implement the Jinja2 `FileSystemLoader` subclass resolving names through the `.j2` fallback chain (`<plugin>/<name>.j2` → `<name>.j2` → `<plugin>/default.j2` → `default.j2`) with the current output plugin from a `ContextVar`, trimming template sources; add unit tests calling the loader directly for chain precedence, include-name resolution, and trimming; verify `pytest tests/unit` passes
- [x] 2.2 Rewrite `Formatter.format` to render through a shared Jinja2 `Environment` (`StrictUndefined`, autoescape off) with the event fields, `timestamp` as datetime, and precomputed `_all_` (sorted, indent=4, without timestamp), keeping the non-mutation guarantee; rewrite `tests/unit/test_formatter.py` selection tests to `.j2` names and add tests for `{{ field }}` substitution, timestamp `.strftime` formatting, `_all_` content, non-string field values, missing-field render failure, and non-mutation; verify `pytest tests/unit` passes
- [x] 2.3 Cover native `{% include "<name>" %}` resolution through the chain, including recursive includes, with unit tests; verify `pytest tests/unit` passes

## 3. Delivery error handling

- [x] 3.1 Wrap the render+send flow in `OutputRouter.send_message` so any rendering error (missing field, template syntax error, missing template) is logged with rule name, output plugin, and event identification, and the message is skipped; remove the `sys.exit()` on missing templates; add a unit test proving a failing render skips delivery without raising and the router keeps working for subsequent messages; verify `pytest tests/unit` passes

## 4. Examples and docs

- [x] 4.1 Convert `examples/basic/templates/` from `.tpl` to `.j2` with Jinja2 syntax (`default.j2`, `default_header.j2`, `default_footer.j2`, `telegram/new_session.j2`), using `{% if field is defined %}` guards where fields may be absent; verify each example template renders under the new formatter via the integration suite or a direct render check
- [x] 4.2 Update README and `doc/` wherever templates are described (search for `.tpl`, `{$`, `{include`); verify no stale template syntax or extension references remain in docs and examples

## 5. Integration verification

- [x] 5.1 Run the full suite with `make test` and add or adjust an integration test asserting the observer keeps running and skips delivery when rendering fails (missing template or missing field); verify all unit and integration tests pass

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
- Verify the archived result (specs updated, no stale `.tpl` references).