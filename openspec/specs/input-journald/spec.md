# input-journald Specification

## Purpose

Ingestion of system events from the systemd journal: continuous tailing of new entries, rule matching on identifier and message, and delivery of matched entries to configured outputs.

## Requirements

### Requirement: Continuous journal tailing

The system SHALL run the journald input in a background thread that continuously follows new journal entries, starting from the end of the journal, without requiring a restart.

#### Scenario: New entry appears

- **WHEN** a new entry is appended to the journal while the system runs
- **THEN** the entry is processed without restarting the system

### Requirement: Journal entry match text

Each journal entry SHALL be matched against rules as the text "<identifier>: <message>", where the identifier is the entry's syslog identifier and defaults to "Unknown" when the entry carries none.

#### Scenario: Entry with identifier

- **WHEN** a journal entry with syslog identifier "sudo" is processed
- **THEN** the text matched against rules is "sudo: <message>"

#### Scenario: Entry without identifier

- **WHEN** a journal entry carries no syslog identifier
- **THEN** the text matched against rules starts with "Unknown: "

### Requirement: Matched entry event content

When a rule matches a journal entry, the system SHALL emit an event carrying the entry's full message, syslog identifier, journal timestamp, and source host, and SHALL route the event to the outputs configured on the matched rule.

#### Scenario: Session start event

- **WHEN** a "Started Session ... of user ..." journal entry matches a configured rule
- **THEN** an event containing the full message, identifier, journal timestamp, and host is delivered to the rule's configured outputs

### Requirement: Unavailable journal reported without crashing

When the journald input is configured but cannot operate — because the systemd bindings are missing or the system journal cannot be read — the system SHALL still start, SHALL keep the other configured inputs running, and SHALL report that the journald input is unavailable with a suggestion to disable it in the configuration.

#### Scenario: Systemd bindings missing

- **GIVEN** observer runs where the `systemd` Python bindings cannot be imported
- **WHEN** a configuration defining a journald input is started
- **THEN** observer starts, the other configured inputs keep processing events, and a message reports that the journald input is unavailable because its bindings are missing and suggests disabling the input in the configuration

#### Scenario: Journal unreadable

- **GIVEN** the bindings are present but the system journal cannot be opened for reading
- **WHEN** a configuration defining a journald input is started
- **THEN** observer starts, the other configured inputs keep processing events, and a message reports that the journald input cannot read the journal and suggests disabling the input in the configuration
