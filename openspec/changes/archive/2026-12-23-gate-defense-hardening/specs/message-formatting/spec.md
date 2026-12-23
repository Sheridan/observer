# Spec Delta

## ADDED Requirements

### Requirement: Rendering does not mutate the event

The system SHALL render an event without modifying it, so that the same event delivered to several targets renders correctly for every delivery.

#### Scenario: Same event delivered to two targets

- **WHEN** one event is delivered to two targets
- **THEN** each delivery renders the event's fields, including its timestamp, without failure