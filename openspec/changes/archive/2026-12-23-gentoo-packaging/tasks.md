# Tasks

## 1. Journald input graceful degradation

- [x] 1.1 Make the `systemd` import lazy in `src/observer/input/journald.py`: move `from systemd import journal` to the point of use, catch the import failure and journal open/read failures, and report an operator-actionable message suggesting disabling the journald input in the configuration while the rest of the system keeps running. Verify: the new unit tests from 1.2 pass and `make test` is green.
- [x] 1.2 Add unit tests in `tests/unit` covering both failure modes (systemd bindings missing; journal unreadable): observer starts, other configured inputs keep processing events, and a message suggests disabling the input. Verify: `make test` passes and the existing journald integration tests still pass or skip as before.

## 2. Repository consistency

- [x] 2.1 Add the full GPL-3 text as `LICENSE` in the repository root. Verify: the file exists at the repository root and contains the GNU GPL v3 text.
- [x] 2.2 Update the Project layout section of `openspec/config.yaml` to list `packaging/` as the fixed location for packaging artifacts. Verify: `openspec list --json` succeeds and the layout section mentions `packaging/`.

## 3. Overlay: account packages

- [x] 3.1 Create the overlay skeleton `packaging/gentoo/` with `profiles/repo_name` (`observer`) and the category directories. Verify: the directory tree matches the layout in design.md.
- [x] 3.2 Add `acct-group/observer/observer-0.ebuild` (EAPI 8, `inherit acct-group`, `ACCT_GROUP_ID=-1`). Verify: the ebuild parses without errors under portage (`ebuild <file> manifest` against a disposable copy in `trash/`).
- [x] 3.3 Add `acct-user/observer/observer-0.ebuild` (`ACCT_USER_ID=-1`, `ACCT_USER_GROUPS=( observer systemd-journal )`, `ACCT_USER_HOME=/var/lib/observer`, `acct-user_add_deps`). Verify: the same parse check, and groups, home, and shell match the "Dedicated service user and group" spec requirement.

## 4. Overlay: application package

- [x] 4.1 Add `app-admin/observer/observer-9999.ebuild`: EAPI 8 with `git-r3` (`EGIT_REPO_URI` pointing at the https GitHub remote), `LICENSE="GPL-3"`, `KEYWORDS=""`, `PYTHON_COMPAT=( python3_14 )`, the RDEPEND/BDEPEND atoms from design.md, a manual `src_install` (site-packages copy, `/usr/bin/observer` wrapper, bundled examples into the doc directory, `keepdir` + `fowners` for `/var/lib/observer/storage`), and a `src_test` running `tests/unit` with `PYTHONPATH=src`. Verify: the parse check from 3.2 passes, the dependency list matches the atoms verified against the tree, and the installed file list covers the `gentoo-packaging` spec requirements.
- [x] 4.2 Add `app-admin/observer/files/observer.service` (`User=observer`, `Group=observer`, `ExecStart=/usr/bin/observer /etc/observer/config.yaml`, `Restart=on-failure`, `After=`/`Wants=network-online.target`). Verify: the unit fields cover the "Systemd service runs the daemon" spec requirement.
- [x] 4.3 Add `app-admin/observer/files/config.yaml` (trimmed from `examples/basic/example_config.yaml`: placeholder token only, absolute paths `/var/lib/observer/storage` and `/etc/observer/templates`) and `app-admin/observer/files/templates/` with the example templates for `/etc/observer/templates`. Verify: no real credentials in the config (grep for token patterns), all paths absolute, and every template referenced by the config exists under `files/templates/`.
- [x] 4.4 Add `app-admin/observer/metadata.xml` with the maintainer and package description. Verify: the file parses as XML (e.g. `python3 -c "import xml.etree.ElementTree as ET; ET.parse('...')"`).

## 5. Integration check

- [x] 5.1 Run the full verification pass: `make test` green, `openspec validate` passes for this change, and a review of the packaged file list against the `gentoo-packaging` and `input-journald` spec requirements (including `/etc` config protection for the installed config and templates, and license consistency between repository and ebuild). Verify: all commands succeed and every spec requirement maps to a delivered artifact or code change.

## Workflow follow-up

- The user wires the overlay into portage (`/etc/portage/repos.conf`) and emerges `acct-group/observer`, `acct-user/observer`, and `app-admin/observer` on the host — installation on the system is handled by the user (proposal non-goal).
- Archive the change once implementation and verification are complete; the `git-commit-push` lifecycle action commits and pushes the result.