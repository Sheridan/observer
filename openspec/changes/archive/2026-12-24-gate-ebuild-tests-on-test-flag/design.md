# Design

## Context

See proposal.md — Why. Current state: `packaging/gentoo/app-admin/observer/observer-9999.ebuild`
(EAPI 8, `git-r3` + `python-any-r1` + `systemd`) defines `src_test()` running
`pytest tests/unit` with `PYTHONPATH` pointed at the source tree, declares
`dev-python/pytest` unconditionally in `BDEPEND` and
`dev-python/python-systemd` unconditionally in `RDEPEND`, installs the unit
unconditionally via `systemd_dounit`, and declares no USE flags. The
`gentoo-packaging` spec already requires test dependencies to stay out of
the runtime; this change adds opt-in gating for the test phase and the
systemd integration.

## Goals / Non-Goals

**Goals:**

- Follow the canonical Gentoo idiom for opt-in behavior so the overlay
  package behaves like packages in the main tree.
- Keep the test phase, the test framework, the systemd unit, and the journal
  bindings off unless the user enables the respective flag for the package.

**Non-Goals:**

- No change to what `src_test` does when it runs — it keeps invoking
  `pytest tests/unit` with `PYTHONPATH` set to the source tree.
- No change to the unit file contents, the service user and group, or the
  development workflow (`make test` in the project environment is
  unaffected). The journald input's graceful "bindings missing" report is
  existing behavior and stays as is.
- No default-on flags: neither `test` nor `systemd` is enabled via a `+`
  prefix or any shipped package USE default.

## Decisions

1. **Declare both flags in one `IUSE="systemd test"`, off by default, and
   gate the test phase with `RESTRICT="!test? ( test )"` rather than a
   `use test` guard inside `src_test`.** The conditional RESTRICT is the
   canonical Gentoo pattern: portage skips the whole test phase at the
   package level, and the intent is visible in the ebuild metadata. A manual
   guard would duplicate the mechanism in a second place and is less
   conventional. Both flags default off, per the maintainer's opt-in
   requirement.

2. **Gate `dev-python/pytest` behind `test? ( ... )` in `BDEPEND`.**
   Otherwise every merge pulls the test framework in even though nothing can
   run it. `acct-user/observer` stays unconditional in `BDEPEND` because
   `src_install`'s `fowners` needs the service user regardless of testing.
   The existing BDEPEND comment is updated to say the test dependency
   applies only with the flag.

3. **No `metadata.xml` change.** `test` and `systemd` are both standard,
   self-explanatory USE flags; `<useflag>` entries in pkgmetadata exist to
   document project-specific flags. Declaring them anyway was considered
   and rejected as noise.

4. **Update `doc/packaging.md`** where it describes `src_test`, the
   dependencies, and the systemd unit, including how to opt in (for example
   `USE="test systemd" emerge app-admin/observer` or one-line
   `/etc/portage/package.use` entries). Documentation freshness is a project
   policy, and the current text states that tests run and the unit installs
   on every merge.

5. **Gate the unit with `use systemd && systemd_dounit "${FILESDIR}/observer.service"`
   in `src_install`.** Guarding the call is the canonical pattern for
   conditional file installation; `RESTRICT` is a phase mechanism and does
   not apply to it. The `systemd` eclass stays inherited — it provides the
   function the guard calls.

6. **Gate `dev-python/python-systemd` behind `systemd? ( ... )` in
   `RDEPEND`, per the maintainer's choice.** The flag then means "systemd
   integration": unit plus journal bindings. The journald input imports the
   bindings lazily and already reports "systemd python bindings are
   missing" gracefully, so a merge without the flag degrades to a clear
   runtime report instead of a broken install. Keeping the dependency
   unconditional was considered and rejected.

## Risks / Trade-offs

- [Users who expected tests to run or the service to install on a plain
  merge stop seeing them] → documented in `doc/packaging.md`; enabling a
  flag is one line of package USE configuration.
- [A journald-enabled config on a system emerged without `systemd` reports
  missing bindings] → accepted: the report already tells the operator how
  to proceed, and the docs cover the flag.
- [A broken test suite could go unnoticed if nobody enables the flag] →
  accepted: this is exactly the Gentoo trade-off. Developers and CI run the
  suite through `make test` in the project environment, which is unaffected.