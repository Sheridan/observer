# dev-environment Specification

## Purpose

Defines how the repository declares its dependencies, builds and locates its
Python environment, keeps disposable state out of version control, and runs
development tasks inside that environment without touching the host.

## Requirements

### Requirement: Dependencies are declared in pyproject.toml
The project SHALL declare runtime and development dependencies in
`pyproject.toml`, with a committed `uv.lock` recording the resolved versions.
The legacy `requirements.txt` and `requirements-dev.txt` SHALL NOT remain as
dependency sources.

#### Scenario: Dependency declaration is present
- **WHEN** a developer inspects the dependency declaration
- **THEN** `pyproject.toml` lists the runtime dependencies and a development
  group containing the test runner

#### Scenario: Resolved versions are committed
- **WHEN** the repository is checked out
- **THEN** `uv.lock` is present and tracked by git, pinning the exact resolved
  dependency versions

### Requirement: Environment is isolated from the host
The project environment SHALL be created by uv inside `trash/.venv`. Building
or using the environment SHALL NOT install any package into the host system
Python or the host package manager.

#### Scenario: Building the environment leaves the host unchanged
- **WHEN** the environment is built on a host where the project packages are
  not installed
- **THEN** the environment at `trash/.venv` is created or updated and the
  system Python and system packages are left untouched

#### Scenario: Environment is recreated after removal
- **WHEN** the environment has been removed and a development task runs again
- **THEN** the environment is rebuilt from `pyproject.toml` and `uv.lock`
  without installing anything on the host

### Requirement: Python version is pinned
The project SHALL pin the Python interpreter version through a
`.python-version` file so the environment is always built with a consistent
version.

#### Scenario: Environment uses the pinned interpreter
- **WHEN** uv builds the environment
- **THEN** it selects the interpreter version named in `.python-version`

### Requirement: trash/ holds disposable content and is gitignored
The repository SHALL provide a `trash/` directory as the single location for
disposable content: temporary files, temporary scripts, and the project
environment. Its contents SHALL be ignored by git.

#### Scenario: Contents are not tracked
- **WHEN** a file or directory is created inside `trash/`
- **THEN** `git status` does not list it as untracked or changed

#### Scenario: Fresh checkout has no disposable content
- **WHEN** the repository is cloned fresh
- **THEN** no `trash/` content is present, because only tracked files exist

### Requirement: clean target removes disposable state
The Makefile SHALL provide a `clean` target that removes the `trash/`
directory and every `__pycache__` and `.pytest_cache` directory anywhere in
the repository, without touching tracked source files.

#### Scenario: clean removes trash and caches
- **WHEN** `make clean` runs
- **THEN** `trash/` no longer exists and no `__pycache__` or `.pytest_cache`
  directory remains under the repository

#### Scenario: clean preserves tracked sources
- **WHEN** `make clean` runs
- **THEN** all tracked source, test, and documentation files are left intact

### Requirement: test and start run inside the project environment
The `test` and `start` Makefile targets SHALL execute within the project
environment (`trash/.venv`) rather than the host system Python.

#### Scenario: Tests run with the project environment
- **WHEN** `make test` runs
- **THEN** the test suite executes with the interpreter and packages from
  `trash/.venv`

#### Scenario: Observer starts with the project environment
- **WHEN** `make start` runs
- **THEN** the observer runs with the interpreter and packages from
  `trash/.venv`, keeping the `PYTHONPATH=src python -m observer config.yaml`
  invocation convention