# Spec Delta

## REMOVED Requirements

### Requirement: Optional IPv4-only mode

**Reason**: Replaced by the `preferred_protocol` option. Forcing IPv4-only gave up working IPv6 connectivity, the all-or-nothing switch could not express "prefer one family, fall back to the other", and the implementation reassigned an attribute of an external library (urllib3), which the project does not allow.

**Migration**: Remove the `ipv4` key from the telegram output configuration. Use `preferred_protocol: ipv4` to prefer IPv4 with IPv6 as the fallback, or `preferred_protocol: ipv6` (the new default) to prefer IPv6 with IPv4 as the fallback. Configurations that still set `ipv4` fail at startup with an error pointing at `preferred_protocol` — there is no silent compatibility mapping.

## ADDED Requirements

### Requirement: Preferred IP protocol dialing

When making an outbound Bot API connection, the system SHALL resolve the IPv4 and IPv6 addresses of the API host together and SHALL first attempt the connection over the address family named by the telegram output's `preferred_protocol` option, falling back to the other family when the preferred attempt fails to connect. The option SHALL accept the values `ipv6` and `ipv4`; when the option is absent, the system SHALL default to `ipv6`.

#### Scenario: Default prefers IPv6

- **WHEN** the output configuration does not define `preferred_protocol` and the API host resolves to both families
- **THEN** the Bot API connection is first attempted over IPv6

#### Scenario: Explicit IPv4 preference

- **WHEN** the output configuration sets `preferred_protocol` to `ipv4` and the API host resolves to both families
- **THEN** the Bot API connection is first attempted over IPv4

#### Scenario: Fallback to the other family

- **WHEN** connecting over the preferred family fails and an address of the other family is reachable
- **THEN** the Bot API call succeeds over the other family and the delivery is unaffected

#### Scenario: Both families fail

- **WHEN** connections over all resolved addresses fail
- **THEN** the failure is reported and the existing failure handling applies unchanged (report, batch retry queue)

#### Scenario: Proxy determines target addressing

- **WHEN** the proxy is enabled and a Bot API call is made
- **THEN** the call is sent through the proxy and `preferred_protocol` does not alter the proxied connection

### Requirement: Failed connection attempts are reported

When establishing a Bot API connection, the system SHALL report each failed connection attempt to a resolved address as an operational log message carrying the attempted address, its address family, and the failure reason, and SHALL continue with the next resolved address. The report SHALL make the fallback visible even when a later attempt succeeds.

#### Scenario: Fallback is visible in the log

- **WHEN** the connection over the preferred family fails and a later attempt over the other family succeeds
- **THEN** the failed attempt is reported with its address, family, and reason, and the message is delivered

#### Scenario: Every attempt fails

- **WHEN** connections to all resolved addresses fail
- **THEN** each failed attempt is reported and the existing failure handling applies afterwards unchanged

#### Scenario: First attempt succeeds

- **WHEN** the first resolved address accepts the connection
- **THEN** no connection-failure report is produced for that connection

### Requirement: Preferred protocol option validation

The system SHALL refuse to start when the telegram output's `preferred_protocol` option holds a value other than `ipv6` or `ipv4`, and SHALL refuse to start when the configuration still defines the removed `ipv4` option, reporting in each case what is wrong and what to use instead.

#### Scenario: Invalid preferred_protocol value

- **WHEN** the output configuration sets `preferred_protocol` to any value other than `ipv6` or `ipv4`
- **THEN** the system refuses to start and reports the invalid value together with the accepted ones

#### Scenario: Removed ipv4 option present

- **WHEN** the output configuration still defines the removed `ipv4` key
- **THEN** the system refuses to start and reports that `ipv4` is no longer supported, pointing at `preferred_protocol`
