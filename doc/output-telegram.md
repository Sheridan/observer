# Telegram output

The telegram output delivers formatted messages to Telegram chats through the
Bot API. Each event rendered for a target is sent to every chat room listed on
that target with HTML parse mode enabled and link previews disabled.

## Routing

Events reach outputs through named targets:

- **Named target addressing.** The telegram output defines its named
  targets in `output.telegram.targets`; inputs address delivery targets by
  those names in their `outputs` lists, and an event lists the targets it
  should be delivered to. Before each delivery the event is marked with
  the receiving output plugin's name, so template selection can depend on
  both the plugin and the event's rule name (see
  [templates.md](templates.md)).
- **Unknown targets are silently ignored.** When an event lists a target
  name that no configured output plugin defines, the event is not delivered
  to it and no error is reported — processing continues.
- **Startup liveness message.** On startup the system sends a liveness
  message identifying the host to every target of every configured output
  plugin. It is the only delivery that bypasses buffering (see below).

The output plugin itself is instantiated for each recognized plugin section
present in the configuration (currently `telegram`); the system stops with
a report when no output plugin is configured.

## Configuration options

The output is configured in the `output.telegram` section of the config file:

- `token` — a single bot token. Stays valid as a one-entry token list.
- `tokens` — a list of bot tokens; Bot API calls rotate over them round-robin.
  When both `token` and `tokens` are set, `tokens` wins. At least one of the
  two is required: the output refuses to start without any token. The
  [`examples/journald-rules/`](../examples/journald-rules/) config
  demonstrates the pool: two placeholder tokens rotating over one target.
- `targets` — the list of named targets this output serves. Each target has a
  `name` (what inputs address in their `outputs` lists) and
  `destination.rooms`, the chat rooms that receive the target's messages.
- `flush_interval` — seconds between buffer flushes (default 40). Messages
  arriving within one interval are merged into a single message.
- `retry_timeout` — seconds a batch that failed on every bot waits before its
  next retry (default 30). Retries continue indefinitely until delivery
  succeeds.
- `separator` — the separator line placed between the messages merged into one
  batch (default `➿`).
- `api_url` — Bot API base address (default `https://api.telegram.org`); point
  it at a self-hosted Bot API proxy to change the endpoint.
- `preferred_protocol` — the address family outbound API connections dial
  first (default `ipv6`): the A and AAAA records of the API host are
  resolved together, the preferred family is attempted first, and the
  other family is the fallback when the preferred attempt fails. Every
  failed connection attempt is reported to the operational log with its
  address, family, and reason. Accepted values are `ipv6` and `ipv4`; a
  configuration that still defines the removed `ipv4` option refuses
  startup with an error pointing at `preferred_protocol`. With a proxy
  enabled, the proxy determines the target addressing.

## Delivery semantics

Delivery is asynchronous: the telegram output never blocks input threads on
Telegram, and a message is not sent the moment it arrives.

- **Batching latency.** Rendered messages accumulate in a per-target buffer
  and are flushed every `flush_interval` seconds as one merged message, sent
  once per room. A message is delivered no sooner than the next flush — with
  the default settings, up to 40 seconds after it arrives. This applies to
  single-token configurations too: the startup liveness message is the only
  delivery that stays immediate.
- **Merged batches.** The messages of one flush are joined in arrival order
  with the separator on its own line (`<message>` newline `<separator>`
  newline `<message>`). Order within a merged batch is preserved; incoming
  messages are not trimmed, so a message ending with a newline leaves a blank
  line around the separator.
- **Multi-bot rotation.** Every Bot API call goes through the next token in
  the configured list. The rotation cursor lives only in memory: after a
  restart, rotation starts again from the first token.
- **Per-bot retry.** When a call fails — a transport error or a non-200
  status — the same request is retried through the next token, trying each
  token exactly once per delivery attempt.
- **Pending retry.** A batch that fails on every bot is kept in an in-memory
  pending queue and retried after `retry_timeout` seconds, indefinitely and in
  oldest-first order, using the same rotation. Undelivered batches are not
  persisted: a restart drops them.
- **Batch order is not guaranteed.** Order between different batches is not
  guaranteed: a batch pending retry may be delivered after newer batches that
  arrived later.
- **Failures are non-fatal.** Failed calls are reported with their status or
  exception text; a failing Bot API never stops the system or other
  deliveries.

## Example

A complete, self-contained example lives in `examples/basic/` (config,
templates, and storage). Its configuration:

```yaml
---
  debug: no

  # Route outbound requests through a proxy: set `enabled` to yes and fill in
  # real credentials. A proxy section without an `enabled` key counts as enabled.
  proxy:
    enabled: no
    host: 11.12.13.14
    port: 1080
    type: socks5
    user: username
    pass: p!a$$w0rd

  session_storage:
    storage_folder: ./storage

  formatter:
    templates_path: ./templates

  output:
    telegram:
      # Bot token(s) for the Telegram API. A single `token` stays valid as a
      # one-entry list; use `tokens` to rotate Bot API calls over several bots:
      # tokens:
      #   - 'AAAAA:BBBBB'
      #   - 'CCCCC:DDDDD'
      # Seconds between flushes of the per-target message buffer (default 40);
      # messages arriving within one interval are merged into a single message
      # separated by `separator` lines. Delivery is never instant: a message
      # arrives no sooner than the next flush.
      # flush_interval: 40
      # Seconds a batch that failed on every bot waits before its next retry
      # (default 30); retries continue indefinitely until delivery succeeds.
      # Undelivered batches live in memory only and are lost on restart.
      # retry_timeout: 30
      # Separator line placed between the messages merged into one batch.
      # separator: '➿'
      token: 'AAAAA:BBBBB'
      targets:
      - name: Observers
        destination:
          rooms:
          - '-12345677890'

  input:
    grafana:
      listen:
        interface: 0.0.0.0
        port: 3214
      outputs:
      - Observers

    journald:
      rules:
      - name: new_session
        match:
          positive: '^.*Started Session (?P<session_id>.+?) of user (?P<user>.+?)\.$'
          negative: ''
        outputs:
        - Observers
      - name: interface_status
        match:
          positive: '^.*kernel: .+? enp5s0: (?P<event>.+?)$'
          negative: ''
        outputs:
        - Observers

    logfile:
      rules:
      - name: test
        identifier: sometest
        match:
          positive: '^.*test (?P<one>.+?) (?P<two>.+?) test.*$'
          negative: 'foo'
        path: /var/log/test.log
        outputs:
        - Observers
```