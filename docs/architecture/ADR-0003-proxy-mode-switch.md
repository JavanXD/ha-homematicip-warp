# ADR-0003: User-controlled proxy mode switch

- Status: accepted design; implementation pending
- Date: 2026-12-23

## Decision

Expose one Home Assistant switch per Homematic IP config entry, named **Use WARP proxy**.

The switch is the explicit routing control for this integration. It is not a switch for the WARP app globally and must not affect any other Home Assistant integration or host traffic.

## Semantics

- **On:** use the dedicated gateway proxy for every Homematic IP outbound transport: initial URL lookup, REST, registration/reauthentication, recovery URL lookup, and WebSocket. If any proxy path is unavailable, fail closed. No direct fallback is allowed.
- **Off:** bypass the proxy and use the normal direct Home Assistant network path to Homematic IP Cloud.
- Existing installations default to **Off** so adding the feature does not silently change existing network behaviour.

Off means direct cloud access. It does not mean local Access Point communication. The current Homematic IP Cloud integration uses cloud endpoints; local Access Point support would require a separate protocol/integration.

## State and transition behaviour

- Persist the value per config entry in config-entry options, not in a global helper or app option.
- When toggled, update the option and reload only the matching Homematic IP config entry so all HTTP and WebSocket clients are recreated consistently.
- Do not restart Home Assistant or the WARP app for a mode change.
- The switch must expose the persisted requested mode, while separate connection/proxy health sensors report whether the selected path is actually healthy.
- During a transition, show unavailable or a transition attribute rather than claiming the new path is active before setup succeeds.
- If enabling WARP fails, keep the requested state enabled and report the connection as unavailable. Do not silently reset the switch to Off or fall back to direct.
- If disabling WARP, tear down proxy-bound sessions and establish direct sessions. A failed direct setup must not leave stale proxy sessions in use.

## Security and reliability

- Validate the configured proxy endpoint; do not allow arbitrary user-supplied URLs to become a generic proxy for other integrations.
- Never put credentials or access tokens in entity attributes, logs, or diagnostics.
- The switch controls only this integration instance. No global environment variables, monkey patches, host routes, or DNS changes.
- Serialize mode changes and handle rapid toggles without racing config-entry reloads.

## Acceptance tests

- [ ] Existing config entries default to direct mode.
- [ ] Switch state is restored from config-entry options after restart.
- [ ] Off uses direct HTTP and WebSocket sessions.
- [ ] On uses proxy for REST, registration, recovery lookup, and WebSocket.
- [ ] Proxy failure while On fails closed and never reaches the cloud directly.
- [ ] Toggling reloads only the selected config entry.
- [ ] Two access points can use different modes independently.
- [ ] No global Home Assistant client or host routing changes occur.
