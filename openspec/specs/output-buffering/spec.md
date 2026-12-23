# output-buffering Specification

## Purpose

Asynchronous message buffering mechanics for output plugins: per-target buffering with periodic merged flushes, deadline-based retry of failed batches, immediate delivery that bypasses the buffer, and a failure contract that keeps delivery failures non-fatal.

## Requirements

### Requirement: Asynchronous per-target message buffering

An output that buffers messages SHALL accumulate rendered messages per target and flush each non-empty buffer every `flush_interval` seconds, joining the buffered messages into one merged message. Messages SHALL NOT be delivered immediately upon arrival; a message SHALL be delivered no sooner than the next flush. The default `flush_interval` is 40 seconds.

#### Scenario: Messages wait for flush

- **WHEN** a message arrives for a target whose buffer has not been flushed
- **THEN** the message is held in the buffer and no delivery is attempted for it

#### Scenario: Flush sends one merged message

- **WHEN** the flush interval elapses and the buffer holds three messages
- **THEN** a single delivery is made whose content contains all three messages

#### Scenario: Custom flush interval

- **WHEN** the output configuration sets `flush_interval`
- **THEN** buffers are flushed at that interval

### Requirement: Merged batches with configurable separator

An output that buffers messages SHALL join the buffered messages of one flush into a single message separated by the configured separator string, default `➿`. The separator SHALL occupy its own line: messages are joined as `<message>\n<separator>\n<message>`. Message order within a merged batch SHALL be arrival order.

#### Scenario: Default separator

- **WHEN** two messages are merged with default configuration
- **THEN** the merged text is the first message, a line containing `➿`, then the second message

#### Scenario: Custom separator

- **WHEN** the output configuration sets `separator`
- **THEN** the configured string is used between buffered messages on its own line

### Requirement: Pending retry of failed batches

When a merged batch is not fully delivered, the system SHALL keep its undelivered destinations in an in-memory pending queue and retry them after `retry_timeout` seconds, repeating indefinitely until delivery succeeds. Undelivered batches SHALL NOT be persisted across restarts. The default `retry_timeout` is 30 seconds.

#### Scenario: Failed batch is retried

- **WHEN** a batch has undelivered destinations and `retry_timeout` has elapsed
- **THEN** the batch is delivered again to its undelivered destinations

#### Scenario: Pending batches are dropped on restart

- **WHEN** the system is restarted while batches are pending
- **THEN** the pending batches are gone and are not sent after restart

#### Scenario: Custom retry timeout

- **WHEN** the output configuration sets `retry_timeout`
- **THEN** failed batches are retried at that interval

### Requirement: Batch ordering is not guaranteed across flushes

An output that buffers messages SHALL preserve message order within one merged batch, but SHALL NOT guarantee delivery order between different batches: a batch pending retry MAY be delivered after newer batches.

#### Scenario: Pending batch delivered late

- **WHEN** a batch is pending retry and a newer batch is delivered successfully
- **THEN** the pending batch is still retried, and its late delivery does not affect newer batches

### Requirement: Immediate delivery bypasses buffering

Messages delivered through the immediate delivery path SHALL be sent without waiting for a buffer flush and SHALL NOT enter the buffer. A failed immediate delivery SHALL enter the pending queue for retry.

#### Scenario: Immediate delivery is not buffered

- **WHEN** a message is delivered through the immediate path
- **THEN** it is delivered right away, without waiting for a flush and without entering the buffer

#### Scenario: Failed immediate delivery enters pending retry

- **WHEN** an immediate delivery fails on every destination
- **THEN** the message is kept in the pending queue and retried after `retry_timeout` seconds

### Requirement: Delivery failures are reported and non-fatal

When delivery of a message fails, the system SHALL report the failure and continue: a failed delivery SHALL NOT stop the system, the buffering of other messages, or delivery to other destinations. A failed batch SHALL be kept for retry with only its undelivered destinations.

#### Scenario: Failure is reported and processing continues

- **WHEN** delivery of a message fails
- **THEN** the failure is reported and the system keeps running, continuing to buffer and deliver other messages

#### Scenario: Only undelivered destinations are retried

- **WHEN** a batch is delivered to some destinations and fails for others
- **THEN** the pending retry targets only the destinations that failed, and delivered destinations receive the message no further times