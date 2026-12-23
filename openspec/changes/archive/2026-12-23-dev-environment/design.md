# Design

## Context

See proposal.md — Why. Current state that shapes the approach:

- Tests run against the system-wide pytest; runtime dependencies (Jinja2,
  bottle, requests, PyYAML) are distro packages in
  `/usr/lib/python3.14/site-packages`. The host has no `pip`, so the
  documented `pip install -r requirements-dev.txt` cannot work.
- Host Python: 3.11–3.14 under `/usr/bin`; the suite currently runs on
  3.14.10. `uv` 0.13.x is on PATH; `pyenv` is not installed.
- The Makefile has only `start` and `test`; there is no `clean` target and no
  defined place for caches or scratch files.
- openspec/config.yaml fixes the run convention
  `PYTHONPATH=src python -m observer config.yaml` (wrapped by `make start`)
  and forbids a launcher script at the repository root.

## Goals / Non-Goals

**Goals:**

- One isolated environment, built from committed metadata, that owns every
  package the project needs — host stays untouched.
- `trash/` as the single home for disposable state (environment, temp files,
  temp scripts), removable with one command.
- `make test` and `make start` work from a fresh clone with only `uv` present.

**Non-Goals:**

- Packaging/installing the observer as a distribution (it stays run from
  `src/` via `PYTHONPATH`).
- Managing multiple host Python versions (that is pyenv's job; out of scope).
- Changing any runtime behavior of the observer.

## Decisions

### 1. uv only, no pyenv

uv covers both layers this project needs: selecting the interpreter version
and creating an isolated environment with reproducible installs. pyenv would
add a host installation without benefit here. Verified: uv uses the host
`/usr/bin/python3.x` as the interpreter base and can fall back to a managed
download if that version disappears — no repository change needed.
Alternatives considered: pyenv + venv (extra host tool, no lockfile);
`python -m venv` (no committed resolution).

### 2. Environment lives at `trash/.venv`, selected via `UV_PROJECT_ENVIRONMENT`

`UV_PROJECT_ENVIRONMENT=trash/.venv` makes both `uv sync` and `uv run` create
and use the environment inside `trash/` (verified against uv 0.13.x). This
keeps `trash/` as the one disposable location: `rm -rf trash` removes the
environment and all scratch in a single stroke. The Makefile exports the
variable once so every target agrees on the location; developers only ever
run `make` targets. Alternative considered: default root `.venv` — rejected
because it would sit outside `trash/` and survive `clean`, splitting
disposable state across two places.

### 3. `pyproject.toml` as a virtual project (no `[build-system]`)

`pyproject.toml` declares `[project]` metadata, runtime `dependencies`
(Jinja2, bottle, requests, PyYAML, and systemd-python), and a
`[dependency-groups]` `dev` group holding pytest. With no build-system, uv
syncs dependencies only and never installs the observer package itself, so
the `PYTHONPATH=src python -m observer config.yaml` convention from
openspec/config.yaml is preserved. Alternative considered: a packaged project
with a build backend — rejected, it would require changing the run command
and contradicts the layout rules.

The `systemd` module imported by `src/observer/input/journald.py` was
previously satisfied by the host distro package (`systemd_python-235`)
without ever being declared; in the isolated environment that breaks test
collection. It is declared as the `systemd-python` dependency (upstream
python-systemd, same version 235, same API). The PyPI `systemd` proxy over
cysystemd was rejected: it does not provide `journal.Reader`. `systemd-python`
ships as a source distribution only, so building the environment needs a C
compiler and the libsystemd headers on the host — accepted as the documented
precondition.

### 4. Python version pinned at 3.14

`.python-version` = `3.14`, `requires-python = ">=3.14"`. 3.14 is the only
version the suite has actually run on (3.14.10). uv cross-checks the pin
against `requires-python` and fails fast on mismatch (verified), so the two
must stay consistent. Widening later is a one-line change plus a re-lock.

### 5. Makefile shape

- Export `UV_PROJECT_ENVIRONMENT := trash/.venv` for all targets.
- `venv`: `uv sync` — creates or refreshes the environment from `uv.lock`.
- `test`: depends on `venv`, then `uv run pytest tests` (`uv run` re-syncs if
  metadata changed).
- `start`: `PYTHONPATH=src uv run python -m observer config.yaml`.
- `clean`: `rm -rf trash`, then remove every `__pycache__` and `.pytest_cache`
  directory under the repository (`find . -type d \( -name __pycache__ -o
  -name .pytest_cache \) -prune -exec rm -rf {} +`). Tracked files untouched.

### 6. Remove `requirements.txt` and `requirements-dev.txt`

Fully replaced by `pyproject.toml` + `uv.lock`. Keeping both invites drift;
the README is updated to describe the uv flow instead.

### 7. `.gitignore`

Add `trash/` (whole directory). `uv.lock` and `.python-version` are tracked.
`__pycache__/` is already ignored; `.pytest_cache` self-ignores via the
`.gitignore` pytest writes into it.

### 8. Document `trash/` in the openspec/config.yaml project layout

The `context` block in openspec/config.yaml is injected into every OpenSpec
workflow step, and its "Project layout" section tells future work where each
kind of file belongs. Because this change makes `trash/` the single home for
disposable content, add a one-line entry so the layout stays complete and
scratch files land in `trash/` instead of being scattered at the repository
root or into `src/`. The entry describes `trash/` as disposable and gitignored,
so the layout's placement rule is not read as encouraging intentional project
files there.

## Risks / Trade-offs

- [`make clean` destroys the environment, forcing a rebuild] → By design the
  environment is disposable; rebuild from `uv.lock` takes seconds and needs no
  network beyond the uv cache. Accepted.
- [`uv` must be on PATH] → Documented in README; already installed on the host
  and the expected precondition.
- [Building `systemd-python` needs a C toolchain] → Documented in README; the
  host provides `cc` and the libsystemd headers; the same source built
  cleanly against Python 3.14 during this change.
- [`requires-python >=3.14` is narrow] → Only 3.14 is verified; loosening is a
  trivial follow-up (edit metadata, re-lock, re-run tests).
- [`UV_PROJECT_ENVIRONMENT` is a low-visibility env var] → Centralized in the
  Makefile; the `make` targets are the only supported entry points.
- [Host Python 3.14 could disappear on a distro upgrade] → uv can provision a
  managed interpreter automatically; no repository change required.

## Migration Plan

1. Add `pyproject.toml`, `.python-version`; generate `uv.lock` (`uv lock`).
2. Rewire the Makefile: export `UV_PROJECT_ENVIRONMENT`, add `venv` and
   `clean`, point `test`/`start` at `uv run`.
3. Add `trash/` to `.gitignore`.
4. Delete `requirements.txt` and `requirements-dev.txt`.
5. Update the README "Tests" section for the uv flow.
6. Record `trash/` in the project-layout section of openspec/config.yaml.
7. Verify from scratch: `make clean && make test`, then `make start`.

Rollback: all changes are tracked files; `git revert` restores the previous
state. `trash/` is disposable and needs no rollback.