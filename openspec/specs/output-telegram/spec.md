# output-telegram Specification

## Purpose

Delivery of formatted messages to Telegram chats via the Bot API: per-target room lists, HTML rendering settings, optional IPv4-only connections, and non-fatal failure handling.

## Requirements

### Requirement: Message delivery to rooms

The system SHALL deliver each merged batch to every chat room configured on the addressed target, by calling the Telegram Bot API `sendMessage` method once per room per flush. Delivery is asynchronous: rendered messages accumulate in a per-target buffer and are sent as one merged message when the buffer is flushed.

#### Scenario: Target with multiple rooms

- **WHEN** a merged batch is flushed for a telegram target whose configuration lists two rooms
- **THEN** the Bot API `sendMessage` is called once per room with the same merged content

#### Scenario: Empty buffer is not sent

- **WHEN** the flush interval elapses and a target's buffer holds no messages
- **THEN** no Bot API request is made for that target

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

When a Bot API call fails at the transport level or returns a non-200 status, the system SHALL report the failure and continue processing; a failed delivery SHALL NOT stop the system or other deliveries. A non-200 report SHALL include the response details instead of raising an internal error that masks them. When a whole batch fails on every bot, the batch enters the pending queue and the failure is reported; the system keeps running.

#### Scenario: API unreachable

- **WHEN** a Bot API request raises a transport exception
- **THEN** the exception is reported and the system keeps running

#### Scenario: API returns an error status

- **WHEN** the Bot API responds with a non-200 status
- **THEN** the failure is reported together with the response status and body, and the system keeps running

#### Scenario: Batch fails on all bots

- **WHEN** every bot fails for a merged batch
- **THEN** the failure is reported, the batch is kept for retry, and the system keeps running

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

### Requirement: Multiple bot tokens

The telegram output SHALL accept a list of bot tokens in the `tokens` option. A single-token configuration using `token` SHALL remain valid and behave as a one-entry token list.

#### Scenario: Token list configured

- **WHEN** the telegram output configuration defines `tokens` with two entries
- **THEN** the output uses both tokens for Bot API calls

#### Scenario: Single token configured

- **WHEN** the telegram output configuration defines only `token`
- **THEN** the output behaves as if `tokens` contained that one token

### Requirement: Round-robin token rotation

The system SHALL select the bot token for each Bot API call round-robin over the configured token list, advancing the cursor on every call. The rotation cursor SHALL live only in memory: after a restart, rotation starts from the first token, and no token order or pending state is persisted.

#### Scenario: Consecutive calls rotate tokens

- **WHEN** two Bot API calls are made with a two-token configuration
- **THEN** the first call uses the first token and the second call uses the second token

#### Scenario: Rotation restarts after restart

- **WHEN** the system is restarted after rotation had advanced past the first token
- **THEN** the first Bot API call after startup uses the first configured token

### Requirement: Per-bot retry on failure

When a Bot API call fails, the system SHALL retry the same request through the next token in the rotation, trying each token exactly once per delivery attempt, until either a token succeeds or every token has been tried.

#### Scenario: Second bot succeeds

- **WHEN** the first token's Bot API call fails and the second token's call succeeds
- **THEN** the message is delivered and no further retry happens for it

#### Scenario: All tokens fail once each

- **WHEN** every configured token fails during one delivery attempt
- **THEN** the attempt stops after the last token and the request is not retried with the same token again

### Requirement: Asynchronous per-target message buffering

The system SHALL buffer rendered messages per target and flush each non-empty buffer every `flush_interval` seconds, joining the buffered messages into one merged message. Messages SHALL NOT be sent to the Bot API immediately upon arrival; a message SHALL be delivered no sooner than the next flush. The default `flush_interval` is 40 seconds.

#### Scenario: Messages wait for flush

- **WHEN** a message arrives for a target whose buffer has not been flushed
- **THEN** the message is held in the buffer and no Bot API request is made for it

#### Scenario: Flush sends one merged message

- **WHEN** the flush interval elapses and the buffer holds three messages
- **THEN** a single Bot API request is made whose text contains all three messages

#### Scenario: Custom flush interval

- **WHEN** the telegram output configuration sets `flush_interval`
- **THEN** buffers are flushed at that interval

### Requirement: Merged batches with configurable separator

The system SHALL join buffered messages of one flush into a single message separated by the configured separator string, default `➿`. The separator SHALL occupy its own line: messages are joined as `<message>\n<separator>\n<message>`. Message order within a merged batch SHALL be arrival order.

#### Scenario: Default separator

- **WHEN** two messages are merged with default configuration
- **THEN** the merged text is the first message, a line containing `➿`, then the second message

#### Scenario: Custom separator

- **WHEN** the telegram output configuration sets `separator`
- **THEN** the configured string is used between buffered messages on its own line

### Requirement: Pending retry of failed batches

When a merged batch fails on every bot, the system SHALL keep the batch in an in-memory pending queue and retry it after `retry_timeout` seconds, repeating indefinitely until delivery succeeds. Retries SHALL use the same round-robin token selection. Undelivered batches SHALL NOT be persisted across restarts. The default `retry_timeout` is 30 seconds.

#### Scenario: Failed batch is retried

- **WHEN** a batch failed on all bots and `retry_timeout` has elapsed
- **THEN** the batch is sent again through the Bot API

#### Scenario: Pending batches are dropped on restart

- **WHEN** the system is restarted while batches are pending
- **THEN** the pending batches are gone and are not sent after restart

#### Scenario: Custom retry timeout

- **WHEN** the telegram output configuration sets `retry_timeout`
- **THEN** failed batches are retried at that interval

### Requirement: Batch ordering is not guaranteed across flushes

The system SHALL preserve message order within one merged batch, but SHALL NOT guarantee delivery order between different batches: a batch pending retry MAY be delivered after newer batches.

#### Scenario: Pending batch delivered late

- **WHEN** a batch is pending retry and a newer batch is delivered successfully
- **THEN** the pending batch is still retried, and its late delivery does not affect newer batches

### Requirement: Liveness message bypasses buffering

The startup liveness message SHALL be sent to the Bot API immediately, without waiting for a buffer flush.

#### Scenario: Liveness at startup

- **WHEN** the system starts with configured targets
- **THEN** the liveness message is requested from the Bot API during startup, not deferred to the next flush
