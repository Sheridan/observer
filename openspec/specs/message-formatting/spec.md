# message-formatting Specification

## Purpose

Rendering events into human-readable messages from on-disk templates: a fallback-based template selection chain, `{$field}` variable substitution, timestamp rendering, JSON dump of all fields, and `{include}` composition.

## Requirements

### Requirement: Template selection fallback chain

The system SHALL select a template file for an event by trying, in order: `<templates_path>/<output_plugin>/<rule_name>.j2`, `<templates_path>/<rule_name>.j2`, `<templates_path>/<output_plugin>/default.j2`, `<templates_path>/default.j2`, and SHALL use the first file that exists.

#### Scenario: Rule-specific plugin template exists

- **WHEN** a template `<templates_path>/telegram/new_session.j2` exists for an event with rule name `new_session` delivered to telegram
- **THEN** that template is used

#### Scenario: Fallback to default

- **WHEN** no rule-specific template exists but `<templates_path>/default.j2` does
- **THEN** the default template is used

### Requirement: Missing template is an error

When no template exists in any position of the fallback chain, the system SHALL log the template paths it tried and SHALL NOT deliver the message; the observer SHALL keep running.

#### Scenario: No template found

- **WHEN** none of the four fallback positions contains a template file for the event
- **THEN** the system logs the attempted paths, the message is not delivered, and the observer continues running

### Requirement: Variable substitution

The system SHALL render templates as Jinja2: every event field SHALL be available to the template as a variable, and `{{ field }}` expressions SHALL be replaced with the field's value in text form. Field values of any type (string, number, boolean, nested structure) SHALL render without error.

#### Scenario: Field placeholder

- **WHEN** a template contains `{{ user }}` and the event data contains `user`
- **THEN** the rendered message contains the value of `user`

#### Scenario: Non-string field value

- **WHEN** a template references a field whose value is a number
- **THEN** the rendered message contains the number in text form

### Requirement: Timestamp rendering

The system SHALL provide the event's `timestamp` field to the template as a `datetime` value for the template to format itself (for example `{{ timestamp.strftime('%Y.%m.%d %H:%M:%S') }}`), and SHALL NOT pre-format it.

#### Scenario: Timestamp placeholder

- **WHEN** a template contains `{{ timestamp.strftime('%Y.%m.%d %H:%M:%S') }}`
- **THEN** the rendered message contains the event timestamp in `YYYY.MM.DD HH:MM:SS` form

### Requirement: Full event JSON dump

The system SHALL provide `_all_` in the template context: a sorted, indented JSON dump of the event's fields excluding `timestamp`.

#### Scenario: All-fields placeholder

- **WHEN** a template contains `{{ _all_ }}`
- **THEN** the rendered message contains the event fields as pretty-printed JSON without the timestamp

### Requirement: Include composition

The system SHALL support Jinja2 `{% include "<name>" %}` directives: the referenced template SHALL be resolved through the same fallback chain (by its name as rule name, with the `.j2` extension) and its content substituted in place, recursively, during rendering.

#### Scenario: Template includes a header

- **WHEN** a rule template contains `{% include "default_header" %}`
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

### Requirement: Undefined fields are rendering errors

The system SHALL fail rendering when a template references an event field that is not present; missing fields SHALL NOT render as empty text or as literal placeholders. Templates SHALL be able to test field presence with the `is defined` test to render conditionally.

#### Scenario: Missing field fails rendering

- **WHEN** a template references a field the event does not contain
- **THEN** rendering fails and the message is not delivered

#### Scenario: Conditional guard

- **WHEN** a template renders a field only inside `{% if field is defined %}`
- **THEN** the message renders correctly whether or not the field is present

### Requirement: Rendering failure skips delivery

When rendering an event fails for any reason (missing field, template syntax error, missing template), the system SHALL log the failure together with the template and event it relates to, SHALL NOT deliver that message, and SHALL keep the observer running so subsequent events are still processed.

#### Scenario: Broken template does not stop the observer

- **WHEN** rendering an event raises an error
- **THEN** the failure is logged, the message is skipped, and the observer keeps running

### Requirement: Field values are not escaped

The system SHALL insert event field values into the rendered message without HTML escaping, so templates can embed hand-written markup such as Telegram HTML tags.

#### Scenario: Markup-bearing field

- **WHEN** an event field's value contains characters like `<` or `&`
- **THEN** the rendered message contains them verbatim