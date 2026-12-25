# observer

Observer is a template-driven many-to-many message router: it watches the
system journal, plain logfiles, and a Grafana alert webhook, matches
incoming events against configured rules, renders the matches through
Jinja2 templates, and delivers them to Telegram chat rooms — any input can
feed any output target, each with its own template.

```
┌───────────────┐   ┌───────────────┐   ┌───────────────┐   ┌───────────────┐
│    inputs     │   │    routing    │   │  formatting   │   │    outputs    │
│               │   │               │   │               │   │               │
│ • grafana     │──▶│ named targets │──▶│ Jinja2        │──▶│ • telegram    │
│ • journald    │   │ per input     │   │ templates     │   │   chat rooms  │
│ • logfile     │   │               │   │               │   │               │
└───────────────┘   └───────────────┘   └───────────────┘   └───────────────┘
```

## Quick start

Prerequisites: [uv](https://docs.astral.sh/uv/) on PATH (plus a C compiler
and libsystemd headers for the journal input's dependency).

1. Create the configuration file `config.yaml` at the repository root,
   starting from the worked example
   [`examples/basic/example_config.yaml`](examples/basic/example_config.yaml)
   and filling in your bot token and targets. The full configuration
   reference is in [doc/configuration.md](doc/configuration.md).
2. Build the environment and run:

   ```bash
   make venv
   make start
   ```

`make start` runs observer with `config.yaml` inside the isolated project
environment; on startup every configured target receives a liveness
message.

Copy-paste-ready rule fragments — every rule paired with its message
template — live in [`examples/journald-rules/`](examples/journald-rules/)
(33 journald rules: interface state, sshd, systemd services, OOM kills,
storage errors, sessions, dhcpd, fail2ban, pppd, certbot, provider
watchdog) and [`examples/logfile-rules/`](examples/logfile-rules/) (9
logfile rules: Gentoo emerge logs and model-server liveness markers).

## Documentation

The whole doc set — configuration reference, rule matching, each input,
templates, telegram delivery, development workflow, and Gentoo packaging —
is mapped in [doc/index.md](doc/index.md).
