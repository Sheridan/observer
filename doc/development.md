# Development

The day-to-day workflow: the project environment, running observer, tests,
and cleanup. Every command below is a Makefile target — see the
[Makefile](../Makefile).

## Host prerequisites

- [uv](https://docs.astral.sh/uv/) on PATH — the only tool that must be
  installed on the host.
- A C compiler and the libsystemd headers — building the `systemd-python`
  dependency compiles against the host's libsystemd.

Nothing else is installed on the host: the environment is built by uv from
the committed `pyproject.toml` and `uv.lock`, and the Python interpreter
version is pinned by `.python-version`.

## Project environment

The environment lives in `trash/.venv` (`UV_PROJECT_ENVIRONMENT` in the
Makefile), inside the gitignored `trash/` directory — the single home for
disposable content. `trash/` is never tracked; a fresh checkout has no
environment and no disposable state.

```bash
make venv    # uv sync — create or update trash/.venv from the lockfile
```

## Running observer

```bash
make start
```

Runs `PYTHONPATH=src uv run python -m observer config.yaml` inside the
project environment: observer starts with the configuration file `config.yaml`
at the repository root. That file holds real credentials and is gitignored —
create your own, starting from
[`examples/basic/example_config.yaml`](../examples/basic/example_config.yaml),
and fill in the bot token and targets.

Copy-paste-ready rule fragments and their paired message templates live in
[`examples/journald-rules/`](../examples/journald-rules/) and
[`examples/logfile-rules/`](../examples/logfile-rules/). Each example
directory is self-contained — its config uses relative `./storage` and
`./templates` paths, so run an example with its own directory as the working
directory.

## Tests

The test suite runs inside the isolated project environment; the first run
creates `trash/.venv` from the lockfile.

```bash
make test
```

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

## Cleanup

```bash
make clean
```

Removes `trash/` — with the environment inside — and every `__pycache__`
and `.pytest_cache` directory in the repository. Tracked source files are
left intact; the next `make test` or `make start` rebuilds the environment.
