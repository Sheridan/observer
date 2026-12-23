# Design

## Context

See proposal.md — Why. The behavior to document already exists and is fully
covered by the 13 specs under `openspec/specs/`; the docs are a projection of
those specs plus the source code and `examples/basic/`. The project language
policy requires English prose; the root `config.yaml` holds real secrets and
must never be quoted.

## Goals / Non-Goals

**Goals:**

- One discoverable doc set: README as entry point, `doc/` as the body,
  `doc/index.md` as the map.
- `doc/configuration.md` is the single source of truth for configuration
  keys; feature docs own behavior and link back to it.
- A standing workflow rule that makes doc freshness a checked obligation in
  every OpenSpec step, starting with explore.

**Non-Goals:**

- No restructuring or renaming of specs; docs reference them, never replace
  them.
- No new example configs; `examples/basic/` is reused as the worked example.
- No changes to code, tests, packaging, or the OpenSpec schema.

## Decisions

- **Docs stay in `doc/`, not `docs/`.** The layout in `openspec/config.yaml`
  fixes `doc` as the documentation home; the user confirmed keeping it. The
  rename alternative was rejected to avoid churn in layout rules and history.
- **Consolidated structure (~10 files) instead of one doc per spec.** The
  project is small; per-spec mirroring would fragment related material
  (inputs share rule matching) and duplicate on overlaps. Per-plugin docs are
  kept where a plugin has real substance of its own (telegram already has
  one); thin topics (buffering, routing, proxy, session storage) become
  sections of the owning doc — routing and buffering live in
  `doc/output-telegram.md` (the only buffering output), proxy and session
  storage are configuration-section topics covered by `doc/configuration.md`
  plus short mentions in `doc/development.md` where relevant.
- **`doc/configuration.md` owns every configuration key; behavior docs link
  to it.** Alternative — repeating keys in each feature doc — rejected: two
  sources for one key drift apart. Feature docs explain semantics and cross
  link; the reference doc lists keys, types, defaults, and examples.
- **Rename `doc/telegram-output.md` → `doc/output-telegram.md`.** Matches the
  `output-telegram` spec id and the `<area>-<plugin>` ordering used by the
  rest of the set. Content is preserved; only links are updated.
- **The freshness rule goes in `context`, not in artifact `rules`.** Rules
  keyed by artifact apply only when that artifact is written; `context` is
  delivered to every workflow step, so explore — which writes nothing — still
  sees the rule. The wording mirrors the existing "Packaging freshness"
  block: check on explore/plan, fold the update into the change or report it.
- **Examples in docs use placeholder values from `examples/basic/` only.**
  The root `config.yaml` is never quoted, per the secrets policy.
- **Fix the duplicated header include in the bundled `new_session.j2`
  example (revision, confirmed by the user).** While verifying rendered
  examples against the real formatter, `telegram/new_session.j2` —
  identical in `examples/basic/templates/` and the packaging copy — turned
  out to include `default_header` twice in a row, an apparent leftover of
  the Jinja2 migration (`981e35a`), which duplicates the header line in
  every rendered message. The duplicate line is removed from both copies.
  This refines the original non-goal "no changes to ... packaging": the
  packaging-tree edit is cosmetic template content only — no ebuild,
  dependency, or unit change — and the live ebuild picks the fixed file up
  as-is. The `doc/templates.md` rule-template worked example shows the
  template as fixed.
- **Ship the README and `doc/` set as package documentation (revision,
  requested by the user).** The live ebuild already travels the bundled
  examples as package documentation via `dodoc -r examples`; the doc set
  and README written by this change install the same way (`dodoc
  README.md` plus `dodoc -r doc examples`, landing under
  `/usr/share/doc/${PF}/`). This extends the original "no ebuild changes"
  scope with installed documentation files only — no dependency, unit, or
  user change. The gentoo-packaging spec does not constrain the
  documentation payload, so the change keeps `skip_specs: true`. The
  now-redundant `doc/.gitkeep` goes away with the directory populated, so
  the package ships no placeholder file.

## Risks / Trade-offs

- Docs can drift from behavior between changes → the new "Documentation
  freshness" rule makes the check part of every explore/plan step.
- Consolidated docs may grow large as features multiply → section-level
  splitting is cheap; the structure anticipates it (per-plugin docs already
  exist for telegram).
- Renaming `telegram-output.md` breaks any external link to it → the file is
  recent, unlinked from anywhere in the repo, and the rename is a single git
  rename in this change.