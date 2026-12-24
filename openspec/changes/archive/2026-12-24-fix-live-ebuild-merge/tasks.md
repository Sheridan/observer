# Tasks

## 1. Ebuild: make the merge phase-correct

- [x] 1.1 Add an explicit no-op compile phase to `packaging/gentoo/app-admin/observer/observer-9999.ebuild`: `src_compile() { :; }` with a comment stating that observer is pure Python and the repository Makefile is a developer convenience the merge must not run (design D1). Place it between the dependency blocks and `src_test`, phase order preserved. Verify: `bash -n` passes on the ebuild; the diff shows only the new function plus its comment.
- [x] 1.2 Add `PROPERTIES="live"` to the metadata block next to `SLOT`/`KEYWORDS`, with a short comment that the live declaration grants the unpack phase network access under `FEATURES="network-sandbox"` for the git-r3 fetch (design D2). Verify: `bash -n` passes; the diff shows only the new declaration plus its comment; the ebuild now differs from the pre-fix copy by exactly these two declarations.

## 2. Verification

- [x] 2.1 Run `openspec validate fix-live-ebuild-merge --strict` and confirm it passes; review `git diff` over `packaging/` to confirm only the two declarations are present (Makefile, unit, user/group, dependencies, configuration untouched).
- [ ] 2.2 Emerge-level verification on a Gentoo host: `emerge =app-admin/observer-9999` with the `systemd` USE flag completes the merge (compile phase no-op, fetch succeeds under network-sandbox), `qlist -v app-admin/observer` reports the package, and no observer process was started from the build directory. Per repo convention this is observed on the host — the home-it `observer-ebuild-migration` bootstrap (spc) is the first run; note the outcome in the final report.

## Workflow follow-up

- Re-import the fixed ebuild into babylon_5: the import already carries `PROPERTIES="live"` — after this change the owner ebuild and the import agree on the merge-relevant declarations.
- Archive the change once implementation and verification are accepted; the project lifecycle commits and pushes automatically after archive.
