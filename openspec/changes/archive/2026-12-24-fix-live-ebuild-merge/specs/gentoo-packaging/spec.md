# Spec Delta

## ADDED Requirements

### Requirement: Merge executes no development workflow

The package SHALL complete its merge without executing the repository's development workflow: observer is pure Python, the compile phase SHALL be a no-op, and no target of the repository Makefile — which starts the service through the development runner — SHALL run during a merge. The compile phase SHALL NOT require network access.

#### Scenario: Merge does not start the service from the build directory

- **WHEN** the package is emerged
- **THEN** the merge completes without running any Makefile target, and no observer service process is started from the build directory

#### Scenario: Compile phase needs no network

- **GIVEN** a system whose portage FEATURES include network-sandbox
- **WHEN** the package is emerged
- **THEN** the compile phase completes without network access and the merge proceeds to the test and install phases

## MODIFIED Requirements

### Requirement: Live package fetched from the repository

The overlay SHALL provide a live ebuild (version 9999) that fetches observer's source directly from the project's git repository, and installing it SHALL place the observer module and an executable `observer` launcher on the system. The ebuild SHALL carry the live-ebuild declaration, so that the source fetch receives the network access portage grants live ebuilds when network sandboxing is on.

#### Scenario: Emerge installs the package from git

- **WHEN** the package is emerged from the overlay on a Gentoo system
- **THEN** portage fetches the source from the project's git repository rather than a release archive, and the installation completes with `/usr/bin/observer` executable and the observer module importable from the system Python

#### Scenario: Source fetch succeeds under network-sandbox

- **GIVEN** a system whose portage FEATURES include network-sandbox
- **WHEN** the package is emerged
- **THEN** portage fetches the source in the unpack phase — the live-ebuild network grant applies — and the merge is not blocked by a sandboxed fetch
