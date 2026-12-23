# gentoo-packaging Specification

## Purpose

Installing and running observer on Gentoo from the repository's portage overlay: a live ebuild fetched from the project's git repository, dependencies declared as portage packages, a dedicated service user and group, a systemd unit, and a minimal system configuration free of secrets.

## Requirements

### Requirement: Live package fetched from the repository

The overlay SHALL provide a live ebuild (version 9999) that fetches observer's source directly from the project's git repository, and installing it SHALL place the observer module and an executable `observer` launcher on the system.

#### Scenario: Emerge installs the package from git

- **WHEN** the package is emerged from the overlay on a Gentoo system
- **THEN** portage fetches the source from the project's git repository rather than a release archive, and the installation completes with `/usr/bin/observer` executable and the observer module importable from the system Python

### Requirement: Runtime dependencies declared as portage packages

The package SHALL declare every runtime dependency of observer as a portage package so that emerging the package installs them before observer runs, and SHALL NOT declare test-only dependencies as runtime dependencies.

#### Scenario: Dependencies resolved automatically

- **WHEN** the package is emerged on a system that has none of observer's Python dependencies installed
- **THEN** portage installs the required Python interpreter and libraries, and the installed service starts without manual intervention

#### Scenario: Test dependencies stay out of runtime

- **WHEN** the package is emerged
- **THEN** the test framework is not pulled in as a runtime dependency

### Requirement: Dedicated service user and group

Installing the package SHALL provide a dedicated system user and group for observer. The user SHALL have a writable state directory that it owns, SHALL be a member of the group required to read the system journal, and SHALL NOT have an interactive login shell.

#### Scenario: User created by the package

- **WHEN** the package is installed on a system where the user does not exist
- **THEN** the user `observer` exists with its own primary group, the home directory `/var/lib/observer` owned by the user, membership of `systemd-journal`, and a non-login shell

### Requirement: Systemd service runs the daemon

The package SHALL install a systemd unit that starts observer as the dedicated service user with the system configuration file, and SHALL restart the service when it exits abnormally.

#### Scenario: Service starts at boot

- **WHEN** the unit is enabled and the system boots
- **THEN** observer runs as user `observer` with `/etc/observer/config.yaml`

#### Scenario: Service recovers from a crash

- **WHEN** the observer process exits with a failure while the unit is active
- **THEN** systemd starts the service again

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