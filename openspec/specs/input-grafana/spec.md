# input-grafana Specification

## Purpose

Reception of Grafana alert notifications over an HTTP webhook: listening on a configured interface, deriving events from alert payloads, and routing them to configured outputs.

## Requirements

### Requirement: Webhook endpoint

The system SHALL accept Grafana alert notifications as HTTP POST requests at the path `/grafana/`, on the interface and port given in the input configuration, defaulting to all interfaces (`0.0.0.0`) and port `3214`.

#### Scenario: Alert posted to the webhook

- **WHEN** a POST request with an alert JSON body arrives at `/grafana/`
- **THEN** the alert is processed as an event

#### Scenario: Listen defaults

- **WHEN** the grafana input is configured without `listen.interface` or `listen.port`
- **THEN** the webhook listens on all interfaces, port 3214

### Requirement: Event derived from alert payload

The system SHALL derive each event's rule name from the alert's `labels.alertname` by lowercasing it and replacing runs of non-alphanumeric characters with underscores, and SHALL set the event's full message to "[alertname] text", where text is the alert's `annotations.summary` when it is present and non-empty, and its `annotations.description` otherwise.

#### Scenario: Alert with rule name

- **WHEN** an alert with `labels.alertname` "High CPU > 90%" and `annotations.summary` "cpu is high" is received
- **THEN** the event's rule name is "high_cpu_90_" and its full message is "[High CPU > 90%] cpu is high"

#### Scenario: Alert without summary falls back to description

- **GIVEN** an alert whose annotations carry `description` "disk is filling up" but no `summary`
- **WHEN** the alert is received
- **THEN** the event's full message is "[alertname] disk is filling up"

### Requirement: One event per alert in the payload

The system SHALL create exactly one event per entry of the payload's `alerts` array, regardless of that entry's `status`.

#### Scenario: Grouped payload fans out into events

- **WHEN** a POST carrying two alerts in its `alerts` array is received
- **THEN** two events are created, one per alert

#### Scenario: Resolved alert produces an event

- **WHEN** an alert whose `status` is `resolved` is received
- **THEN** an event is created for it and delivered like any other alert

### Requirement: Alert events inherit the payload's group fields

Each event SHALL carry every top-level field of the received payload except the `alerts` array itself, overridden by the fields of the alert the event represents; when the payload and the alert both define `status`, the alert's `status` takes precedence.

#### Scenario: Group context on every event

- **GIVEN** a payload whose top level carries `commonLabels` {team: blue} and two alerts
- **WHEN** the payload is received
- **THEN** each of the two events carries `commonLabels` {team: blue}

#### Scenario: Alert status overrides group status

- **GIVEN** a payload whose top-level `status` is `firing` and whose second alert has `status` `resolved`
- **WHEN** the payload is received
- **THEN** the first alert's event carries `status` `firing` and the second alert's event carries `status` `resolved`

#### Scenario: Events do not carry the alerts array

- **WHEN** a payload is received
- **THEN** no event carries an `alerts` field

### Requirement: Malformed payloads are rejected

The system SHALL answer a request with HTTP 400 and log the rejection, without creating any event, when the body is not a valid JSON object, when the object has no non-empty `alerts` array, or when any entry of `alerts` lacks `labels.alertname`.

#### Scenario: Invalid JSON body

- **WHEN** a POST with a body that is not valid JSON arrives
- **THEN** the request is answered with HTTP 400 and no event is created

#### Scenario: Payload without alerts

- **WHEN** a POST with a JSON object that has no `alerts` array arrives
- **THEN** the request is answered with HTTP 400 and no event is created

#### Scenario: Alert without alert name

- **GIVEN** a payload whose second alert has no `labels.alertname`
- **WHEN** the payload is received
- **THEN** the request is answered with HTTP 400 and no event is created

### Requirement: Routing to configured outputs

The system SHALL route each derived event to the output targets listed in the grafana input's configuration.

#### Scenario: Outputs configured on the input

- **WHEN** an alert produces an event and the input configuration lists output targets
- **THEN** the event is delivered to each listed target
