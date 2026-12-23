# Tasks

## 1. Move source code to src/

- [x] 1.1 Create `src/` and move the package: `mkdir src && git mv observer src/observer`; remove leftover ignored `__pycache__` directories from the old location. Verify: `src/observer/__init__.py` exists, no top-level `observer/` directory remains, and `git status --short` shows only renames (no deletions of tracked files).

## 2. Move examples

- [x] 2.1 Move the example directory: `mkdir examples && git mv example examples/basic`. Verify: `examples/basic/example_config.yaml`, `examples/basic/templates/`, and `examples/basic/storage/input_logfile.yaml` exist at the new paths, no `example/` directory remains at the root, and uncommitted edits to `example_config.yaml` are preserved (compare `git diff` before and after the move).
- [x] 2.2 Update `.gitignore`: replace `example/storage/*` with `examples/*/storage/*` (the `/config.yaml` root rule stays unchanged). Verify: `git check-ignore -v examples/basic/storage/probe.yaml` reports the new pattern, and `git status --short` shows no unexpected untracked files under `examples/`.

## 3. Create placeholder directories for future work

- [x] 3.1 Create `tests/unit/.gitkeep` and `doc/.gitkeep` so the future test and documentation locations exist and are trackable by git. Verify: `ls tests/unit/.gitkeep doc/.gitkeep` succeeds and `git status --short` lists both files as new.

## 4. Record the layout rules for future work

- [x] 4.1 Add a "Project layout" section to the `context` of `openspec/config.yaml` stating the four placement rules: project code in `src/observer`, unit tests in `tests/unit`, documentation in `doc`, and each configuration example as a self-contained `examples/<example>/` directory (config, templates, storage). English prose, consistent with the existing context style. Verify: the workflow context delivered via `openspec instructions` includes the "Project layout" section.

## 5. Move the entry point into the package

- [x] 5.1 Create `src/observer/__main__.py` with the entry logic (import `Observer` from the package and run `threaded()`), remove the root `observer.py`, and update the Makefile `start` target to `PYTHONPATH=src python -m observer config.yaml`. Verify: `PYTHONPATH=src python -m observer` without a config argument fails at the config-argument stage (`IndexError`) rather than with `ModuleNotFoundError`/`ImportError`; the root `observer.py` is gone; `make -n start` prints the new command.
- [x] 5.2 Update the "Project layout" section in `openspec/config.yaml`: the entry point is `src/observer/__main__.py`, run with `PYTHONPATH=src python -m observer`; there is no root launcher. Verify: the workflow context delivered via `openspec instructions` shows the updated wording and no longer mentions a root `observer.py` entry point.
- [x] 5.3 Re-run the full integration check for the final state: `openspec validate restructure-project-layout` passes; the repository root contains only `Makefile`, `README.md`, `config.yaml`, and the directories `src/`, `tests/`, `doc/`, `examples/`, `openspec/` (plus dotfiles) — no `observer.py`, `observer/`, or `example/`; `git status --short` shows only the intended moves, edits, and new files; the 5.1 smoke test still passes.

## Workflow follow-up

- Commit the reorganization as a single commit with an English message (e.g. "Restructure project layout: src/, tests/unit/, doc/, examples/").
- Archive the change after the result is reviewed.