# Design

## Context

See proposal.md — Why. Current layout: the `observer` package and the
`observer.py` entry point sit at the repository root, examples live in
`example/`, and there are no `tests/` or `doc/` directories. The code has no
hardcoded references to these locations: configuration paths (`./templates`,
`./storage`) are resolved relative to the working directory at runtime, and
the specs do not mention directory structure. This is a pure file reorganization
plus a convention recorded for future work.

## Goals / Non-Goals

**Goals:**

- A standard layout (`src/`, `tests/unit/`, `doc/`, `examples/<example>/`)
  in which all project code, including the entry point, lives under `src/`
  and the app stays runnable via `make start`.
- The layout rules recorded where every future OpenSpec workflow step sees
  them.

**Non-Goals:**

- Writing tests or documentation (the directories are the deliverable).
- Packaging or installation (`pyproject.toml`, entry points) — out of scope.
- Any behavior change to the observer runtime.

## Decisions

### Entry point: `src/observer/__main__.py` run as a module

The entry logic moves into the package as `src/observer/__main__.py`, and the
Makefile `start` target runs
`PYTHONPATH=src python -m observer config.yaml`. No project code remains at
the repository root, which keeps the layout rule ("all code lives in
`src/observer`") literally true.

Alternatives considered:

- Thin root launcher (`observer.py` prepending `src/` to `sys.path`): works
  without environment variables for any invocation, but leaves project code
  at the repository root and relies on a `sys.path` hack. Rejected because
  the layout rule should cover the entry point too.
- Full packaging (`pyproject.toml` + editable install): the standard
  long-term solution for `src/` layouts, but adds install steps and tooling
  for a project that currently has no packaging at all. Revisit if the
  project ever needs installation or dependency management.

### Examples: one self-contained directory per example

`examples/<example>/` holds everything an example needs: its config,
templates, and storage. The current `example/` moves to `examples/basic/`.

Alternative considered: a flat rename `example/` → `examples/` with contents
unchanged. Rejected because the rule is `examples/<example>` — each future
example must be independently copyable and runnable, which a flat layout
prevents (shared `templates/` would couple examples together).

### Layout rules live in `openspec/config.yaml` context

The four placement rules are added to the `context` section, not only to
README or `doc/`. Rationale: `context` is injected into every OpenSpec
workflow step (proposal, specs, design, tasks, apply), so future work
complies automatically. README remains the human-facing entry point and can
reference the same layout.

### Empty directories are tracked with `.gitkeep`

`tests/unit/` and `doc/` start empty; git does not track empty directories,
so each gets a `.gitkeep` placeholder.

## Risks / Trade-offs

- Running from source requires `PYTHONPATH=src`; there is no bare
  `python <file>` entry point anymore → Mitigation: the Makefile `start`
  target encapsulates the invocation; adopting packaging later removes the
  need for the environment variable.
- `git mv` of directories containing ignored files (`__pycache__/`) and
  uncommitted edits (`example/example_config.yaml`) can leave strays behind →
  Mitigation: tasks verify with `git status` and remove leftover ignored
  caches explicitly.
- The `.gitignore` pattern `example/storage/*` stops matching after the move,
  which could accidentally expose future example storage files → Mitigation:
  the pattern is updated to `examples/*/storage/*` in the same change and
  verified with `git check-ignore`.
- Rollback: the change is pure file moves; `git revert` of the move commit
  restores the previous layout completely.

## Migration Plan

Single-step reorganization in one commit (moves + launcher + `.gitignore` +
rules). No deployment; the app is run from the repository root as before.
Rollback is `git revert`.