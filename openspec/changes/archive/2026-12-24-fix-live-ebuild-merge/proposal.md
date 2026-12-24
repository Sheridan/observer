# Proposal

## Why

`app-admin/observer-9999` cannot be merged on current Gentoo systems. The
ebuild declares no `src_compile`, so portage falls back to
`default_src_compile`, finds the repository's development `Makefile`, and
runs `emake` — whose default goal is `start`, a developer-run target
(`PYTHONPATH=src uv run python -m observer config.yaml`). Two things then
break: under `FEATURES="network-sandbox"` (default in the 23.0 profile) the
compile phase has no network, so `uv` cannot fetch `requests` from PyPI and
the merge fails with "Network is unreachable" (observed on spc:
`make: *** [Makefile:8: start] Error 2`, compile phase); and even with
network the target would start the observer service in the foreground from
the build directory. The source fetch carries the same class of problem one
phase earlier: portage grants the unpack phase network access only to
ebuilds declaring `PROPERTIES="live"`, and the ebuild does not declare it —
on network-sandboxed systems the git-r3 fetch itself would be blocked. The
downstream babylon_5 import already carries this line; the owner ebuild must
too, or the overlay shipped from `packaging/gentoo/` fails on modern
profiles.

## What Changes

- Add an explicit no-op `src_compile() { :; }` to `observer-9999.ebuild`
  with a comment: observer is pure Python, the repository Makefile is a
  developer convenience, and the merge must not execute it.
- Add `PROPERTIES="live"` to the ebuild metadata block, marking the package
  as a live ebuild so portage grants the unpack phase the network access the
  git-r3 fetch needs under `network-sandbox`.
- No change to the development workflow: the Makefile stays as is — its
  targets serve developers, not the merge.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `gentoo-packaging`: add a requirement that the merge executes no
  development workflow — the compile phase of this pure-Python package is a
  no-op and no Makefile target runs during a merge; modify the "Live package
  fetched from the repository" requirement with a scenario that the source
  fetch succeeds on systems where portage sandboxes network during builds by
  default.

## Impact

- `packaging/gentoo/app-admin/observer/observer-9999.ebuild`: two added
  declarations (`src_compile` no-op, `PROPERTIES="live"`) with comments.
- Downstream: the babylon_5 import picks up the fix; the `app-admin/observer`
  bootstrap on Gentoo hosts (home-it `observer-ebuild-migration`) is
  unblocked. No ebuild behavior change beyond the merge completing.
- `doc/packaging.md`: no change — the document makes no compile-phase claims
  and the development workflow is untouched.
- Unit file, service user/group, dependencies, configuration: untouched.
