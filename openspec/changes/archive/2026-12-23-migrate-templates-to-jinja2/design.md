# Design

## Context

See proposal.md — Why. Current state that shapes the approach:

- `Formatter` (`src/observer/formatter/formatter.py`) reads templates from
  `<templates_path>` on every render, resolves the fallback chain, expands
  `{include}` recursively, and substitutes `{$name}` placeholders with plain
  string replacement; a missing template ends the process via `sys.exit()`.
- `OutputRouter.send_message` calls `formatter.format(message)` per
  (output plugin, target) pair with no error handling around it.
- Rendering happens concurrently: logfile and journald inputs run in
  background threads (`ThreadHelper`), the grafana webhook runs in Bottle's
  server threads. Any shared renderer state must be thread-safe.
- Events are heterogeneous: fields depend on the input rule (journald rules
  add `user`/`session_id`, grafana adds `matched_*`), and a `default.j2`
  template can receive any of them.
- Templates embed hand-written Telegram HTML (`<b>`, `<pre>`), so output
  escaping must stay off.
- Runtime imports already exist but are undeclared: `yaml` (PyYAML),
  `bottle`, `requests`. Only `requirements-dev.txt` exists.

## Goals / Non-Goals

**Goals:**

- Jinja2 rendering with the existing fallback-chain and include semantics,
  now over `.j2` files.
- Concurrency-safe rendering from multiple input threads.
- Rendering failures logged and skipped instead of killing the process.

**Non-Goals:**

- Compatibility with the old `{$name}` / `{include}` syntax or `.tpl` files.
- Output escaping or HTML sanitization.
- A logging framework; failure logging keeps the codebase's existing
  print/debugger style.
- Template hot-reloading, caching policy, or packaging (pyproject); only a
  plain runtime requirements file is added.

## Decisions

### 1. Custom Jinja2 loader implements the fallback chain; the output plugin travels in a `ContextVar`

The fallback chain needs the event's `output_plugin_name`, but Jinja2's
loader API (`get_source(environment, name)`) receives no template context.
A `FileSystemLoader` subclass resolves each requested name through the chain
(`<plugin>/<name>.j2` → `<name>.j2` → `<plugin>/default.j2` →
`default.j2`), reading the current plugin from a `ContextVar` that
`Formatter.format()` sets per call. Top-level template selection uses the
same chain function, so `{% include %}` resolution is native and recursion
is handled by Jinja2 itself.

- Alternative considered: expand includes in Python before rendering (as
  today). Rejected — it re-implements directive scanning by regex outside
  Jinja2's grammar and duplicates resolution logic.
- Alternative considered: per-message `Environment` instances carrying the
  plugin. Rejected — heavier than a context variable and recreates compiled
  template caches per message.
- Thread safety: `ContextVar` is per-thread by construction; Bottle and
  `ThreadHelper` threads each set their own value. The `Environment` and
  loader stay immutable shared state, which Jinja2 renders concurrently.
  If rendering ever moves to an executor pool, the value must be set inside
  the worker (noted as a constraint, not handled here).

### 2. Environment: `undefined=StrictUndefined`, autoescape off, source trimmed in the loader

- `StrictUndefined` makes a missing field a rendering error, per the spec
  delta; templates guard optional fields with `{% if field is defined %}`.
- Autoescaping stays off (Jinja2's default for the plain `Environment`) so
  hand-written Telegram HTML and raw field values pass through verbatim.
- The loader's `get_source` strips the template source, preserving the
  existing "template content trimming" requirement (no delta needed).

### 3. Minimal render context: event fields + `timestamp` datetime + `_all_`

`Formatter.format()` renders a copy of the message with:

- all event fields as variables (the existing non-mutation guarantee);
- `timestamp` left as the `datetime` object — templates format it with
  `.strftime(...)`;
- `_all_`: `json.dumps` of all fields except `timestamp`
  (`sort_keys=True, indent=4`), preserving the old `{$__all__}` semantics.
  The name is `_all_` rather than `event` because event fields come from
  named regex groups (`event`, `user`, `session_id`, `matched_*`) or plugin
  markers — a derived variable named `event` would collide with the
  journald rule's `event` field, while `_all_` never does.

No custom filters or globals (user decision: minimal context). Non-string
field values render through Jinja2's normal coercion, fixing the old
`TypeError` on numbers.

### 4. Failures are caught in `OutputRouter.send_message`, which skips the whole message

`send_message` wraps its render+send loop in a try/except: on any rendering
error it logs the failure (rule name, output plugin, event identification)
via the existing print/debugger style and returns without delivering. The
`sys.exit()` on missing templates is removed. Skipping the whole message (not
just one target) matches the chosen spec behavior "the message is not
delivered"; with a single output plugin type in practice the difference is
moot, and the simpler control flow wins.

### 5. Runtime dependencies declared in a new `requirements.txt`

Adds `jinja2` plus the already-imported `bottle`, `requests`, and `PyYAML`.
A plain requirements file matches the repo's existing
`requirements-dev.txt` convention; packaging metadata is a non-goal.
`requirements-dev.txt` stays dev-only.

## Risks / Trade-offs

- [Breaking for deployed templates: old `.tpl` files no longer match, so
  every event falls through the chain] → Missing-template errors are now
  logged with all attempted paths, making the breakage visible immediately;
  examples ship converted `.j2` templates as the migration reference.
- [`{% if field %}` truthiness guards raise under `StrictUndefined`, unlike
  the familiar "silent empty" behavior] → Spec scenarios and examples use
  `{% if field is defined %}`; the error log names the missing field.
- [Loader relies on `ContextVar` being set in the rendering thread; a future
  thread-pool refactor could break include resolution silently] →
  Constraint documented here; top-level selection (the common path) does not
  depend on the context variable being read mid-render.
- [No autoescape means a malicious log line could inject markup into
  Telegram messages] → Accepted, unchanged from today's behavior; escaping
  is explicitly a non-goal.

## Migration Plan

Single deployable change: formatter rewrite, router error handling, example
templates renamed/converted to `.j2`, tests rewritten, `requirements.txt`
added. Rollback is a git revert — templates and code ship together, and no
state or configuration format changes (`formatter.templates_path` keeps its
meaning, only file names inside it change).