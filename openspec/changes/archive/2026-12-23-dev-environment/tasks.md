# Tasks

## 1. Dependency metadata

- [x] 1.1 Create `pyproject.toml` as a virtual project (no `[build-system]`):
      `[project]` name/version, `requires-python = ">=3.14"`, runtime
      `dependencies` (Jinja2, bottle, requests, PyYAML), and a
      `[dependency-groups]` `dev` group containing pytest. Verify: the file is
      valid metadata that `uv lock` accepts.
- [x] 1.2 Add `.python-version` pinned to `3.14`. Verify: uv selects the 3.14
      interpreter for the environment (consistent with `requires-python`).
- [x] 1.3 Generate the lockfile with `uv lock`. Verify: `uv.lock` exists, is
      tracked by git, and pins the resolved dependency versions.

## 2. Makefile rewiring

- [x] 2.1 Export `UV_PROJECT_ENVIRONMENT := trash/.venv` in the Makefile so
      every target uses the same environment location. Verify: `make -n test`
      shows the variable and uv targets `trash/.venv`.
- [x] 2.2 Add a `venv` target running `uv sync`. Verify: `make venv` creates
      `trash/.venv` from `pyproject.toml`/`uv.lock`.
- [x] 2.3 Rewire `test` to depend on `venv` and run `uv run pytest tests`.
      Verify: `make test` executes the suite with the interpreter from
      `trash/.venv`.
- [x] 2.4 Rewire `start` to
      `PYTHONPATH=src uv run python -m observer config.yaml`. Verify:
      `make start` launches the observer from `trash/.venv` using the
      existing `PYTHONPATH=src python -m observer` convention.
- [x] 2.5 Add a `clean` target that removes `trash/` and every `__pycache__`
      and `.pytest_cache` directory under the repository. Verify:
      `make clean` deletes `trash/` and all caches while leaving tracked
      source, test, and documentation files intact.

## 3. Git hygiene and legacy removal

- [x] 3.1 Add `trash/` to `.gitignore`. Verify: creating a file inside
      `trash/` leaves `git status` clean (content ignored).
- [x] 3.2 Delete `requirements.txt` and `requirements-dev.txt`. Verify: both
      files are gone and no remaining file references them (grep).

## 4. Documentation

- [x] 4.1 Update the README "Tests" section to describe the uv flow:
      `make test` builds `trash/.venv` from `pyproject.toml`/`uv.lock`, only
      `uv` must be present, and nothing is installed on the host. Verify: the
      commands documented in the README run as written from a clean state.
- [x] 4.2 Record `trash/` in the Project layout section of
      openspec/config.yaml as the location for disposable/scratch files and
      the project environment (gitignored, never tracked). Verify: the layout
      section lists `trash/` and the change still validates.

## 5. Integration verification

- [x] 5.1 From a clean state, run `make clean && make test` and confirm the
      full suite passes with only `uv` on the host and `trash/.venv` rebuilt
      from the lockfile.
- [x] 5.2 Confirm the host stays untouched: the environment build writes only
      to `trash/.venv` and the uv cache, adding no packages to the system
      Python (system interpreter and distro packages unchanged).

## Workflow follow-up

- Archive the change after implementation and the project's review are
  satisfied.