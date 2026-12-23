# Design

## Context

See proposal.md — Why. State of the world that shapes the approach:

- The project is a deliberate "virtual" uv project: `pyproject.toml` has no
  `[build-system]`, and the app runs as `PYTHONPATH=src python -m observer`
  (Makefile `start`). There is nothing for a Python build backend to install.
- Target tree verified on the Gentoo host (active repo
  `/storage/ceph/gentoo/portage`, synced 2026-12-16): all dependency atoms
  exist; Jinja2 ships as `dev-python/jinja2` (renamed from `dev-python/jinja`);
  `dev-lang/python:3.14` exists (3.14.10_p1 stable on amd64, 3.14.11 ~arch);
  `dev-python/python-systemd-236` supports `python3_{12..15}`;
  `acct-group/systemd-journal-0-r3` exists. An old, unregistered copy of the
  tree sits in `/var/db/repos/gentoo` and must not be confused with the active
  one.
- `src/observer/main.py` imports `observer.input.journald`, which imports
  `from systemd import journal` at module top: without the bindings the whole
  app crashes at startup.
- The root `config.yaml` holds real secrets and is gitignored;
  `examples/basic/` is a full development example with relative paths.
- The repository has no tags or releases, so only a live (9999) ebuild makes
  sense for now.
- The user wires the overlay into portage themselves; the package does not
  ship installation instructions.

## Goals / Non-Goals

**Goals:**

- A repository-local overlay that installs a working observer service with
  one `emerge`, resolving everything from portage.
- The daemon runs unprivileged, as a dedicated user with journal-read access.
- No secret ever ships inside the package.
- The journald input degrades gracefully instead of crashing the app.

**Non-Goals:**

- Submission to the main Gentoo tree (no fixed UID/GID policy, no upstream
  review requirements — this is a personal overlay).
- Versioned ebuilds or release packaging (no tags exist yet; revisit when
  they do).
- Changing the development workflow (uv, `make test`) — packaging is additive.
- A USE flag making `python-systemd` optional: it stays a hard runtime
  dependency; the graceful import covers absence without splitting the
  dependency graph.
- Adding `[build-system]` to the project.
- Overlay setup documentation in the README (the user handles installation).

## Decisions

### 1. Manual install in the ebuild, not `distutils-r1`

`src_install` copies `src/observer` into the interpreter's site directory
(`python_get_sitedir`) and generates an `/usr/bin/observer` wrapper that runs
`python -m observer "$@"` with the selected interpreter's shebang
(`python-any-r1`, `PYTHON_COMPAT=( python3_14 )`).

*Rationale*: the project intentionally has no build system; adding one would
contradict the "virtual project" philosophy documented in `pyproject.toml`
and serve no development purpose. *Alternative rejected*: adding a
setuptools `[build-system]` + `distutils-r1` — canonical, but changes the
project's declared philosophy for packaging convenience alone. If the project
ever becomes pip-installable, switching to `distutils-r1` is the migration
path.

### 2. Users and groups as `acct-user`/`acct-group` packages in the same overlay

`acct-group/observer` and `acct-user/observer` use the tree eclasses with
`ACCT_GROUP_ID=-1` / `ACCT_USER_ID=-1` (the eclasses prescribe dynamic ids for
overlays), `ACCT_USER_GROUPS=( observer systemd-journal )` (first entry is the
primary group), `ACCT_USER_HOME=/var/lib/observer`, default `/sbin/nologin`
shell. `acct-user_add_deps` then generates the RDEPEND on
`acct-group/observer` and `acct-group/systemd-journal` automatically; the
latter comes from the tree. The app ebuild depends on `acct-user/observer`
(+ `BDEPEND`/`IDPEND` where `fowners` must resolve the names at build/install
time, per the eclass documentation).

*Rationale*: this is the established Gentoo pattern; the eclasses also install
`sysusers.d` snippets and handle user updates/locking. *Alternative rejected*:
`enewuser` in the app's `pkg_setup` — not the tree convention, and the user
cannot be cleanly shared, updated, or removed.

### 3. Unit, minimal config, and state directories

- `files/observer.service`: `User=observer`, `Group=observer`,
  `ExecStart=/usr/bin/observer /etc/observer/config.yaml`,
  `Restart=on-failure`, `After=`/`Wants=network-online.target` (Telegram API
  and the Grafana listener need the network).
- `files/config.yaml`: trimmed from `examples/basic/example_config.yaml` —
  placeholder token, one example rule per input, absolute paths only:
  `session_storage.storage_folder: /var/lib/observer/storage`,
  `formatter.templates_path: /etc/observer/templates`. Installed to
  `/etc/observer/config.yaml` with mode `0640`, owner `root`, group
  `observer` (the service reads it; it will hold the real token). `/etc` is
  covered by the default `CONFIG_PROTECT`, so modifications survive upgrades
  (spec: "Configuration survives upgrades").
