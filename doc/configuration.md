# Configuration reference

Observer reads a single YAML configuration file, given as the first
command-line argument, and loads it once per run:

```bash
PYTHONPATH=src python -m observer config.yaml
```

The file has four top-level areas: global options (`debug`, `proxy`),
shared services (`session_storage`, `formatter`), outputs (`output.*`),
and inputs (`input.*`). This document is the single source of truth for
every configuration key: its type, default value, and semantics. The
behavior of each area is described in the feature docs linked from each
section and mapped in [doc/index.md](index.md).

Startup validation: observer refuses to start when the configuration
defines no input plugins or no output plugins, reporting the missing area
and stopping without serving.

The complete worked example lives in
[`examples/basic/example_config.yaml`](../examples/basic/example_config.yaml)
with its templates and storage; per-section snippets below link to it. The
rule cookbooks [`examples/journald-rules/`](../examples/journald-rules/)
and [`examples/logfile-rules/`](../examples/logfile-rules/) hold
ready-to-paste rule sets for the journald and logfile inputs, every rule
paired with its message template.

## Section overview

| Section             | Required | Purpose                                        |
|---------------------|----------|------------------------------------------------|
| `debug`             | no       | verbose diagnostic output                      |
| `proxy`             | no       | outbound HTTP(S) traffic through a proxy       |
| `session_storage`   | yes      | durable per-plugin state folder                |
| `formatter`         | yes      | Jinja2 template root                           |
| `output.telegram`   | yes*     | Telegram chat delivery                         |
| `input.grafana`     | no       | Grafana alert webhook                          |
| `input.journald`    | no       | systemd journal tailing                        |
| `input.logfile`     | no       | plain logfile watching                         |

\* At least one `output.*` plugin is required; `telegram` is the only one
currently implemented. At least one `input.*` plugin is required too.

## `debug`

```yaml
debug: no
```

- Type: boolean (any YAML truthy value).
- Default: `false` when the key is omitted.
- Semantics: when truthy, observer prints verbose diagnostic information
  during processing — incoming payloads, match results, proxy settings,
  API responses.

## `proxy`

Optional. Routes outbound HTTP and HTTPS requests (currently the Telegram
Bot API calls) through a proxy. The settings are assembled once and reused
for subsequent requests.

```yaml
proxy:
  enabled: no
  host: 11.12.13.14
  port: 1080
  type: socks5
  user: username
  pass: p!a$$w0rd
```

- `enabled` — boolean. When the whole `proxy` section is omitted, the
  proxy is disabled. A present `proxy` section **without** an `enabled` key
  counts as **enabled**.
- `host` — string. Proxy hostname or address.
- `port` — integer. Proxy port.
- `type` — string. Proxy scheme used to build the URL (`socks5`, `http`,
  …).
- `user`, `pass` — strings, both optional. When `user` is present, both
  are percent-encoded into the proxy URL as
  `type://user:pass@host:port`; without them the URL is `type://host:port`.

## `session_storage`

Required. Durable per-plugin state kept in YAML files under a configured
folder — used, for example, to remember logfile read positions across
restarts.

```yaml
session_storage:
  storage_folder: ./storage
```

- `storage_folder` — string path. Each plugin persists its state in a
  dedicated file `<storage_folder>/<plugin_type>_<plugin_name>.yaml`
  (for example `input_logfile.yaml`). A missing file loads as empty state;
  storing overwrites the file.

## `formatter`

Required. Root folder of the Jinja2 templates used to render events into
delivery text.

```yaml
formatter:
  templates_path: ./templates
```

- `templates_path` — string path. Template names are resolved through the
  fallback chain described in [templates.md](templates.md).

## `output.telegram`

Telegram chat delivery; see [output-telegram.md](output-telegram.md) for
delivery semantics and routing.

```yaml
output:
  telegram:
    token: 'AAAAA:BBBBB'
    targets:
    - name: Observers
      destination:
        rooms:
        - '-12345677890'
```

- `token` — string. A single bot token; stays valid as a one-entry token
  list.
- `tokens` — list of strings. Bot API calls rotate over the list
  round-robin. When both `token` and `tokens` are set, `tokens` wins. At
  least one of the two is required: the output refuses to start without
  any token.
- `targets` — list of mappings, required. Each target defines:
  - `name` — string. What inputs address in their `outputs` lists.
  - `destination.rooms` — list of chat ids that receive the target's
    messages.
- `flush_interval` — integer, seconds (default `40`). Seconds between
  flushes of the per-target message buffer; messages arriving within one
  interval are merged into a single message.
- `retry_timeout` — integer, seconds (default `30`). Seconds a batch that
  failed on every bot waits before its next retry; retries continue
  indefinitely until delivery succeeds.
- `separator` — string (default `➿`). The separator line placed between
  the messages merged into one batch.
- `api_url` — string (default `https://api.telegram.org`). Bot API base
  address; point it at a self-hosted Bot API proxy to change the endpoint.
  The standard `/bot<token>/<method>` path is appended.
- `preferred_protocol` — string, `ipv6` or `ipv4` (default `ipv6`). The
  address family outbound Bot API connections dial first: the A and AAAA
  records of the API host are resolved together, the preferred family is
  attempted first, and the other family is the fallback when the preferred
  attempt fails to connect. A value other than `ipv6`/`ipv4` refuses
  startup, and so does a configuration that still defines the removed
  `ipv4` option — the error points at `preferred_protocol`. With a proxy
  enabled, the proxy determines the target addressing; this option does
  not alter the proxied connection.

## `input.grafana`

Grafana alert webhook; see [input-grafana.md](input-grafana.md).

```yaml
input:
  grafana:
    listen:
      interface: 0.0.0.0
      port: 3214
    outputs:
    - Observers
```

- `listen.interface` — string (default `0.0.0.0`). The whole `listen`
  section is optional; each key defaults independently.
- `listen.port` — integer (default `3214`).
- `outputs` — list of output target names each derived event is delivered
  to.

## `input.journald`

Systemd journal tailing; see [input-journald.md](input-journald.md).

```yaml
input:
  journald:
    rules:
    - name: new_session
      match:
        positive: '^.*Started Session (?P<session_id>.+?) of user (?P<user>.+?)\.$'
        negative: ''
      outputs:
      - Observers
```

- `rules` — list of match rules, required. Rule keys:
  - `name` — string. Identifies the rule; templates are selected by it
    (see [templates.md](templates.md)).
  - `match.positive` — string. Regular expression, required.
  - `match.negative` — string, optional. An empty or missing negative
    pattern counts as absent.
  - `outputs` — list of output target names.

  Match semantics are described in [rule-matching.md](rule-matching.md).

## `input.logfile`

Plain logfile watching; see [input-logfile.md](input-logfile.md).

```yaml
input:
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

- `rules` — list of match rules, required. In addition to the rule keys
  of `input.journald` above, each rule defines:
  - `identifier` — string, optional. Carried by events the rule matches;
    events of a rule without an identifier carry `unset`.
  - `path` — string. The file watched by this rule.

## Complete example

A complete, self-contained worked example lives in
[`examples/basic/`](../examples/basic/) — config, templates, and storage
with placeholder values only:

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

Further self-contained examples:
[`examples/journald-rules/`](../examples/journald-rules/) (33 journald
rules — interface state, sshd, systemd services, OOM kills, storage
errors, sessions, dhcpd, fail2ban, pppd, certbot, provider watchdog) and
[`examples/logfile-rules/`](../examples/logfile-rules/) (9 logfile rules —
Gentoo emerge logs and model-server liveness markers), each pairing every
rule with its message template under `templates/telegram/`.
