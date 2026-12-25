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

A cookbook of ready-to-paste rules for common journald sources — interface
state, sshd, systemd services, OOM kills, storage errors, logind sessions,
LLM server units, and gateway services (dhcpd, fail2ban, pppd, certbot, a
provider watchdog) — lives in [`examples/journald-rules/`](../examples/journald-rules/),
every rule paired with its message template under `templates/telegram/`.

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
output through the rule's template — `examples/basic/templates/telegram/new_session.j2`,
position 1 of the fallback chain (see [templates.md](templates.md)):

```jinja2
⌨
{% include "default_header" %}
Started session for user {{ user }} on host {{ host }} at {{ timestamp.strftime('%Y.%m.%d %H:%M:%S') }}
{% if session_id is defined %}Session id: {{ session_id }}
{% endif %}{% include "default_footer" %}
```

which renders the delivery message:

```
⌨
🌋<b>2026.12.24 12:34:56</b>🌋
Started session for user alice on host myhost at 2026.12.24 12:34:56
Session id: 42
▶◀
```

An entry that carries no syslog identifier is matched against text
starting with `Unknown: ` — the same rule matches
`Unknown: Started Session 43 of user bob.` the same way, capturing
`session_id` `43` and `user` `bob`.

## Worked example: a fail2ban ban

The same chain built from the [`examples/journald-rules/`](../examples/journald-rules/)
cookbook — rule and template ship together there:

```yaml
input:
  journald:
    rules:
    - name: fail2ban_ban
      match:
        positive: 'fail2ban-server: .*NOTICE\s+\[(?P<jail>[^\]]+)\]\s+(?P<action>Unban|Ban)\s+(?P<ip>\S+)'
      outputs:
      - Observers
```

fail2ban runs with `logtarget = STDOUT`, so its entries arrive under the
identifier `fail2ban-server`; the entry message
`2026-12-24 18:15:30,876 fail2ban.actions [1831]: NOTICE  [sshd] Ban 106.13.177.208`
is matched as `fail2ban-server: ` followed by that message. Anchoring on
`NOTICE` skips the noisy INFO `Found` lines, and `\S+` covers IPv6
addresses. The named captures become the event fields:

```yaml
rule_name: fail2ban_ban
jail: sshd
action: Ban
ip: 106.13.177.208
full_message: 2026-12-24 18:15:30,876 fail2ban.actions [1831]: NOTICE  [sshd] Ban 106.13.177.208
identifier: fail2ban-server
timestamp: 2026-12-24 18:15:30   # the entry's journal timestamp
host: gate
input_plugin_name: journald
```

The paired template `examples/journald-rules/templates/telegram/fail2ban_ban.j2`
picks the Ban/Unban sign from the `action` capture:

```jinja2
{% if action == 'Ban' %}🚫{% else %}🔓{% endif %} fail2ban <b>{{ action }}</b> <code>{{ ip }}</code> <i>(jail {{ jail }})</i>
{% include "default_footer" %}
```

and renders the delivery message:

```
🚫 fail2ban <b>Ban</b> <code>106.13.177.208</code> <i>(jail sshd)</i>
🕰 <b>2026.12.24 18:15:30</b>
💻 <code>gate</code>
```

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
