# Spec Delta

## MODIFIED Requirements

### Requirement: Message delivery to rooms

The system SHALL deliver each merged batch to every chat room configured on the addressed target, by calling the Telegram Bot API `sendMessage` method once per room per flush. Delivery is asynchronous: rendered messages accumulate in a per-target buffer and reach the Bot API only when the buffer is flushed, as required by the `output-buffering` capability.

#### Scenario: Target with multiple rooms

- **WHEN** a merged batch is flushed for a telegram target whose configuration lists two rooms
- **THEN** the Bot API `sendMessage` is called once per room with the same merged content

#### Scenario: Empty buffer is not sent

- **WHEN** the flush interval elapses and a target's buffer holds no messages
- **THEN** no Bot API request is made for that target

## REMOVED Requirements

### Requirement: Asynchronous per-target message buffering
**Reason**: Moved to the `output-buffering` capability, which now owns the generic per-target buffering behavior that the telegram output consumes; telegram delivery behavior is unchanged.
**Migration**: None — `flush_interval` and its default, buffering semantics, and configuration are unchanged; the requirement now lives in `output-buffering`.

### Requirement: Merged batches with configurable separator
**Reason**: Moved to the `output-buffering` capability as generic merge behavior; the telegram separator option and default are unchanged.
**Migration**: None — merge semantics and the `separator` option are unchanged; the requirement now lives in `output-buffering`.

### Requirement: Pending retry of failed batches
**Reason**: Moved to the `output-buffering` capability as generic retry behavior; the telegram-specific detail that retries reuse token rotation remains covered by the unchanged "Per-bot retry on failure" requirement.
**Migration**: None — `retry_timeout` and its default, pending queue semantics, and configuration are unchanged; the requirement now lives in `output-buffering`.

### Requirement: Batch ordering is not guaranteed across flushes
**Reason**: Moved to the `output-buffering` capability as generic ordering behavior.
**Migration**: None — ordering guarantees are unchanged; the requirement now lives in `output-buffering`.

### Requirement: Liveness message bypasses buffering
**Reason**: The bypass mechanism is now a generic requirement in `output-buffering` ("Immediate delivery bypasses buffering"), and startup liveness delivery to every target is already required by `output-routing` ("Startup liveness notification").
**Migration**: None — the startup liveness message is still delivered immediately without waiting for a flush.