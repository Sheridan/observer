# Rule matching

Inputs turn incoming text into events through configured match rules. The
`input.journald` and `input.logfile` inputs both work this way; the
`input.grafana` input is the exception — it derives its rule names from
alert payloads instead (see [input-grafana.md](input-grafana.md)). Rule
keys and defaults are documented in
[configuration.md](configuration.md); this page describes the matching
semantics.

## Rule structure

Each rule defines:

- `name` — a string identifying the rule; templates are selected by it
  (see [templates.md](templates.md)).
- `match.positive` — a required regular expression.
- `match.negative` — an optional regular expression. An empty or missing
  negative pattern is treated as absent: matching then applies the positive
  pattern without any negative filter.

## Match semantics

A text matches a rule when:

- the **positive** pattern matches **at the start** of the text — a match
  that would begin only in the middle of the text does not match;
- the **negative** pattern, when present, does **not match anywhere** in
  the text — a negative match rejects the rule even if the positive pattern
  matches at the start.

## First matching rule wins

When several rules are configured for an input, they are evaluated in
configuration order and only the first rule that matches is used; later
rules are not evaluated for that text. When a first configured rule and a
later rule would both match the same text, the event is produced from the
first configured rule.

The journald input tests every entry against all of its rules in this
order. The logfile input binds each rule to its own `path`, so each file's
lines are matched against their own rule
(see [input-logfile.md](input-logfile.md)).

## Event data from captures

The event data is built from the **named capture groups** of the matching
positive pattern: a group `(?P<user>...)` becomes the event field `user`.
The matched rule's `name` is added to the event data as `rule_name`. A rule
with named groups `user` and `session_id` that matches produces an event
carrying `user`, `session_id`, and `rule_name`.

On top of the captures, every event also carries the producing input's
plugin name, the current time as `timestamp`, and the source `host`; the
inputs add their own fields on top (see the per-input docs).

## No match produces no event

When no configured rule matches a piece of text, no event is emitted and
the input keeps running — unmatched text is simply ignored.
