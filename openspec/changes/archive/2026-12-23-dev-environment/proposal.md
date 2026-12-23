# Proposal

## Why

The repository currently depends on whatever Python packages happen to be
installed on the host: tests run against the system-wide pytest, runtime
dependencies are distro packages, and the host has no `pip` at all — so the
documented setup (`pip install -r requirements-dev.txt`) does not even work.
There is also no defined place for scratch files and caches, and no cleanup
target. The project should be self-contained: one isolated environment built
from committed metadata, and one gitignored directory for everything
disposable.

## What Changes

- Introduce `trash/` as the single gitignored directory for disposable
  content: temporary files, temporary scripts, and the project environment.
- Manage dependencies with `pyproject.toml` + `uv.lock` instead of
  `requirements.txt` / `requirements-dev.txt` (both removed). The runtime
  dependencies are Jinja2, bottle, requests, PyYAML, and systemd-python —
  the journal input's `systemd` module was previously supplied silently by
  the host distro package and is now declared explicitly.
- Build the environment with uv inside `trash/.venv` (via
  `UV_PROJECT_ENVIRONMENT`); no packages are installed on the host. The
  Python version is pinned with a `.python-version` file; pyenv is not used.
- Add a `clean` Makefile target that removes `trash/` and every
  `__pycache__` / `.pytest_cache` directory in the repository.
- Run `make test` and `make start` inside the project environment (`uv run`),
  keeping the existing `PYTHONPATH=src python -m observer config.yaml`
  convention for `start`.
- Update the README "Tests" section to describe the uv-based flow.

## Capabilities

### New Capabilities

- `dev-environment`: how the repository declares its dependencies, builds and
  locates the project environment (uv, `trash/.venv`, `.python-version`),
  provides the `trash/` scratch directory, and cleans disposable state
  (`clean` target); covers how the `test` and `start` Makefile targets run
  inside that environment.

### Modified Capabilities

None — all existing capabilities describe the observer's runtime behavior
(message routing, inputs, outputs, formatting, configuration), which this
change does not touch.

## Impact

- Files: `Makefile`, `.gitignore`, `README.md` modified; `pyproject.toml`,
  `uv.lock`, `.python-version` added; `requirements.txt`,
  `requirements-dev.txt` removed; `trash/` created and gitignored.
- Tooling: developers need `uv` on PATH (already present), plus a C compiler
  and the libsystemd headers to build the `systemd-python` source
  distribution; nothing else is installed on the host. The system Python
  versions under `/usr/bin` may be used as the interpreter base.
- No changes to `src/observer` code or to any runtime behavior; the observer
  itself runs the same way, only from the project environment.