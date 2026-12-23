# message-formatting Specification

## Purpose

Rendering events into human-readable messages from on-disk templates: a fallback-based template selection chain, `{$field}` variable substitution, timestamp rendering, JSON dump of all fields, and `{include}` composition.

## Requirements

### Requirement: Template selection fallback chain

The system SHALL select a template file for an event by trying, in order: `<templates_path>/<output_plugin>/<rule_name>.tpl`, `<templates_path>/<rule_name>.tpl`, `<templates_path>/<output_plugin>/default.tpl`, `<templates_path>/default.tpl`, and SHALL use the first file that exists.

#### Scenario: Rule-specific plugin template exists

- **WHEN** a template `<templates_path>/telegram/new_session.tpl` exists for an event with rule name `new_session` delivered to telegram
- **THEN** that template is used

#### Scenario: Fallback to default

- **WHEN** no rule-specific template exists but `<templates_path>/default.tpl` does
- **THEN** the default template is used

### Requirement: Missing template is an error

When no template exists in any position of the fallback chain, the system SHALL report the template paths it tried and SHALL NOT deliver the message.

#### Scenario: No template found

- **WHEN** none of the four fallback positions contains a template file for the event
- **THEN** the system prints the attempted paths and the message is not delivered

### Requirement: Variable substitution

The system SHALL replace every `{$name}` placeholder in the template with the corresponding event field value.

#### Scenario: Field placeholder

- **WHEN** a template contains `{$user}` and the event data contains `user`
- **THEN** the rendered message contains the value of `user`

### Requirement: Timestamp rendering

The system SHALL render `{$timestamp}` as the event timestamp in `YYYY.MM.DD HH:MM:SS` form, and SHALL render `{$Y}`, `{$m}`, `{$d}`, `{$H}`, `{$M}`, `{$S}` as the respective components of the timestamp.

#### Scenario: Timestamp placeholder

- **WHEN** a template contains `{$timestamp}`
- **THEN** the rendered message contains the event timestamp formatted as `YYYY.MM.DD HH:MM:SS`

### Requirement: Full event JSON dump

The system SHALL render `{$__all__}` as a sorted, indented JSON dump of the event's remaining fields.

#### Scenario: All-fields placeholder

- **WHEN** a template contains `{$__all__}`
- **THEN** the rendered message contains the event fields as pretty-printed JSON

### Requirement: Include composition

The system SHALL support `{include <name>}` directives in templates: the referenced template SHALL be resolved through the same fallback chain (by its name as rule name) and its content substituted in place, recursively, before variable substitution.

#### Scenario: Template includes a header

- **WHEN** a rule template contains `{include default_header}`
- **THEN** the resolved header template's content is inserted in the rendered message

### Requirement: Template content trimming

The system SHALL strip leading and trailing whitespace from loaded template content.

#### Scenario: Template with surrounding blank lines

- **WHEN** a template file begins or ends with blank lines
- **THEN** the rendered message does not include those blank lines

### Requirement: Rendering does not mutate the event

The system SHALL render an event without modifying it, so that the same event delivered to several targets renders correctly for every delivery.

#### Scenario: Same event delivered to two targets

- **WHEN** one event is delivered to two targets
- **THEN** each delivery renders the event's fields, including its timestamp, without failure
