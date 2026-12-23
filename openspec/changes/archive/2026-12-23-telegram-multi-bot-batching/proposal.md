# Proposal

## Why

A single Telegram bot has strict rate limits, and a burst of events produces
one API call per message per room, which is both wasteful and fragile: when
the bot is throttled or unreachable, deliveries simply fail and are dropped.
Rotating over several bots spreads the load, and buffering messages into
periodic batches cuts the number of API calls dramatically.

## What Changes

- The telegram output accepts **multiple bot tokens** (`tokens:` list; the
  existing single `token:` stays valid as a one-entry list). Each outgoing
  Bot API call is sent through the next token in a round-robin; the rotation
  cursor lives only in memory and is not persisted across restarts.
- On a failed call (transport error or non-200), the **next bot is tried**,
  each bot exactly once per delivery attempt.
- Delivery becomes **asynchronous**: messages are accumulated in a per-target
  buffer and flushed every `flush_interval` seconds (default 40) as **one
  merged message**, with messages joined by a configurable separator on its
  own line (default `➿`).
- When a merged batch fails on **all** bots, it is kept in an in-memory
  pending queue and retried after `retry_timeout` seconds (default 30),
  indefinitely. Undelivered batches are not persisted across restarts.
- The startup liveness message is sent immediately, bypassing the buffer.
- Ordering between different batches is not guaranteed (a failed batch may be
  delivered after newer batches); order within a merged batch is preserved.
- Failure handling stays non-fatal: exhausted deliveries are reported and the
  system keeps running.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `output-telegram`: message delivery is redefined around multi-bot
  round-robin, per-bot retry, asynchronous per-target buffering with periodic
  merged flushes, and pending-queue retry for failed batches. The existing
  requirements about rooms, HTML rendering, IPv4, non-fatal failures, and
  `api_url` keep their behavior, re-expressed against the new delivery model.

## Impact

- `src/observer/output/telegram.py`: bot rotation, buffer/flush timer,
  pending-queue retry, merged-message assembly.
- `src/observer/outputrouter.py`: delivery becomes enqueue-based; liveness
  message stays immediate.
- Configuration: new telegram options `tokens`, `flush_interval`,
  `retry_timeout`, `separator`; `config.yaml`, `examples/`, and docs updated.
- Tests: unit tests for rotation, batching, and retry; integration test stub
  gains multiple bots and observable flush timing.
- Behavioral change for existing single-token configurations: messages are
  now delayed by up to `flush_interval` seconds and merged (BREAKING only in
  latency semantics, not in configuration compatibility).