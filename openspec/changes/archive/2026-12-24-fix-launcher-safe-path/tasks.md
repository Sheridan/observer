# Tasks

## 1. Ebuild: safe-path launcher shebang

- [x] 1.1 In `packaging/gentoo/app-admin/observer/observer-9999.ebuild`, change the generated launcher's shebang from `#!/usr/bin/${EPYTHON}` to `#!/usr/bin/${EPYTHON} -P` and add a short comment: the script directory (`/usr/bin`) must stay out of `sys.path` so python-exec2 wrapper scripts carried there by other packages (e.g. `bottle.py` from `dev-python/bottle`) cannot shadow the site-packages imports (design D1). Verify: `bash -n` passes on the ebuild; the diff shows only the shebang line plus the comment.

## 2. Verification

- [x] 2.1 Run `openspec validate fix-launcher-safe-path --strict` and confirm it passes; review `git diff` over `packaging/` to confirm only the launcher block changed (Makefile, unit, user/group, dependencies, configuration untouched).
- [x] 2.2 Emerge-level verification on a Gentoo host: re-merge `=app-admin/observer-9999`, start the service — it stays active, the journal shows no exit-127 wrapper error, and the telegram liveness message arrives. Per repo convention this is observed on the host — the home-it `observer-ebuild-migration` verification on spc is the first run; note the outcome in the final report.

## Workflow follow-up

- Re-import the fixed ebuild into babylon_5.
- Archive the change once implementation and verification are accepted; the project lifecycle commits and pushes automatically after archive.
