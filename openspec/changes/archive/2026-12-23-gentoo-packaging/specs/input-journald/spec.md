# Spec Delta

## ADDED Requirements

### Requirement: Unavailable journal reported without crashing

When the journald input is configured but cannot operate — because the systemd
bindings are missing or the system journal cannot be read — the system SHALL
still start, SHALL keep the other configured inputs running, and SHALL report
that the journald input is unavailable with a suggestion to disable it in the
configuration.

#### Scenario: Systemd bindings missing

- **GIVEN** observer runs where the `systemd` Python bindings cannot be imported
- **WHEN** a configuration defining a journald input is started
- **THEN** observer starts, the other configured inputs keep processing events, and a message reports that the journald input is unavailable because its bindings are missing and suggests disabling the input in the configuration

#### Scenario: Journal unreadable

- **GIVEN** the bindings are present but the system journal cannot be opened for reading
- **WHEN** a configuration defining a journald input is started
- **THEN** observer starts, the other configured inputs keep processing events, and a message reports that the journald input cannot read the journal and suggests disabling the input in the configuration