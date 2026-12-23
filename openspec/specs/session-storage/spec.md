# session-storage Specification

## Purpose

Durable per-plugin state kept in YAML files under a configured storage folder, used for example to remember logfile read positions across restarts.

## Requirements

### Requirement: Per-plugin storage file

Each plugin SHALL persist its state in a dedicated YAML file named `<plugin_type>_<plugin_name>.yaml` inside the configured storage folder (for example `input_logfile.yaml`).

#### Scenario: Logfile plugin state file

- **WHEN** the logfile input stores its state
- **THEN** the state is written to `<storage_folder>/input_logfile.yaml`

### Requirement: Loading absent state yields empty state

When the storage file for a plugin does not exist, loading SHALL return an empty state instead of failing.

#### Scenario: First run without storage file

- **WHEN** a plugin loads its state and no storage file exists yet
- **THEN** an empty state is returned and the plugin initializes from it

### Requirement: Storing overwrites the state file

Storing state SHALL write the full state as YAML to the plugin's storage file, replacing its previous content, so the state survives restarts.

#### Scenario: State persists across restart

- **WHEN** a plugin stores state and the system is restarted
- **THEN** loading returns the previously stored state
