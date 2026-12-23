# configuration Specification

## Purpose

How the system obtains its runtime configuration: a single YAML file given on the command line, with documented defaults for optional sections and startup validation of required plugin sections.

## Requirements

### Requirement: Configuration file location

The system SHALL load its configuration from the YAML file given as the first command-line argument, and the configuration SHALL be loaded once per run.

#### Scenario: Started with a config path

- **WHEN** the process is started with a path to a YAML configuration file
- **THEN** runtime options are read from that file

### Requirement: Debug default

The system SHALL treat the `debug` option as disabled when the configuration file omits it.

#### Scenario: Debug omitted

- **WHEN** the configuration file contains no `debug` key
- **THEN** the system runs with debug mode disabled and produces no verbose diagnostics

#### Scenario: Debug enabled

- **WHEN** the configuration file sets `debug` to a truthy value
- **THEN** the system prints verbose diagnostic information during processing

### Requirement: Proxy section defaults

The system SHALL treat the proxy as disabled when the configuration file omits the `proxy` section, and SHALL treat a present `proxy` section without an `enabled` key as enabled.

#### Scenario: Proxy section omitted

- **WHEN** the configuration file contains no `proxy` section
- **THEN** outbound requests are made without a proxy

#### Scenario: Proxy section without enabled key

- **WHEN** the configuration file contains a `proxy` section without an `enabled` key
- **THEN** the system treats the proxy as enabled

### Requirement: Input section validation

The system SHALL refuse to start when the configuration defines no input plugins, reporting that no input plugin is defined.

#### Scenario: No inputs configured

- **WHEN** the configuration file defines no input plugins
- **THEN** the system reports the missing input plugins and stops without serving

### Requirement: Output section validation

The system SHALL refuse to start when the configuration defines no output plugins, reporting that no output plugin is defined.

#### Scenario: No outputs configured

- **WHEN** the configuration file defines no output plugins
- **THEN** the system reports the missing output plugins and stops without serving
