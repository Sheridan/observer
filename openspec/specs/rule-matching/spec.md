# rule-matching Specification

## Purpose

How incoming event text is tested against configured match rules, and how the data captured by a matching rule becomes a routable event.

## Requirements

### Requirement: Rule structure

Each match rule SHALL define a positive regular expression; the negative regular expression is optional and an empty negative pattern SHALL be treated as absent.

#### Scenario: Rule with positive pattern only

- **WHEN** a rule defines a positive pattern and an empty or missing negative pattern
- **THEN** matching applies the positive pattern without any negative filter

### Requirement: Match semantics

A text SHALL match a rule when the positive pattern matches at the start of the text and the negative pattern, when present, does not match anywhere in the text.

#### Scenario: Positive matches at start

- **WHEN** the positive pattern matches at the beginning of the text
- **THEN** the rule matches the text

#### Scenario: Positive matches only mid-text

- **WHEN** the positive pattern would match only starting in the middle of the text
- **THEN** the rule does not match

#### Scenario: Negative rejects the match

- **WHEN** the negative pattern matches anywhere in the text
- **THEN** the rule does not match, even if the positive pattern matches

### Requirement: First matching rule wins

When several rules are configured for an input, the system SHALL evaluate them in configuration order and SHALL use only the first rule that matches; later rules SHALL NOT be evaluated for that text.

#### Scenario: Two rules match

- **WHEN** the first configured rule and a later rule would both match the same text
- **THEN** the event is produced from the first configured rule

### Requirement: Event data from captures

The system SHALL build the event data from the named capture groups of the matching positive pattern and SHALL add the matched rule's name to the event data.

#### Scenario: Named groups captured

- **WHEN** a rule with named groups `user` and `session_id` matches
- **THEN** the event data contains `user`, `session_id`, and the rule's `name`

### Requirement: No match produces no event

When no configured rule matches a piece of text, the system SHALL produce no event and SHALL continue processing further input.

#### Scenario: Text matches nothing

- **WHEN** an incoming text matches none of the configured rules
- **THEN** no event is emitted and the input keeps running
