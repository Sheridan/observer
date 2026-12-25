# Message templates

Events are rendered into delivery text through Jinja2 templates kept under
the `formatter.templates_path` configured in
[configuration.md](configuration.md). Rendering happens per delivery, so
the same event delivered to several targets renders correctly for every
delivery. Runnable template examples live in
[`examples/basic/templates/`](../examples/basic/templates/).

## Template selection: the fallback chain

For an event with rule name `<rule>` delivered to the output plugin
`<plugin>`, the formatter tries these template file positions in order and
uses the first one that exists:

1. `<templates_path>/<plugin>/<rule>.j2` — rule-specific, per output
   plugin;
2. `<templates_path>/<rule>.j2` — rule-specific, shared;
3. `<templates_path>/<plugin>/default.j2` — the plugin's default;
4. `<templates_path>/default.j2` — the global default.

The bundled example's templates illustrate the chain:

```
examples/basic/templates/
├── default.j2              # the global default — every event's last resort
├── default_header.j2       # shared header, included by rule templates
├── default_footer.j2       # shared footer, included by rule templates
└── telegram/
    └── new_session.j2      # rule-specific template for the telegram output
```

For an event with rule name `new_session` delivered to the `telegram`
output, position 1 (`telegram/new_session.j2`) exists and is used;
positions 2–4 are never tried. An event whose rule has no template of its
own — the logfile `test` rule of [input-logfile.md](input-logfile.md), for
instance — falls through to position 4, the global default.

The rule cookbooks extend position 1 to full paired sets:
[`examples/journald-rules/templates/telegram/`](../examples/journald-rules/templates/telegram/)
holds one template per each of the 33 journald rules, and
[`examples/logfile-rules/templates/telegram/`](../examples/logfile-rules/templates/telegram/)
one per each of the 9 logfile rules — the template file stem is always the
rule name.

## Worked example: the global default

`default.j2` renders the timestamp and a JSON dump of every field:

```jinja2
🐧🐧🐧🐧
<b>{{ timestamp.strftime('%Y.%m.%d %H:%M:%S') }}</b>
<pre>{{ _all_ }}</pre>
```

The logfile event of [input-logfile.md](input-logfile.md)'s worked example
renders through it:

```
🐧🐧🐧🐧
<b>2026.12.24 12:00:00</b>
<pre>{
    "full_message": "Dec 24 12:00:00 myhost test hello world test done",
    "host": "myhost",
    "identifier": "sometest",
    "input_plugin_name": "logfile",
    "one": "hello",
    "output_plugin_name": "telegram",
    "rule_name": "test",
    "two": "world"
}</pre>
```

The `<pre>` block is `_all_` — every field except `timestamp`, sorted and
indented: the raw event behind the message. The timestamp is formatted by
the template itself; the renderer hands it over as a `datetime`.

## Worked example: a rule template

The bundled `telegram/new_session.j2` — position 1 of the chain for a
`new_session` event delivered to telegram — composes the shared header and
footer, formats the timestamp, and guards an optional capture:

```jinja2
⌨
{% include "default_header" %}
Started session for user {{ user }} on host {{ host }} at {{ timestamp.strftime('%Y.%m.%d %H:%M:%S') }}
{% if session_id is defined %}Session id: {{ session_id }}
{% endif %}{% include "default_footer" %}
```

The journald event of [input-journald.md](input-journald.md)'s worked
example renders through it:

```
⌨
🌋<b>2026.12.24 12:34:56</b>🌋
Started session for user alice on host myhost at 2026.12.24 12:34:56
Session id: 42
▶◀
```

`{% if session_id is defined %}` keeps the line out of the message when
the event has no `session_id` capture — without the guard, a missing field
would fail rendering (see below). `{% include %}` pulls in the shared
header and footer through the same fallback chain, by their names as rule
names.

## Header and footer composition

Templates compose each other with Jinja2 `{% include "<name>" %}`: the
referenced template is resolved through the same fallback chain — by its
name as a rule name, with the `.j2` extension — and its content is
substituted in place, recursively, during rendering. The basic example
uses this for shared header and footer files:
`default_header.j2` and `default_footer.j2` are included by
`telegram/new_session.j2`.

Loaded template content is trimmed: leading and trailing whitespace never
reaches the rendered message.

## Rendering context

Templates are rendered as Jinja2 with:

- **every event field as a variable** — `{{ user }}` renders the event's
  `user` field in text form; field values of any type (string, number,
  boolean, nested structure) render without error;
- **`timestamp` as a `datetime`** — not pre-formatted, so the template
  formats it itself, for example
  `{{ timestamp.strftime('%Y.%m.%d %H:%M:%S') }}`;
- **`_all_`** — a sorted, indented JSON dump of the event's fields
  excluding `timestamp`;
- the event's `output_plugin_name`, which the fallback chain uses to
  prefer the delivering plugin's templates.

Field values are inserted **without HTML escaping**, so templates can
embed hand-written markup such as Telegram HTML tags; a field value
containing `<` or `&` reaches the rendered message verbatim.

## Missing fields are rendering errors

The renderer runs with strict undefined handling: a template that
references an event field the event does not contain **fails rendering** —
missing fields never render as empty text or as literal placeholders. To
render a field conditionally, test its presence with the `is defined`
test, as `examples/basic/templates/telegram/new_session.j2` does for
`session_id`.

## Failure behavior

When rendering fails for any reason — a missing field, a template syntax
error, or no template found in any fallback position — the system logs the
failure together with the template and the event it relates to (for a
missing template, the paths it tried), does **not** deliver the message,
and keeps the observer running so subsequent events are still processed.
