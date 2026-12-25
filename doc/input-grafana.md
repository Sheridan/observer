# Grafana input

The grafana input receives Grafana alert notifications over an HTTP
webhook, derives one event per alert in the payload, and routes them to
the configured output targets. Configuration keys and defaults are
documented in [configuration.md](configuration.md).

## Webhook endpoint

Alert notifications are accepted as HTTP POST requests at the path
`/grafana/`, on the interface and port given in `input.grafana.listen`.
Both default independently: without `listen.interface` or `listen.port`,
the webhook listens on all interfaces (`0.0.0.0`) port `3214`. A full
configuration showing the listener — bound to loopback (`::1`) on port
`3214` — alongside a set of journald rules lives in
[`examples/journald-rules/`](../examples/journald-rules/).

## One event per alert in the payload

The webhook expects a Grafana unified-alerting JSON payload with an
`alerts` array. Exactly one event is created per entry of that array,
regardless of the entry's `status`: a POST carrying two alerts produces
two events, and an alert whose `status` is `resolved` produces an event
delivered like any other alert.

Each event inherits the payload's group fields: every top-level field of
the received payload except the `alerts` array itself, overridden by the
fields of the alert the event represents. When the payload and the alert
both define `status`, the alert's `status` takes precedence — with a
payload-level `status` of `firing` and a second alert `resolved`, the
first alert's event carries `firing` and the second carries `resolved`.
No event ever carries an `alerts` field.

## Rule name and message

The event's rule name is derived from the alert's `labels.alertname` by
lowercasing it and replacing runs of non-alphanumeric characters with
underscores: an alert named "High CPU > 90%" gets the rule name
`high_cpu_90_`. The rule name selects the template
(see [templates.md](templates.md)).

The event's full message is `"[alertname] text"`, where text is the
alert's `annotations.summary` when it is present and non-empty, and its
`annotations.description` otherwise: an alert named "High CPU > 90%"
with summary "cpu is high" produces "[High CPU > 90%] cpu is high", and
an alert whose annotations carry only the description "disk is filling
up" produces "[alertname] disk is filling up" with its own alertname.

## Malformed payloads are rejected

A request is answered with HTTP 400 and the rejection is logged, without
creating any event, when:

- the body is not valid JSON (or not a JSON object);
- the object has no non-empty `alerts` array;
- any entry of `alerts` lacks `labels.alertname`.

## Routing

Each derived event is routed to the output targets listed in
`input.grafana.outputs` — named targets defined by the output plugins
(see the routing section of [output-telegram.md](output-telegram.md)).