- Templates live under `/etc/observer/templates` (user-editable, same place as
  the config they belong to); the example templates from `examples/basic`
  install to the package documentation directory.
- The ebuild creates `/var/lib/observer/storage` owned by `observer:observer`
  (`keepdir` + `fowners`), so session storage works from the first start.

*Rationale for `files/` in the overlay rather than `examples/`*: the unit and
the packaged config are packaging artifacts with system paths, not
self-contained development examples; the project layout rule keeps file kinds
in their directories.

### 4. Lazy `systemd` import in the journald input

Move `from systemd import journal` out of module top into the point of use
(start of the input thread). `ImportError` and journal open/read failures
(`PermissionError`, `OSError`) are caught and reported through the existing
logging path with an operator-actionable message: the journald input is
unavailable and should be disabled by removing the `journald` section from the
input configuration. The application keeps running with the other inputs.
`main.py` needs no change: importing `observer.input.journald` no longer
touches `systemd`.

*Rationale*: satisfies the "report and suggest disabling" requirement while
keeping `python-systemd` a hard dependency (no USE-flag graph split).
*Alternative rejected*: fail-fast with a clear message at startup — rejected:
the user explicitly wants the rest of the system to keep working.

### 5. Dependencies as verified atoms

`RDEPEND`: `dev-lang/python:3.14=`, `dev-python/jinja2`, `dev-python/bottle`,
`dev-python/requests`, `dev-python/pyyaml`, `dev-python/python-systemd`,
`acct-user/observer`. `BDEPEND`: `dev-python/pytest` (test phase only).

*Rationale*: every atom was checked against the active tree on the host; the
`jinja2` name avoids the renamed-away `jinja`. `dev-lang/python:3.14=` matches
the slot regardless of whether the stable 3.14.10_p1 or ~arch 3.14.11 is
selected.

### 6. Tests inside the package

`src_test` runs the unit layer (`tests/unit`) against the checkout with
`PYTHONPATH=src`; the integration layer needs a live journal and network
endpoints and is not part of the package test phase. This is why `pytest` is a
BDEPEND.

### 7. License

Full GPL-3 text added as `LICENSE` in the repository root; the ebuild declares
`LICENSE="GPL-3"`. *Rationale*: the ebuild declaration must match the
repository; plain GPL-3 (no "or later") keeps the terms unambiguous.

### 8. Overlay layout and metadata

```
packaging/gentoo/
├── profiles/repo_name            <- "observer"
├── acct-group/observer/observer-0.ebuild
├── acct-user/observer/observer-0.ebuild
└── app-admin/observer/
    ├── observer-9999.ebuild      <- EAPI=8, git-r3, LICENSE="GPL-3", KEYWORDS=""
    ├── metadata.xml
    └── files/
        ├── observer.service
        ├── config.yaml
        └── templates/            <- example templates for /etc/observer
```

`EGIT_REPO_URI="https://github.com/Sheridan/observer.git"` (https, not the ssh
remote, so emerges work without user keys).

## Risks / Trade-offs

- [Manual-install ebuilds drift from distutils-r1 conventions] → contained in
  a personal overlay; decision 1 records the migration path if the project
  ever gains a build system.
- [Live ebuild means no pinning or reproducibility] → acceptable for personal
  use; versioned ebuilds from tags are a documented future step.
- [Lazy import defers the error to input start instead of install/startup] →
  the message is explicit and actionable; the spec fixes the observable
  behavior (app runs, other inputs work, message suggests disabling).
- [Stale tree copy in `/var/db/repos/gentoo` could mislead future checks] →
  it is unregistered (`portageq get_repos` resolves `gentoo` to
  `/storage/ceph/gentoo/portage`); the packaging-freshness rule in
  `openspec/config.yaml` covers re-verification at future explores.
- [Placeholder config could be shipped with a real token by accident] → the
  config is a new trimmed file, never the gitignored root `config.yaml`; the
  spec requires placeholder-only credentials.

## Migration Plan

Additive change: no data or workflow migration. Rollback is
`emerge --uninstall` of the three overlay packages plus removing the overlay
entry; the repository keeps working as a uv project unchanged.

## Open Questions

- Whether `src_test` should additionally run the integration layer when a
  readable journal happens to exist on the build host (skip-based detection,
  like the existing test suite does) — does not affect the specs or the task
  breakdown; decide during implementation.