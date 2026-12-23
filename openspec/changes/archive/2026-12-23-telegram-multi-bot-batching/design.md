# Design

## Context

See proposal.md - Why. Current state: `OutputTelegram` sends synchronously —
each `sendMessage` call performs one blocking HTTP POST per room with a single
token from `self._options['token']`. `OutputRouter` calls `send_message` from
input-plugin threads; the process already runs inputs as background threads
(`threadhelper.py`), and `send_alive` posts at startup. Delivery failures are
printed and swallowed. The Bot API base URL, IPv4 forcing, proxy support, and
HTML parse mode are already in place and stay unchanged.

## Goals / Non-Goals

**Goals:**

- One background sender per telegram output plugin owning all Bot API calls,
  so buffers, rotation, and retries are consistent and no input thread ever
  blocks on Telegram.
- In-memory only state: buffers, rotation cursor, and pending batches are lost
  on restart by design.

**Non-Goals:**

- No persistence (disk/DB) of undelivered messages.
- No per-bot rate tracking, adaptive throttling, or honoring `retry_after`
  from 429 responses — rotation over bots plus fixed `retry_timeout` covers it.
- No per-target bot assignment; rotation is global across all tokens.
- No changes to targeting, formatting, routing, or `api_url`/`ipv4` behavior.

## Decisions

### Single dispatcher thread inside OutputTelegram

A `threading.Thread` (daemon) started by the plugin runs a tick loop:

```
loop:
  sleep(flush_interval)
  1. retry pending batches whose deadline (failed_at + retry_timeout) passed
  2. flush non-empty per-target buffers: merge, try bots, deliver or requeue
```

Why one thread and not `threading.Timer` per flush or a queue of send jobs:
Bot API calls are blocking HTTP; serializing them in one thread makes rotation
deterministic, removes lock contention around tokens, and matches the
project's existing thread style. Trade-off: a slow tick (several rooms × bot
attempts) delays the next flush; accepted, since flush latency is already
bounded by `flush_interval` and failures are rare.

Liveness (`send_alive`) bypasses the buffer and sends immediately on the
calling thread through the same bot-rotation path; on total failure it enters
the pending queue like any batch.

### Buffer keyed by target name

`self._buffers: {target_name: [rendered_message, ...]}` guarded by a lock.
Merging is `separator.join` — precisely `\n<separator>\n` between messages,
no trimming or newline normalization of incoming messages (a message ending
with `\n` yields a blank line around the separator; documented, not fixed).
The separator and intervals are read from options once at startup with
defaults `➿`, `40`, `30`.

### Token rotation as an index over the token list

`self._tokens` normalized at startup: `tokens` if present, else `[token]`;
at least one is required (missing both fails startup like the current
`KeyError`-equivalent does, but with a clear message). A plain integer cursor
advances per Bot API call, only touched by the dispatcher thread — no lock
needed; liveness calls also go through the dispatcher's helper. Cursor starts
at 0 after every restart; nothing is persisted.

### Retry as timestamps, not sleep

Failed batches are stored as `(batch, deadline)` where
`deadline = now + retry_timeout`. Ticks retry any batch whose deadline has
passed; batches stay in list order (oldest first). No thread sleeps on
failure, so a long outage costs nothing beyond periodic no-op ticks. Each
retry attempt again walks the rotation, each token exactly once.

### Async boundary at the plugin, router unchanged in shape

`OutputTelegram.send_message` becomes "enqueue into the target's buffer and
return"; `OutputRouter` keeps calling it as today, so routing/formatting code
does not change. The `target_exists`/`targets` contract stays.

## Risks / Trade-offs

- [Up to `flush_interval` delivery latency, even for urgent events] → default
  40 s was chosen by the user; `flush_interval` is configurable, and alerts
  that need instant delivery can be addressed to a target flushed more often
  in a future change.
- [Unbounded memory growth during a long Telegram outage] → batches are small
  rendered strings; accepted as the documented cost of "retry forever". A cap
  can be added later without spec change if it ever matters.
- [Dispatcher tick delay under failure cascades (N tokens × rooms × batches
  per tick)] → each attempt is one HTTP POST; worst case is bounded and rare;
  liveness bypass keeps startup observable.
- [Two flush cycles with the same stale separator rendering across HTML
  templates] → separator is plain text, HTML-safe by configuration contract;
  users configuring markup in `separator` own the result.
- [Message loss on restart] → explicit non-goal, user-confirmed.

## Migration Plan

Single deployable change; no data migration. Existing configs with `token:`
keep working unchanged (single-entry list) but gain batching latency.
Rollback is redeploying the previous build; no state to unwind.
Update `config.yaml` comments, `examples/basic/example_config.yaml`, and doc
with the new options.

## Open Questions

- None blocking. Whether a future change needs per-rule flush intervals or a
  staleness cap for pending batches can be decided later without touching
  this design.