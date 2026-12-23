# network-proxy Specification

## Purpose

Optional proxying of outbound HTTP(S) traffic (currently the Telegram Bot API calls): how the proxy is configured, assembled from its options, and applied to requests.

## Requirements

### Requirement: Proxy applied when enabled

When the proxy is enabled, the system SHALL route outbound HTTP and HTTPS requests through the configured proxy, using its type, host, and port; when credentials are configured, they SHALL be percent-encoded into the proxy URL.

#### Scenario: Outbound request through proxy

- **WHEN** the proxy is enabled and an output plugin performs an outbound request
- **THEN** the request is sent via the configured proxy for both http and https

#### Scenario: Proxy with credentials

- **WHEN** the proxy configuration includes `user` and `pass`
- **THEN** the proxy URL embeds them in percent-encoded form

### Requirement: Direct connections when proxy disabled

When the proxy section is absent or disabled, the system SHALL perform outbound requests without a proxy.

#### Scenario: Proxy disabled

- **WHEN** the configuration omits the `proxy` section
- **THEN** outbound requests are made directly

### Requirement: Proxy assembled once

The system SHALL assemble the proxy settings once and reuse them for subsequent requests.

#### Scenario: Repeated requests

- **WHEN** multiple outbound requests are made with the proxy enabled
- **THEN** the same proxy settings are reused without re-reading the configuration
