# Spec Delta

## MODIFIED Requirements

### Requirement: Optional IPv4-only mode

When the telegram output configuration enables `ipv4`, the system SHALL force outbound connections to use IPv4. When the option is absent, IPv4-only mode SHALL be disabled and the output plugin SHALL initialize normally.

#### Scenario: IPv4 enabled

- **WHEN** the output configuration sets `ipv4` to a truthy value
- **THEN** outbound API connections are made over IPv4

#### Scenario: IPv4 omitted

- **WHEN** the output configuration does not define `ipv4`
- **THEN** the output plugin initializes without forcing IPv4 and connections are not restricted to IPv4

### Requirement: Failures are reported and non-fatal

When a Bot API call fails at the transport level or returns a non-200 status, the system SHALL report the failure and continue processing; a failed delivery SHALL NOT stop the system or other deliveries. A non-200 report SHALL include the response details instead of raising an internal error that masks them.

#### Scenario: API unreachable

- **WHEN** a Bot API request raises a transport exception
- **THEN** the exception is reported and the system keeps running

#### Scenario: API returns an error status

- **WHEN** the Bot API responds with a non-200 status
- **THEN** the failure is reported together with the response status and body, and the system keeps running