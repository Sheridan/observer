# Design

## Context

See proposal.md - Why. Current state: all buffering machinery lives inline in
`OutputTelegram` — per-target `_buffers`, one lock shared by the buffers and the
token cursor, a daemon dispatcher thread (`_dispatch_loop`/`_tick`), separator
merge in `_flush_target`, and the `_pending_batches` queue with deadline-based
retries (`_queue_for_retry`/`_retry_pending_batches`/`_requeue_failed_batch`).
`OutputPlugin` is deliberately thin: a `send_message` stub, a `send_immediate`
default that delegates to it, and `target_exists`/`targets` over the generic
target list. `OutputRouter` calls `send_message` from input-plugin threads and
`send_immediate` for the startup liveness message. The planned file output must
deliver synchronously; planned chat outputs will want the same buffering
telegram has.

Constraints: no user-visible behavior or configuration change; the existing
`tests/unit/test_telegram.py` suite, which exercises buffering through the
plugin, must stay green, rewired only where it reaches moved internals.

## Goals / Non-Goals

**Goals:**

- One `MessageBuffer` class owning all buffering state and the dispatcher
  thread, constructible with a delivery callable plus the three
  interval/separator values, and unit-testable without any plugin or
  configuration machinery.
- Telegram behavior preserved exactly: semantics, option names, defaults,
  thread model, per-room retry granularity, and failure reporting.
- `OutputPlugin` unchanged, so a non-buffering output (file) needs no flag or
  branch: it implements `send_message` directly.
- A written delivery contract (hook signature, failure semantics, locking
  rules) that future outputs follow.

**Non-Goals:**

- No changes to `OutputPlugin`, `OutputRouter`, the configuration schema, or
  any telegram option.
- No implementation of the file output plugin (future change).
- No persistence of buffers or pending batches (still in-memory only by design).
- No per-target flush intervals or urgency levels; this design does not
  preclude them later.
- No changes to token rotation or Bot API mechanics.

## Decisions

### 1. Composition, not a base-class template method

`MessageBuffer` is a standalone collaborator that an output owns and delegates
to. Rejected alternative: buffering in `OutputPlugin` behind a `buffered`
class flag — it would put a daemon thread, conditional option defaults, and
`send_message` branching into the base for every plugin, and the planned file
output would pay for machinery it must disable. Rejected alternative 2: leave
buffering inside telegram — planned chat outputs would copy-paste it.
Composition keeps the base thin and makes buffering explicitly opt-in per
plugin; the cost is ~10 lines of wiring per buffering output, accepted.

### 2. Module placement: `src/observer/messagebuffer.py`

The repository keeps helper modules at the package root (`threadhelper.py`,
`webhookhelper.py`, `outputrouter.py`). `output/base/` holds the plugin base
contract; `MessageBuffer` is not a plugin base. Rejected: inside the output
package, which would imply a plugin-hierarchy relationship it does not have.

### 3. Delivery contract: a callable hook with opaque destination keys

`MessageBuffer(deliver, flush_interval, retry_timeout, separator)` where
`deliver(text, target_name, previously_failed)` returns the list of undelivered
destination keys and never raises — failures are reported inside the hook
implementation, matching the existing non-fatal failure behavior.
`previously_failed` is opaque to the buffer (telegram passes room ids; a
future output could pass file paths or anything else), because the buffer must
not know destination structures. Rejected: the buffer calling a plugin method
directly (couples buffer to plugins); exception-based failure signaling
(conflicts with the non-fatal contract and forces try/except at every call
site). The buffer starts its daemon dispatcher thread in the constructor,
mirroring today's telegram behavior; `stop()` sets the event and joins with a
5-second timeout.

### 4. Options stay with the plugin; the buffer takes explicit values

`flush_interval`, `retry_timeout`, and `separator` keep their defaults in
telegram's `check_options` (the single source of the `DEFAULT_*` constants).
The buffer never reads `st.ST.options()`; the plugin passes resolved values.
This keeps the buffer testable without configuration and avoids duplicating
default constants.

### 5. Locking rules

One lock inside the buffer guards `_buffers` and `_pending_batches`. The
delivery hook is always called outside that lock (today's telegram does the
same: `_query` runs unlocked, only queueing takes the lock), so the hook may
acquire its own locks — telegram's token-cursor lock — without deadlock.
After extraction there are two locks where telegram had one shared lock; they
are never held together.

### 6. Telegram adapter `_deliver`

`rooms = previously_failed or self._rooms_for(target_name)`, then the existing
per-room, per-token attempts (`_deliver_to_room`), returning the rooms that
failed. This preserves per-room retry granularity exactly: a retry touches
only rooms that did not receive the message, so no duplicates.
`send_message` becomes "skip unknown targets, else `buffer()`";
`send_immediate` becomes "skip unknown targets, else `deliver_now()`";
`stop()` delegates to the buffer. All Bot API specifics (tokens, rotation,
`_query`, rooms, HTML parameters) stay in telegram.

### 7. Buffer API and test surface

Public methods: `buffer(msg, target_name)`, `deliver_now(text, target_name)`,
`tick()`, `stop()`, and read-only `pending_count()`. Tests assert pending
state through `pending_count()` instead of reaching into the queue list; the
existing telegram tests only ever compared counts or emptiness, so the
accessor suffices. `tick()` stays public for deterministic tests (due retries
plus flush in one pass), as `_tick` is today.

### 8. Spec moves: new `output-buffering` capability

The four buffering requirements move to the new capability with bot-specific
phrases removed ("fails on every bot" becomes "not fully delivered"; the retry
rotation detail stays in telegram's unchanged "Per-bot retry on failure"). The
liveness-bypass requirement is removed from telegram: its mechanism becomes
"Immediate delivery bypasses buffering" in `output-buffering`, and startup
liveness delivery is already required by `output-routing`. A new "Delivery
failures are reported and non-fatal" requirement pins the generic failure
contract, including that retries target only undelivered destinations.
"Message delivery to rooms" is MODIFIED only to reference the buffering
capability instead of restating buffer mechanics. Rejected: keeping the
requirements in `output-telegram` until a second consumer exists — the
machinery is already shared infrastructure in code, and a later extraction
would be a pure spec-shuffle change.

## Risks / Trade-offs

- [Wiring boilerplate repeats for every future buffering output] → ~10 lines
  each; if a third chat output appears, a shared base or mixin can be
  extracted then without spec changes.
- [Buffer starts a thread in the constructor — hidden lifecycle] → same as
  today's telegram; `stop()` exists and is documented; production shutdown is
  process exit (daemon thread), unchanged.
- [Two locks instead of one] → never held together; the hook runs outside the
  buffer lock, so the cursor lock is the only one held during I/O. Contract
  documented here and in module docstrings.
- [Telegram tests reach moved internals during migration] → rewired to the
  public buffer API (`tick()`, `pending_count()`); assertion substance
  unchanged, so a red suite still means a behavior change.
- [Spec requirement ownership moves between capabilities] → REMOVED entries
  carry Reason/Migration; `openspec validate` runs before implementation.

## Migration Plan

Single deployable change; no configuration migration and no user-visible
change — telegram semantics, options, and defaults are identical. Rollback is
redeploying the previous build; there is no state to unwind (buffers and
pending batches are in-memory only). `doc/telegram-output.md`, `config.yaml`
comments, and examples stay accurate as-is because no option or behavior
changes.

## Open Questions

- None blocking. Whether a future second buffering output justifies extracting
  a shared base/mixin, and whether per-target flush intervals are ever needed,
  can be decided later without touching this design or the specs.