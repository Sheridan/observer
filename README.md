# observer
Message router `many to many` with templates

## Tests

Install the development requirements and run the suite:

```bash
pip install -r requirements-dev.txt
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