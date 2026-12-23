# output-telegram Specification

## Purpose

Delivery of formatted messages to Telegram chats via the Bot API: per-target room lists, HTML rendering settings, optional IPv4-only connections, and non-fatal failure handling.

## Requirements

### Requirement: Message delivery to rooms

The system SHALL deliver each message to every chat room configured on the addressed target, by calling the Telegram Bot API `sendMessage` method with the configured bot token.

#### Scenario: Target with multiple rooms

- **WHEN** a message is delivered to a telegram target whose configuration lists two rooms
- **THEN** the Bot API `sendMessage` is called once per room

### Requirement: HTML rendering without link previews

The system SHALL send messages with HTML parse mode enabled and link previews disabled.

#### Scenario: Message sent

- **WHEN** a message is delivered through the Telegram Bot API
- **THEN** the request specifies HTML parse mode and disables web page previews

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

### Requirement: Configurable Bot API base URL

The system SHALL send Bot API requests to the base URL configured in the
telegram output's `api_url` option, using the standard Bot API path
`/bot<token>/<method>`. When `api_url` is not configured, the system SHALL use
the public Telegram Bot API base URL `https://api.telegram.org`.

#### Scenario: Custom base URL configured

- **WHEN** the telegram output configuration sets `api_url` to a custom address
- **THEN** Bot API requests are sent to that address with the standard
  `/bot<token>/<method>` path appended

#### Scenario: Base URL omitted

- **WHEN** the telegram output configuration does not define `api_url`
- **THEN** Bot API requests are sent to `https://api.telegram.org`
