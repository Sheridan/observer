# Spec Delta

## MODIFIED Requirements

### Requirement: Live package fetched from the repository

The overlay SHALL provide a live ebuild (version 9999) that fetches observer's source directly from the project's git repository, and installing it SHALL place the observer module and an executable `observer` launcher on the system. The ebuild SHALL carry the live-ebuild declaration, so that the source fetch receives the network access portage grants live ebuilds when network sandboxing is on. The launcher SHALL run with the script's directory excluded from the import path.

#### Scenario: Emerge installs the package from git

- **WHEN** the package is emerged from the overlay on a Gentoo system
- **THEN** portage fetches the source from the project's git repository rather than a release archive, and the installation completes with `/usr/bin/observer` executable and the observer module importable from the system Python

#### Scenario: Source fetch succeeds under network-sandbox

- **GIVEN** a system whose portage FEATURES include network-sandbox
- **WHEN** the package is emerged
- **THEN** portage fetches the source in the unpack phase — the live-ebuild network grant applies — and the merge is not blocked by a sandboxed fetch

#### Scenario: Launcher starts on a system with /usr/bin wrappers

- **GIVEN** a system whose `/usr/bin` carries python-exec2 wrapper scripts, such as `bottle.py` from `dev-python/bottle`
- **WHEN** the installed launcher runs as the service's `ExecStart`
- **THEN** observer's imports resolve from site-packages rather than from `/usr/bin`, and the service runs instead of dying with the wrapper's exit-127 error
