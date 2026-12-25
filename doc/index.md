# Documentation index

Observer is a template-driven many-to-many message router: it watches the
system journal, logfiles, and a Grafana webhook, matches events against
configured rules, and delivers the matches to Telegram chat rooms through
Jinja2 templates. The [README](../README.md) is the entry point; this page
maps the whole doc set.

## Reading map

New to the project? Read in this order:

1. [README](../README.md) — what observer is and the pipeline diagram.
2. [configuration.md](configuration.md) — the configuration reference.
3. [rule-matching.md](rule-matching.md) — how rules turn input into events.
4. The input docs below — where events come from.
5. [templates.md](templates.md) — how events become messages.
6. [output-telegram.md](output-telegram.md) — how messages are delivered.

## Configuration

- [configuration.md](configuration.md) — every configuration key: types,
  default values, and semantics; the complete worked example.

## Event matching

- [rule-matching.md](rule-matching.md) — positive and negative patterns,
  first-match-wins, named capture groups as event fields.

## Inputs

- [input-grafana.md](input-grafana.md) — Grafana alert webhook: endpoint,
  event derivation from alert payloads, rejection rules.
- [input-journald.md](input-journald.md) — systemd journal tailing: match
  text, event fields, degraded mode.
- [input-logfile.md](input-logfile.md) — logfile watching: read positions,
  resume and truncation behavior.

## Formatting and delivery

- [templates.md](templates.md) — the template fallback chain, Jinja2
  rendering, header/footer composition, failure behavior.
- [output-telegram.md](output-telegram.md) — routing to named targets,
  Telegram delivery semantics, buffering and retry.

## Operations

- [development.md](development.md) — the day-to-day workflow: environment,
  running, tests, cleanup.
- [packaging.md](packaging.md) — the Gentoo portage overlay: ebuild,
  service user, systemd unit, system configuration.

## Normative sources

The docs distill behavior; the normative statements live in the OpenSpec
specs under [`openspec/specs/`](../openspec/specs/), one capability per
folder (`configuration`, `rule-matching`, `input-grafana`,
`input-journald`, `input-logfile`, `message-formatting`, `output-routing`,
`output-telegram`, `output-buffering`, `network-proxy`, `session-storage`,
`gentoo-packaging`, `dev-environment`).

Runnable worked examples — config, templates, and storage — live in
[`examples/basic/`](../examples/basic/); the rule cookbooks
[`examples/journald-rules/`](../examples/journald-rules/) and
[`examples/logfile-rules/`](../examples/logfile-rules/) extend them with
42 copy-paste-ready rules, every rule paired with its message template.
