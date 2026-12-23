# Tasks

## 1. Workflow rule

- [x] 1.1 Add a "Documentation freshness" block to `context` in
  `openspec/config.yaml`, mirroring the "Packaging freshness" wording: when
  exploring or planning a change, check whether README and `doc/` need
  updating (new, removed, or changed configuration keys, default values,
  behavior) and fold the update into the change or report it; verify the file
  still parses as YAML and the block appears in the `context` of
  `openspec instructions proposal --change "expand-project-docs" --json`.

## 2. Core docs

- [x] 2.1 Write `doc/configuration.md` as the single source of truth for every
  configuration key: `debug`, `proxy`, `session_storage`, `formatter`,
  `output.telegram`, `input.grafana`, `input.journald`, `input.logfile` — with
  types, default values, and semantics (e.g. a `proxy` section without
  `enabled` counts as enabled); cross-check every key and default against
  `src/observer/configuration/` and the input plugins; include the complete
  worked example (placeholder values only, consistent with
  `examples/basic/example_config.yaml`) plus per-section snippets linking to
  `examples/basic/`.
- [x] 2.2 Write `doc/index.md` as the table of contents and reading map for
  the whole doc set; verify every listed file exists or is created by a later
  task in this change.

## 3. Feature docs

- [x] 3.1 Write `doc/rule-matching.md` from the `rule-matching` spec and its
  source: positive pattern anchored at the start, negative pattern anywhere,
  first-match-wins in configuration order, named capture groups become event
  fields, non-matching text produces no event; verify each requirement of the
  spec has a matching paragraph.
- [x] 3.2 Write `doc/input-grafana.md` from the `input-grafana` spec and
  `src/observer/input/grafana.py`: webhook endpoint, rule-name derivation from
  `labels.alertname`, one event per payload alert entry, rejection with HTTP
  400; verify against the spec requirements.
- [x] 3.3 Write `doc/input-journald.md` from the `input-journald` spec and
  `src/observer/input/journald.py`: background follow of new entries,
  `"<identifier>: <message>"` matching text, event fields, degraded mode when
  systemd bindings are missing; verify against the spec requirements.
- [x] 3.4 Write `doc/input-logfile.md` from the `input-logfile` spec and
  `src/observer/input/logfile.py`: per-rule file watching, read position in
  session storage, resume/truncation behavior, error resilience; verify
  against the spec requirements.
- [x] 3.5 Write `doc/templates.md` from the `message-formatting` spec,
  `src/observer/formatter/`, and `examples/basic/templates/`: the four-step
  fallback chain, Jinja2 rendering with all event fields plus `timestamp` as
  datetime, header/footer templates, no-template behavior; verify against the
  spec requirements.
- [x] 3.6 Rename `doc/telegram-output.md` to `doc/output-telegram.md`
  (`git mv`, content preserved) and extend it with a routing section from the
  `output-routing` spec: named targets addressed by inputs, unknown target
  names silently ignored, startup liveness message to every target; verify the
  rename leaves no broken references (grep the repo for the old name).
- [x] 3.7 Write `doc/development.md` moving the Tests section from README and
  adding the day-to-day workflow: `make start`, `make venv`, `make test`,
  `make clean`, the uv environment in `trash/.venv`, and host prerequisites
  (C compiler, libsystemd headers); verify every command matches the
  Makefile.
- [x] 3.8 Write `doc/packaging.md` from the `gentoo-packaging` spec and
  `packaging/gentoo/`: overlay layout, live ebuild, dependencies, dedicated
  user/group, systemd unit, `/etc/observer/config.yaml` handling on upgrade;
  verify against the spec requirements.

## 4. Entry point

- [x] 4.1 Rewrite `README.md` as a concise entry point: one-paragraph project
  description, ASCII pipeline diagram (inputs → routing → formatting →
  outputs), quick start (point at a config file, `make start`), and a link to
  `doc/index.md`; remove the Tests section now living in `doc/development.md`;
  verify the quick start commands run as written against the Makefile.

## 5. Coherence check

- [x] 5.1 Check the whole set: every internal markdown link resolves to an
  existing file, no reference to `doc/telegram-output.md` remains anywhere in
  the repository, and `openspec validate "expand-project-docs" --strict`
  passes.

## 6. Example enrichment

- [x] 6.1 Add worked examples to `doc/templates.md`: the bundled template
  tree, a concrete fallback-chain resolution, and rendered examples verified
  against the real formatter.
- [x] 6.2 Add worked examples to `doc/input-journald.md`: rule configuration,
  a journal entry matched end-to-end into its event, and the degraded-mode
  report shape.
- [x] 6.3 Add worked examples to `doc/input-logfile.md`: rule configuration,
  a matched line becoming an event, negative-pattern rejection, stored
  positions, and error report shapes.
- [x] 6.4 Fix the duplicated `{% include "default_header" %}` line in
  `telegram/new_session.j2` — both `examples/basic/templates/` and the
  packaging copy under `packaging/gentoo/app-admin/observer/files/templates/`
  — and re-verify the rendered output against the real formatter. Do this
  before completing 6.1's rule-template example.

## 7. Packaging

- [x] 7.1 Install the README and the `doc/` set as package documentation
  from the live ebuild (`dodoc`), drop the now-redundant `doc/.gitkeep`,
  and update `doc/packaging.md`'s installation list accordingly.

## Workflow follow-up

- Archive the change after the docs are reviewed; the lifecycle
  `git-commit-push` action commits and pushes the result automatically.