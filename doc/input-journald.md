# Journald input

The journald input ingests system events from the systemd journal: it
continuously tails new entries, matches them against configured rules, and
delivers the matches to the outputs configured on the matched rule. Rule
keys and defaults are documented in
[configuration.md](configuration.md); matching semantics in
[rule-matching.md](rule-matching.md).

## Continuous journal tailing

The input runs in a background thread that continuously follows new journal
entries, starting from the end of the journal: entries appended while the
system runs are processed without restarting it. Each entry's message is
tested as soon as it is appended.

## Match text

Each journal entry is matched against the rules as the text
`"<identifier>: <message>"`, where the identifier is the entry's syslog
identifier and defaults to `"Unknown"` when the entry carries none: an
entry with syslog identifier "sudo" is matched as "sudo: <message>", and
an entry without an identifier is matched against text starting with
"Unknown: ".

Rules are evaluated in configuration order; the first matching rule wins
(see [rule-matching.md](rule-matching.md)).

## Event content

When a rule matches a journal entry, the emitted event carries:

- the entry's full message (`full_message`);
- the syslog identifier (`identifier`);
- the journal timestamp (`timestamp`);
- the source host (`host`);
- the named capture groups of the matching rule, plus the rule's `name`
  as `rule_name` (see [rule-matching.md](rule-matching.md)).

The event is routed to the outputs configured on the matched rule — for
example, a "Started Session ... of user ..." entry matching a configured
rule is delivered to that rule's targets.

## Worked example: a session start

With the `new_session` rule from [configuration.md](configuration.md):

```yaml
input:
  journald:
    rules:
    - name: new_session
      match:
        positive: '^.*Started Session (?P<session_id>.+?) of user (?P<user>.+?)\.$'
        negative: ''
      outputs:
      - Observers
```

a journal entry with syslog identifier `sudo` and message
`Started Session 42 of user alice.` is matched as the text
`sudo: Started Session 42 of user alice.` — the positive pattern's leading
`^.*` absorbs the `sudo: ` prefix, capturing `session_id` `42` and `user`
`alice`; the negative pattern is absent, so the rule matches. The emitted
event carries:

```yaml
rule_name: new_session
session_id: '42'
user: alice
full_message: Started Session 42 of user alice.
identifier: sudo
timestamp: 2026-12-24 12:34:56   # the entry's journal timestamp
host: myhost
input_plugin_name: journald
```

The event is routed to the `Observers` target and rendered by the telegram
output through the rule's template (see [templates.md](templates.md)).

An entry that carries no syslog identifier is matched against text
starting with `Unknown: ` — the same rule matches
`Unknown: Started Session 43 of user bob.` the same way, capturing
`session_id` `43` and `user` `bob`.

## Degraded mode: journal unavailable

When the journald input is configured but cannot operate — because the
systemd Python bindings are missing or the system journal cannot be
opened or read — the system still starts: observer keeps the other
configured inputs running and reports that the journald input is
unavailable, with a suggestion to disable the input by removing the
`journald` section from the configuration. The report names the cause and
the remedy, for example:

```
Journald input unavailable: the system journal cannot be opened (Permission denied). disable the journald input by removing the 'journald' section from the input configuration.
```

The cause is one of: the bindings are missing, the journal cannot be
opened, or the journal cannot be read. The input gives up quietly in this
mode; it never takes the process down.
