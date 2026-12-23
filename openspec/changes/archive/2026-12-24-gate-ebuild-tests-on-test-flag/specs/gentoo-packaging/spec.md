# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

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