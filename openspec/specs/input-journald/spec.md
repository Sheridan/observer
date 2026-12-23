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
