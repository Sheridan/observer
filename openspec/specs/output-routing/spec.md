# output-routing Specification

## Purpose

Delivery of events to named targets across output plugins: target addressing, template-aware formatting per delivery, and the startup liveness notification.

## Requirements

### Requirement: Named target addressing

Each output plugin SHALL define named targets in its configuration, and inputs SHALL address delivery targets by those names; an event lists the targets it should be delivered to.

#### Scenario: Event addressed to a target

- **WHEN** an event lists a target name that an output plugin defines
- **THEN** that output plugin receives the event for delivery

### Requirement: Unknown targets are skipped

When an event lists a target name that no output plugin defines, the system SHALL NOT deliver the event to it and SHALL NOT report an error for it.

#### Scenario: Target not defined by any plugin

- **WHEN** an event lists a target that no configured output plugin defines
- **THEN** the event is not delivered and processing continues

### Requirement: Formatting per delivery

Before each delivery, the system SHALL mark the event with the receiving output plugin's name and render the event through the message formatting capability, so template selection can depend on both the output plugin and the event's rule name.

#### Scenario: Plugin name available to templates

- **WHEN** an event is delivered to the telegram output
- **THEN** the event is rendered with the telegram plugin name available for template selection

### Requirement: Startup liveness notification

On startup, the system SHALL send a liveness message identifying the host to every target of every configured output plugin.

#### Scenario: System start

- **WHEN** the system starts with configured outputs and targets
- **THEN** each target receives a message stating that the system is alive at its host

### Requirement: Output plugin instantiation

The system SHALL instantiate an output plugin for each recognized plugin section present in the configuration (currently `telegram`), and SHALL stop with a report when no output plugin is configured.

#### Scenario: Telegram configured

- **WHEN** the configuration contains an `output.telegram` section
- **THEN** the telegram output plugin is instantiated at startup
