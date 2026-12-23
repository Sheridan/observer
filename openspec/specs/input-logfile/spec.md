# input-logfile Specification

## Purpose

Tail-style watching of plain log files: per-rule file polling with read positions persisted across restarts, truncation handling, and event production from matched lines.

## Requirements

### Requirement: Periodic file polling

The system SHALL watch each logfile rule's configured file path in a background thread, checking for new content approximately once per second.

#### Scenario: New lines appended

- **WHEN** new lines are appended to a watched file
- **THEN** the lines are processed on a subsequent poll without restarting the system

### Requirement: Read position persistence

The system SHALL persist the read position of each rule in session storage and SHALL resume reading from the stored position after a restart, so already processed lines are not emitted again.

#### Scenario: Restart with stored position

- **WHEN** the system restarts and a read position is stored for a rule
- **THEN** reading resumes from the stored position and previously processed lines are not re-emitted

### Requirement: First watch starts at end of file

When no read position is stored for a rule, the system SHALL start reading at the end of the file, ignoring content that already exists.

#### Scenario: First watch of a file

- **WHEN** a logfile rule is watched for the first time and the file already contains lines
- **THEN** only lines appended after the first poll are processed

### Requirement: Truncated file handling

When a watched file is smaller than its stored read position, the system SHALL report the truncation and resume reading at the end of the file.

#### Scenario: File truncated or replaced

- **WHEN** the watched file's size is smaller than the stored read position
- **THEN** the system reports that the log file was truncated and continues reading from the end of the file

### Requirement: Matched line event content

Each new non-empty line SHALL be matched against its rule; when the rule matches, the system SHALL emit an event carrying the full line, the rule's configured identifier or "unset" when the rule defines none, and SHALL route the event to the outputs configured on the rule.

#### Scenario: Matched line with identifier configured

- **WHEN** a new line matches a rule that defines an `identifier`
- **THEN** an event with the full line and that identifier is delivered to the rule's configured outputs

#### Scenario: Matched line without identifier

- **WHEN** a new line matches a rule that defines no `identifier`
- **THEN** the event's identifier is "unset"

### Requirement: Unreadable file does not stop polling

When a watched file cannot be opened or read, the system SHALL report the error and continue polling subsequent cycles.

#### Scenario: File temporarily unavailable

- **WHEN** a watched file cannot be opened during a poll cycle
- **THEN** the system reports the read error and keeps polling on the next cycle
