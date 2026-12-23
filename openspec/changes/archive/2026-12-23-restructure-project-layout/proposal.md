# Proposal

## Why

The project layout grew ad hoc: the code package sits at the repository root
(`observer/`), examples live in a single `example/` directory, and there are
no conventional places for tests or documentation. Establishing a standard
layout now keeps future work (tests, docs, more examples) from spreading
further and makes every new artifact land in the right place automatically.

## What Changes

- Move the `observer` package from `observer/` to `src/observer/`.
- Move the entry point into the package as `src/observer/__main__.py`; the
  Makefile `start` target becomes `PYTHONPATH=src python -m observer
  config.yaml`. No project code remains at the repository root.
- Create `tests/unit/` for unit tests (empty for now; the directory is the
  rule, tests themselves are out of scope).
- Create `doc/` for project documentation (empty for now; `README.md` stays
  at the repository root by convention).
- Move `example/` to `examples/basic/` — a self-contained example directory
  (config, templates, storage). Establish the convention
  `examples/<example>/` for every future example.
- Record the layout rules as a "Project layout" section in the `context` of
  `openspec/config.yaml` so all future OpenSpec work and code follow them.
- Update `.gitignore` so the example storage ignore pattern matches the new
  location (`examples/*/storage/*`).

No runtime behavior changes: the code contains no hardcoded references to the
old directories, configuration paths are relative to the working directory,
and the specs do not mention directory structure.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This is a pure structural refactor: no spec-level behavior changes, so
the change sets `skip_specs: true`.

## Impact

- Repository layout: `observer/` → `src/observer/`, `example/` →
  `examples/basic/`, new empty `tests/unit/` and `doc/`.
- Root `observer.py` is removed; the Makefile `start` target runs the package
  as a module instead.
- `.gitignore` example-storage pattern updated to the new path.
- `openspec/config.yaml` gains layout rules in `context`.
- Uncommitted local edits to `example/example_config.yaml` move along with
  the directory (tracked file, moved via `git mv`).
- No changes to runtime behavior, dependencies, or public interfaces.