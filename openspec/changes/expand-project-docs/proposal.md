# Proposal

## Why

The project documentation is too thin: the README only explains how to run
tests, and `doc/` holds a single document about the telegram output. Nothing
explains what observer is, how it works, or — most importantly — how its
configuration file is structured. A newcomer cannot configure the router
without reading the source code, and nothing in the OpenSpec workflow prompts
a check whether documentation must be updated as the project evolves.

## What Changes

- Rewrite `README.md` into a concise entry point: what observer is, the
  pipeline diagram (inputs → routing → formatting → outputs), a quick start,
  and links to `doc/`. The existing Tests section moves to `doc/development.md`.
- Add `doc/index.md` — the table of contents and reading map for the docs.
- Add `doc/configuration.md` — the full configuration reference: every section
  (`debug`, `proxy`, `session_storage`, `formatter`, `output.telegram`,
  `input.grafana`, `input.journald`, `input.logfile`) with its keys, types,
  default values, and semantics (for example, a `proxy` section without an
  `enabled` key counts as enabled); a complete worked example plus per-section
  snippets, cross-linked to `examples/basic/`.
- Add per-feature docs distilled from the existing specs and source:
  `doc/rule-matching.md`, `doc/input-grafana.md`, `doc/input-journald.md`,
  `doc/input-logfile.md`, `doc/templates.md`, `doc/development.md`,
  `doc/packaging.md`.
- Fix a duplicated `{% include "default_header" %}` line in the bundled
  `telegram/new_session.j2` example — found while verifying rendered
  examples against the real formatter — in both `examples/basic/templates/`
  and the packaging copy, so the documented rule-template worked example
  shows the template as it should render.
- Install the README and the `doc/` set as package documentation from the
  live ebuild, alongside the bundled examples, so an installed system
  carries the same documentation as the repository.
- Rename `doc/telegram-output.md` to `doc/output-telegram.md` for consistent
  naming; its content stays as-is apart from link updates.
- Add a "Documentation freshness" rule to `context` in `openspec/config.yaml`:
  when exploring or planning a change, check whether the project documentation
  (README and `doc/`) needs updating — new, removed, or changed configuration
  keys, default values, or behavior — and fold any needed update into the
  change or report it to the user, mirroring the existing "Packaging freshness"
  rule. The rule surfaces in every workflow step, including explore.

All documentation is written in English, per the project language policy. The
root `config.yaml` with real secrets is never quoted; examples use the
placeholder values already present in `examples/basic/`.

## Capabilities

### New Capabilities

None — the edits outside the doc set are the bundled example template fix
and an added documentation install in the ebuild; neither changes
observer's runtime behavior, so the change keeps `skip_specs: true`.

### Modified Capabilities

None.

## Impact

- `README.md`, `doc/`, and the bundled example templates — documentation
  content only; no code behavior change.
- `openspec/config.yaml` — one new block in `context`; no schema, rules, or
  lifecycle changes.
- No source code, test, or dependency changes. Two packaging-tree edits:
  the cosmetic duplicated-line fix in the bundled example template
  (`packaging/gentoo/app-admin/observer/files/templates/telegram/new_session.j2`),
  which the live ebuild installs as-is, and a `dodoc` addition to the live
  ebuild installing the README and the `doc/` set as package documentation
  — more installed files, no dependency, unit, or user change. The Gentoo
  packaging freshness check for this change required no further updates.