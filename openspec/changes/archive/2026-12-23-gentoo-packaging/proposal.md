# Proposal

## Why

observer can only be run from a development checkout (`make start`); there is
no supported way to install it as a system service. Gentoo is the target
platform, so a package makes deployment reproducible: portage resolves the
dependencies, a dedicated service user isolates the daemon, and a systemd unit
survives reboots and upgrades. In addition, the journald input hard-imports
the `systemd` bindings at module load, so missing bindings or an unreadable
journal crash the whole application at startup — an unacceptable failure mode
for a packaged service.

## What Changes

- Add a Gentoo overlay under `packaging/gentoo/`:
  - live ebuild `app-admin/observer/observer-9999.ebuild` (EAPI 8, `git-r3`)
    that fetches the source directly from the GitHub repository, is licensed
    GPL-3, carries no keywords, and installs the `src/observer` package, an
    `/usr/bin/observer` wrapper, the bundled examples, and a minimal config;
  - `acct-user/observer` and `acct-group/observer` ebuilds built on the
    `acct-user`/`acct-group` eclasses (dynamic ids, the overlay convention):
    the service user gets home `/var/lib/observer` and membership of
    `systemd-journal`, pulled in through `acct-user_add_deps` against the
    tree's `acct-group/systemd-journal`;
  - `files/observer.service`, a systemd unit running as the service user with
    `/etc/observer/config.yaml`;
  - `files/config.yaml`, a minimal placeholder config: no secrets, absolute
    paths only.
- Declare dependencies as portage atoms verified against the local tree:
  `dev-lang/python:3.14=`, `dev-python/jinja2`, `dev-python/bottle`,
  `dev-python/requests`, `dev-python/pyyaml`,
  `dev-python/python-systemd`; `dev-python/pytest` as a test-only build
  dependency.
- Add a `LICENSE` file (GPL-3) at the repository root so the repository and
  the ebuild license declaration agree.
- Make the journald input degrade gracefully: import `systemd.journal`
  lazily; when the bindings are missing or the journal is unavailable, report
  a clear message suggesting that the operator disable the journald input,
  while the rest of the system keeps running.
- Update the Project layout section of `openspec/config.yaml` to list
  `packaging/` as a fixed location.

## Capabilities

### New Capabilities

- `gentoo-packaging`: installing and running observer on Gentoo from the
  repository's portage overlay — live ebuild fetched from git, declared
  dependencies, dedicated service user and group, systemd unit, and a minimal
  system configuration.

### Modified Capabilities

- `input-journald`: adds a requirement that missing systemd bindings or an
  unreadable journal are reported with a suggestion to disable the input,
  instead of crashing the application at startup.

## Impact

- New: `packaging/gentoo/**` (overlay with three ebuilds, overlay metadata,
  systemd unit, minimal config) and `LICENSE`.
- Changed: `src/observer/input/journald.py` (lazy import, graceful reporting);
  the journald integration test already skips when the journal is unreadable —
  the new behavior needs test coverage.
- Dependencies: no new runtime dependency for the application; packaging
  binds to portage atom names — notably `dev-python/jinja2`, which the current
  tree carries under that name after the rename from `dev-python/jinja`.
- The development workflow (uv, `make test`) is unchanged; packaging is
  additive.
- The root `config.yaml` (real secrets, gitignored) is never packaged; only
  the placeholder config ships.