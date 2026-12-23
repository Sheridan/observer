# Spec Delta

## ADDED Requirements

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