# Roadmap and TODO

This file is the source of truth for project progress. Completed items are struck through and include a review note. Do not mark an item complete until its acceptance criteria have been checked.

## 0. Repository hygiene and upstream mirror

- [x] Create public monorepo and document the intended traffic-isolation architecture.
- [x] Bootstrap a mirror of the Home Assistant Homematic IP Cloud integration.
- [ ] Make upstream sync concurrency-safe and ensure it cannot overwrite project-owned proxy patches.
- [ ] Add automated tests for the sync script, domain rewrite, manifest validation, and upstream layout drift.
- [ ] Add license attribution for the Homematic IP Python dependency and preserve upstream file notices.
- [ ] Pin sync to a recorded upstream commit and use reviewed updates rather than silently tracking an unreviewed moving branch.
- [ ] Add CI for formatting, linting, typing, unit tests, and Home Assistant integration validation.

## 1. Architecture and threat model

- [x] Specify gateway reconnect and diagnostic entity requirements.
- [ ] Verify Cloudflare WARP Linux/container support and supported operating modes against current vendor documentation.
- [ ] Verify the exact Homematic IP client transport implementation, including REST, WebSocket, registration, and reconnect paths.
- [ ] Write threat model: trust boundaries, API authentication, secrets, exposed ports, DNS, IPv4/IPv6, and failure modes.
- [ ] Decide add-on networking model and prove the proxy is reachable only from the intended Home Assistant network.
- [ ] Define fail-closed behaviour and ensure no direct fallback is possible when proxy mode is enabled.

## 2. WARP gateway add-on

- [ ] Implement a minimal Home Assistant OS add-on for the WARP tunnel.
- [ ] Implement a private HTTP CONNECT proxy bound only to the internal add-on network.
- [ ] Keep WARP tunnel routing isolated from host and other add-on traffic.
- [ ] Add secure secret/configuration handling and least-privilege container settings.
- [ ] Add health checks for tunnel state, proxy readiness, and real proxied egress.
- [ ] Implement authenticated local status API: read-only `GET /api/v1/status`.
- [ ] Implement authenticated reconnect API: `POST /api/v1/reconnect`, no arbitrary command execution.
- [ ] Serialize reconnect operations and enforce cooldown/rate limits.
- [ ] Verify post-reconnect egress IP and distinguish changed IP from unchanged IP.
- [ ] Add structured, redacted logs and safe shutdown behaviour.

## 3. Homematic IP custom integration

- [ ] Add a durable overlay/patch mechanism applied after every upstream sync.
- [ ] Add per-config-entry proxy configuration, defaulting to disabled for backwards compatibility.
- [ ] Route REST and registration requests through the proxy using a dedicated client, not Home Assistant's global HTTP client.
- [ ] Route WebSocket connections through the same proxy, including reconnects.
- [ ] Ensure DNS, IPv4, IPv6, TLS verification, timeouts, and cancellation behave correctly.
- [ ] Fail closed on proxy errors when proxy mode is enabled.
- [ ] Avoid changing upstream throttling/retry semantics or adding automatic WARP reconnect loops.
- [ ] Add config flow options and translations for gateway proxy URL and authentication.
- [ ] Add diagnostics entities and a reconnect button with operation status feedback.
- [ ] Add safe migration and preserve existing config entries/entity IDs where feasible.

## 4. Home Assistant entities and diagnostics

- [ ] Add WARP tunnel connected binary sensor.
- [ ] Add proxy healthy binary sensor and gateway status sensor.
- [ ] Add IPv4 and IPv6 egress sensors, independently nullable.
- [ ] Add Cloudflare country, colo, and WARP trace mode sensors when available.
- [ ] Add proxy latency, tunnel uptime, last reconnect timestamp/result, and reconnect counter.
- [ ] Add proxy request/error counters only if they can be measured accurately without logging sensitive traffic.
- [ ] Exclude credentials, auth tokens, full URLs, and private identifiers from diagnostics.

## 5. Tests and security validation

- [ ] Unit-test gateway API authentication, constant-time secret comparison, rate limits, and reconnect serialization.
- [ ] Test HTTP CONNECT success, proxy refusal, timeout, malformed responses, and TLS verification.
- [ ] Test WebSocket handshake, proxy failure, reconnect, cancellation, and session cleanup.
- [ ] Prove ordinary Home Assistant traffic does not traverse WARP.
- [ ] Prove Homematic IP traffic cannot bypass the proxy when enabled.
- [ ] Test egress IP probing through the proxy only.
- [ ] Test add-on restart, WARP process crash, network loss, DNS failure, and recovery.
- [ ] Run HA config-flow, entity-registry, diagnostics, and unload/reload tests.

## 6. Documentation and release

- [ ] Write installation and rollback instructions.
- [ ] Document Cloudflare account/device registration prerequisites and limitations.
- [ ] Document that WARP reconnect does not guarantee a new egress IP.
- [ ] Document troubleshooting, logs, privacy, and known limitations.
- [ ] Add screenshots/examples for HA entities and configuration.
- [ ] Run a staged test on a non-production Home Assistant instance.
- [ ] Create a versioned release only after all critical tests pass.

## Review log

### 2026-12-23: Initial repository review
- Confirmed upstream mirror files exist and compile in the first workflow run.
- Found that the sync script deletes/replaces the mirrored integration directory. Project-specific changes must therefore live outside that directory and be applied as a separate, testable overlay after sync.
- Found a Git push race in the initial workflow: two workflow runs overlapped with manual commits and the bot push was rejected. Remove automatic push-triggered runs and serialize scheduled/manual runs; handle concurrent main-branch updates safely.
- Found the current integration constructs its REST context and WebSocket home using Home Assistant's shared HTTP client. A safe implementation must replace both transports per integration instance, not mutate the global client.
- No WARP add-on, proxy transport, reconnect API, or diagnostic entities are implemented yet.
