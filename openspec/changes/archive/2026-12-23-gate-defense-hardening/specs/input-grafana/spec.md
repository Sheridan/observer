# Spec Delta

## ADDED Requirements

### Requirement: Split delivery with eval matches

When an alert's `evalMatches` list is non-empty, the system SHALL deliver one message per eval match to the configured outputs. Each message SHALL carry the alert event's fields plus `matched_metric` and `matched_value` of its match, and SHALL NOT carry the `evalMatches` list; each tag of the match SHALL appear as an individual `matched_tag_<key>` field.

#### Scenario: Multiple eval matches

- **WHEN** an alert with two eval matches is received
- **THEN** two messages are delivered to the configured outputs, each carrying its own match's metric and value

#### Scenario: Eval match with tags

- **WHEN** an eval match carries tags
- **THEN** each tag is rendered as its own `matched_tag_<key>` field and delivery completes without error