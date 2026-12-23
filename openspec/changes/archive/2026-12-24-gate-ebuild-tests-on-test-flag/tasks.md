# Tasks

## 1. Ebuild: gate tests and systemd integration behind USE flags

- [x] 1.1 Declare `IUSE="systemd test"` and add `RESTRICT="!test? ( test )"` in `packaging/gentoo/app-admin/observer/observer-9999.ebuild`, next to the other package metadata (`SLOT`/`KEYWORDS`) (design decision 1). Verify: `bash -n` passes on the ebuild, and the diff shows exactly the two new declarations with no other metadata touched.
- [x] 1.2 Gate `dev-python/pytest` behind `test? ( dev-python/pytest )` in `BDEPEND` and rewrite the BDEPEND comment so it states that the test framework is only pulled in when the `test` USE flag is enabled; `acct-user/observer` stays unconditional (design decision 2). Verify: `bash -n` passes, and the diff shows only the pytest line becoming conditional plus the updated comment.
- [x] 1.3 Gate `dev-python/python-systemd` behind `systemd? ( dev-python/python-systemd )` in `RDEPEND` and add a short comment explaining that the journal bindings serve the journald input and follow the flag (design decision 6). Verify: `bash -n` passes, and the diff shows only the python-systemd line becoming conditional plus the comment.
- [x] 1.4 Wrap the unit installation in `src_install` as `use systemd && systemd_dounit "${FILESDIR}/observer.service"` (design decision 5). Verify: `bash -n` passes, and the diff shows only the `systemd_dounit` line guarded.

## 2. Documentation: describe the opt-in behavior

- [x] 2.1 Update `doc/packaging.md`: the `src_test` paragraph and the Dependencies section must state that the unit test suite runs only with the `test` USE flag and pytest is only pulled in with it; the Systemd unit section must state that the unit and the journal bindings are installed only with the `systemd` USE flag and that the journald input reports missing bindings without it; show how to opt in (for example `USE="test systemd" emerge app-admin/observer` or `/etc/portage/package.use` entries). Verify: the document no longer claims that tests run or the unit installs on every merge, and the instructions match the flags declared in the ebuild.

## 3. Verification

- [x] 3.1 Run `openspec validate gate-ebuild-tests-on-test-flag --strict` and confirm it passes; review `git diff` over `packaging/` and `doc/` to confirm only the intended gating changes are present (design decision 3: `metadata.xml` untouched). Emerge-level behavior (test phase, unit installation, dependency resolution with and without each flag) can only be observed on a Gentoo host — note this in the final report if no Gentoo tooling is available here.

## Workflow follow-up

- Archive the change once implementation and verification are accepted; the project lifecycle commits and pushes automatically after archive.