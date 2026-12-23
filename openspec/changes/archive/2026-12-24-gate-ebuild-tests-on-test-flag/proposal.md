# Proposal

## Why

The `app-admin/observer` ebuild runs its test phase unconditionally, always
pulls `dev-python/pytest` in as a build dependency, and always installs its
systemd unit together with the journal bindings the journald input needs.
Gentoo convention is that such integrations are opt-in through the standard
USE flags, so that an ordinary merge neither runs tests, carries test
tooling, nor installs systemd integration the user did not ask for.

## What Changes

- Declare the standard `test` and `systemd` USE flags in
  `observer-9999.ebuild` (`IUSE="systemd test"`, both off by default) and
  restrict the test phase with `RESTRICT="!test? ( test )"`, the canonical
  Gentoo idiom: portage skips `src_test` unless the flag is enabled.
- Gate `dev-python/pytest` behind `test? ( ... )` in `BDEPEND`, so the test
  framework is only pulled in when tests can actually run; update the
  surrounding ebuild comment accordingly.
- Gate the systemd integration behind the `systemd` flag: move
  `dev-python/python-systemd` into `systemd? ( ... )` in `RDEPEND` and wrap
  `systemd_dounit` in `use systemd && ...` in `src_install`, so the unit and
  the journal bindings are installed only when requested. Without the flag
  the journald input reports the missing bindings at runtime — existing
  graceful behavior.
- Update `doc/packaging.md` so the documented behavior matches: tests run
  only with the `test` USE flag, the unit and the bindings only with
  `systemd`, including how to enable each.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `gentoo-packaging`: add requirements that the package tests itself only
  when the `test` USE flag is enabled and pulls in test-only dependencies
  only with it; modify the runtime-dependency and systemd requirements so
  the unit and its journal bindings are installed only with the `systemd`
  USE flag (both flags off by default, per Gentoo convention).

## Impact

- `packaging/gentoo/app-admin/observer/observer-9999.ebuild`: `IUSE`,
  `RESTRICT`, gated `BDEPEND`, gated `RDEPEND`, guarded `systemd_dounit`,
  comments.
- `doc/packaging.md`: gating behavior for both flags and how to opt in.
- No change to the unit file contents, the service user and group, or the
  development workflow (`make test` is unaffected). Users who relied on a
  plain merge for tests or for the systemd service must now enable the
  respective USE flag; without `systemd`, the journald input reports the
  missing bindings at runtime.