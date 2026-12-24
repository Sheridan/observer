# Design

## Context

The ebuild declares `src_test` and `src_install` but no `src_compile`.
Portage's `default_src_compile` runs `emake` whenever a `Makefile` exists in
the source tree; the repository Makefile's first (default) target is `start`
— `PYTHONPATH=src uv run python -m observer config.yaml`, the developer run
target. Observed failure on spc (home-it `observer-ebuild-migration`
bootstrap): the compile phase died with `Failed to download requests …
Network is unreachable (os error 101)` — `network-sandbox` (default in the
23.0 profile) denies the compile phase network, and `uv` needs PyPI to build
its environment. The same class of restriction gates the unpack phase:
portage's `_doebuild_spawn` marks a spawn networked for unpack only when
`PROPERTIES` contains `live` — the ebuild lacks the declaration (the
babylon_5 import added it downstream; without it the git-r3 fetch itself
would be sandboxed on such systems).

## Decisions

### D1. No-op `src_compile` rather than Makefile changes

The Makefile is a developer convenience (start/venv/test/clean, all phony)
and stays untouched: changing its default goal would alter the developer
workflow to paper over an ebuild gap. `src_compile() { :; }` is the standard
declaration for pure-Python packages and removes the emake invocation at its
source. `default_src_configure` is already a no-op here (no configure
script) and `src_prepare` has no patches to apply — the compile phase was
the only phase the development Makefile could leak into.

### D2. `PROPERTIES="live"` in the owner ebuild

The line already exists in the downstream babylon_5 import; the owner ebuild
must carry it too, or the overlay shipped from `packaging/gentoo/` (a
supported usage per doc/packaging.md) fails its fetch on network-sandboxed
systems. The property is the canonical live-ebuild marker and its effect is
exactly portage's live-ebuild handling — no other behavior changes.

## Risks / Trade-offs

- None known: both declarations only remove work the merge should never do.
  Emerge-level verification happens on a Gentoo host (spc first), per the
  repo's convention that package behavior is observed on a host.
