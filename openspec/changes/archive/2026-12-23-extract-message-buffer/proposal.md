# Proposal

## Why

The asynchronous message buffering machinery — per-target buffers, the dispatcher
thread, separator-joined flushes, and the pending retry queue — is generic output
delivery behavior, but it is implemented inside `OutputTelegram` and cannot be
reused. The project plans a file output (synchronous writes, no buffering) and
additional chat outputs (which want buffering). Extracting the machinery now as a
composable `MessageBuffer` class gives future chat outputs one tested implementation,
keeps the `OutputPlugin` base class thin, and lets non-buffering outputs opt out
naturally — without buffering flags or branching in the base class.

## What Changes

- Extract a new `MessageBuffer` class from `OutputTelegram`, owning: per-target
  message buffers, the dispatcher daemon thread, periodic flushes that merge buffered
  messages with the configured separator, the in-memory pending retry queue with
  deadline-based retries, and the immediate delivery path.
- `OutputTelegram` owns a `MessageBuffer` and delegates `send_message`,
  `send_immediate`, and `stop` to it. It keeps all Bot API specifics (token
  rotation, rooms, `_query`, per-bot retry) and implements the delivery hook
  contract: `deliver(text, target_name, previously_failed)` returns the list of
  undelivered destination keys and never raises.
- The `OutputPlugin` base class is unchanged. A future file output will subclass it
  directly and deliver synchronously in `send_message`; no buffering flag is
  introduced.
- Spec-level: four buffering requirements move wholesale from `output-telegram` to
  the new `output-buffering` capability (async per-target buffering, merged batches
  with separator, pending retry of failed batches, batch ordering). The
  "Liveness message bypasses buffering" requirement is removed from
  `output-telegram`: its mechanism becomes a generic requirement in
  `output-buffering`, and startup liveness delivery is already required by
  `output-routing`. A new generic requirement formalizes the delivery hook failure
  protocol: a hook reports failures and never raises; a failed delivery does not
  stop the system. "Message delivery to rooms" keeps its Bot API requirements, with
  its asynchronous wording referencing the buffering capability instead of
  restating it.
- No user-visible behavior or configuration change: telegram delivery semantics,
  options (`flush_interval`, `retry_timeout`, `separator`), and defaults stay
  exactly as they are.

## Capabilities

### New Capabilities
- `output-buffering`: Asynchronous message buffering mechanics for output plugins:
  per-target buffering, periodic flushes merging buffered messages with a
  configurable separator, an in-memory pending retry queue for batches that failed
  delivery, batch ordering guarantees, immediate delivery bypassing the buffer, and
  the delivery hook failure protocol.

### Modified Capabilities
- `output-telegram`: Remove the four buffering requirements and the liveness-bypass
  requirement that move to `output-buffering`/`output-routing` coverage; adjust the
  "Message delivery to rooms" wording so buffering is referenced, not restated. All
  Bot API-specific requirements (tokens, rotation, per-bot retry, api_url, ipv4,
  HTML rendering, non-fatal failures) stay unchanged.

## Impact

- Code: `src/observer/output/telegram.py` (delegation to the buffer); a new module
  for `MessageBuffer` (placement decided in design.md; candidate:
  `src/observer/messagebuffer.py` alongside `threadhelper.py` and
  `webhookhelper.py`).
- Tests: new `tests/unit/test_messagebuffer.py` exercising buffering with a fake
  delivery hook; `tests/unit/test_telegram.py` rewired to the buffer API with
  assertions unchanged in substance.
- Specs: new `openspec/specs/output-buffering/spec.md`; delta for
  `openspec/specs/output-telegram/spec.md`.
- Docs and configuration: none required — options stay under `output.telegram` and
  `doc/telegram-output.md` remains accurate.
- Future changes: the file output plugin and additional chat outputs build on
  `MessageBuffer` and the unchanged `OutputPlugin` contract.