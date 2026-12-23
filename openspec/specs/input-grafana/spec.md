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

The system SHALL treat the received JSON object as the event data, SHALL derive the event's rule name from the alert's `ruleName` by lowercasing it and replacing runs of non-alphanumeric characters with underscores, and SHALL set the full message to "[ruleName] message".

#### Scenario: Alert with rule name

- **WHEN** an alert with `ruleName` "High CPU > 90%" and `message` "cpu is high" is received
- **THEN** the event's rule name is "high_cpu_90_" and its full message is "[High CPU > 90%] cpu is high"

### Requirement: Routing to configured outputs

The system SHALL route each derived event to the output targets listed in the grafana input's configuration.

#### Scenario: Outputs configured on the input

- **WHEN** an alert produces an event and the input configuration lists output targets
- **THEN** the event is delivered to each listed target

### Requirement: Delivery without eval matches

When an alert's `evalMatches` list is empty, the system SHALL deliver a single message for the alert to the configured outputs.

#### Scenario: Alert without eval matches

- **WHEN** an alert with an empty `evalMatches` list is received
- **THEN** one message is delivered to the configured outputs

Note: the behavior for non-empty `evalMatches` is currently defective (see the proposal's Impact section) and is intentionally not specified in this baseline; a follow-up change will specify and fix it.
