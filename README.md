# observer
Message router `many to many` with templates

## Tests

The test suite runs inside an isolated project environment built by
[uv](https://docs.astral.sh/uv/) from the committed `pyproject.toml` and
`uv.lock`. Nothing is installed on the host; the environment lives in the
gitignored `trash/.venv`. `uv` is the only tool that must be on PATH —
building the `systemd-python` dependency additionally needs a C compiler and
the libsystemd headers on the host.

```bash
make test
```

The first run creates `trash/.venv` from the lockfile. `make clean` removes
the environment and all caches; the next `make test` rebuilds it.

The suite has two layers:

- `tests/unit` — isolated logic without network access or subprocesses:
  template rendering, rule matching, configuration defaults, proxy URL
  building, session storage, telegram delivery, and grafana webhook
  derivation.
- `tests/integration` — the observer running as a real subprocess with a
  generated configuration; events are injected through each input (HTTP POST
  to the grafana webhook, appends to a temp logfile, injection into the
  system journal) and deliveries are asserted through a pseudo Telegram Bot
  API server on localhost.

The journald integration test needs a live, readable system journal. On
hosts where the journal is unavailable or not readable for the current user
(for example, the user is not in the `systemd-journal` group), that test is
skipped with a reason instead of failing.