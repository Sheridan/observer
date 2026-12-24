# gentoo-packaging Specification

## Purpose

Installing and running observer on Gentoo from the repository's portage overlay: a live ebuild fetched from the project's git repository, dependencies declared as portage packages, a dedicated service user and group, a systemd unit, and a minimal system configuration free of secrets.

## Requirements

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

### Requirement: Merge executes no development workflow

The package SHALL complete its merge without executing the repository's development workflow: observer is pure Python, the compile phase SHALL be a no-op, and no target of the repository Makefile — which starts the service through the development runner — SHALL run during a merge. The compile phase SHALL NOT require network access.

#### Scenario: Merge does not start the service from the build directory

- **WHEN** the package is emerged
- **THEN** the merge completes without running any Makefile target, and no observer service process is started from the build directory

#### Scenario: Compile phase needs no network

- **GIVEN** a system whose portage FEATURES include network-sandbox
- **WHEN** the package is emerged
- **THEN** the compile phase completes without network access and the merge proceeds to the test and install phases

### Requirement: Runtime dependencies declared as portage packages

The package SHALL declare every runtime dependency of observer as a portage package so that emerging the package installs them before observer runs, SHALL NOT declare test-only dependencies as runtime dependencies, and SHALL declare the systemd journal bindings as a runtime dependency only when the `systemd` USE flag is enabled.

#### Scenario: Dependencies resolved automatically

- **WHEN** the package is emerged with the `systemd` USE flag enabled on a system that has none of observer's Python dependencies installed
- **THEN** portage installs the required Python interpreter and libraries, and the installed service starts without manual intervention

#### Scenario: Test dependencies stay out of runtime

- **WHEN** the package is emerged
- **THEN** the test framework is not pulled in as a runtime dependency

#### Scenario: Systemd bindings stay out without the flag

- **WHEN** the package is emerged with the `systemd` USE flag disabled
- **THEN** the systemd journal bindings are not pulled in as a runtime dependency

#### Scenario: Systemd bindings installed with the flag

- **WHEN** the package is emerged with the `systemd` USE flag enabled
- **THEN** the systemd journal bindings needed by the journald input are installed as a runtime dependency

### Requirement: Test suite gated behind the test USE flag

The package SHALL run its unit test suite during a merge only when the standard `test` USE flag is enabled for it, following the Gentoo convention of opt-in testing; with the flag disabled — the default — portage SHALL skip the package's test phase.

#### Scenario: Tests skipped without the flag

- **WHEN** the package is emerged with the `test` USE flag disabled
- **THEN** portage skips the test phase and the unit test suite does not run

#### Scenario: Tests run when the flag is enabled

- **WHEN** the package is emerged with the `test` USE flag enabled
- **THEN** the test phase runs the unit test suite against the fetched source tree

### Requirement: Test dependencies gated behind the test USE flag

The package SHALL declare its test-only dependencies only when the `test` USE flag is enabled, so that a merge without the flag pulls in no test tooling; with the flag enabled, the test framework SHALL be available to the test phase.

#### Scenario: No test tooling without the flag

- **WHEN** the package is emerged with the `test` USE flag disabled
- **THEN** the test framework is not pulled in as a dependency of the package

#### Scenario: Test framework available with the flag

- **WHEN** the package is emerged with the `test` USE flag enabled
- **THEN** the test framework is pulled in and available while the test phase runs

### Requirement: Dedicated service user and group

Installing the package SHALL provide a dedicated system user and group for observer. The user SHALL have a writable state directory that it owns, SHALL be a member of the group required to read the system journal, and SHALL NOT have an interactive login shell.

#### Scenario: User created by the package

- **WHEN** the package is installed on a system where the user does not exist
- **THEN** the user `observer` exists with its own primary group, the home directory `/var/lib/observer` owned by the user, membership of `systemd-journal`, and a non-login shell

### Requirement: Systemd service runs the daemon

The package SHALL install a systemd unit that starts observer as the dedicated service user with the system configuration file, and SHALL restart the service when it exits abnormally, only when the `systemd` USE flag is enabled; with the flag disabled — the default — no systemd unit SHALL be installed.

#### Scenario: Service starts at boot

- **GIVEN** the package was emerged with the `systemd` USE flag enabled
- **WHEN** the unit is enabled and the system boots
- **THEN** observer runs as user `observer` with `/etc/observer/config.yaml`

#### Scenario: Service recovers from a crash

- **WHEN** the observer process exits with a failure while the unit is active
- **THEN** systemd starts the service again

#### Scenario: No unit installed without the flag

- **WHEN** the package is emerged with the `systemd` USE flag disabled
- **THEN** no systemd unit is installed, while the module, launcher, and configuration install as usual

### Requirement: Minimal secret-free system configuration

The package SHALL install a minimal configuration at `/etc/observer/config.yaml` that contains placeholder credentials instead of real secrets and absolute paths for state and templates. The development configuration at the repository root SHALL NOT be part of the package.

#### Scenario: Installed configuration is a safe template

- **WHEN** the package is installed
- **THEN** `/etc/observer/config.yaml` exists with placeholder tokens, absolute state and template paths, and no real credentials

### Requirement: Configuration survives upgrades

The package SHALL preserve an administrator-modified system configuration when the package is upgraded or reinstalled.

#### Scenario: Modified config not overwritten

- **WHEN** the package is re-emerged over an existing installation whose `/etc/observer/config.yaml` was modified
- **THEN** portage reports the modification instead of silently replacing it, and the modified configuration remains in place

### Requirement: License declared consistently

The repository SHALL contain a LICENSE file whose license matches the license declared by the package.

#### Scenario: Repository and package agree

- **WHEN** the repository root and the ebuild are inspected
- **THEN** both declare the GPL-3 license