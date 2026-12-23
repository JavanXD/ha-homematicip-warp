# Roadmap and TODO

This file is the source of truth for project progress. Completed items are struck through and include a review note. Do not mark an item complete until its acceptance criteria have been checked.

## 0. Repository hygiene and upstream mirror

- [x] Create public monorepo and document the intended traffic-isolation architecture.
- [x] Bootstrap a mirror of the Home Assistant Homematic IP Cloud integration.
- [x] Make upstream sync concurrency-safe: scheduled/manual runs are serialized and rebase before pushing. **Review:** automatic push-triggered sync was removed after the initial race. The separate CI workflow handles pushes. Project-owned proxy patches still require the overlay mechanism below.
- [x] Add automated tests for the sync script, domain rewrite, manifest validation, and upstream layout drift. **Review:** CI passed on Python 3.14. Tests cover domain rewrite, invalid/missing upstream files, exact constant layout, overlay application, and JSON validation.
- [ ] Add license attribution for the Homematic IP Python dependency and preserve upstream file notices.
- [ ] Pin sync to a recorded upstream commit and use reviewed updates rather than silently tracking an unreviewed moving branch.
- [ ] Add CI for formatting, linting, typing, unit tests, and Home Assistant integration validation.

## 1. Architecture and threat model

- [x] Specify gateway reconnect and diagnostic entity requirements.
- [x] Review Cloudflare's official Linux package, ARM64 support, and client-mode documentation. **Review:** Local proxy mode is rejected because Cloudflare documents a 10-second request timeout; container-specific WARP routing still requires an ARM64 proof of concept.
- [x] Review the exact Homematic IP transport implementation, including REST, WebSocket, registration, and reconnect paths. **Review:** REST uses injected HTTPX2; WebSocket creates its own aiohttp session; recovery host lookup can use a separate direct client. All three require per-entry proxy handling.
- [ ] Write threat model: trust boundaries, API authentication, secrets, exposed ports, DNS, IPv4/IPv6, and failure modes.
- [ ] Decide add-on networking model and prove the proxy is reachable only from the intended Home Assistant network.
- [ ] Define fail-closed behaviour and ensure no direct fallback is possible when proxy mode is enabled.

## 2. WARP gateway add-on

- [ ] Implement and runtime-validate the Home Assistant OS WARP add-on. (Experimental container bootstrap exists; multi-architecture image build and target-device runtime validation are pending.)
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

- [x] Add a durable overlay/patch mechanism applied after every upstream sync. **Review:** Unified diffs live outside the generated integration directory, are checked as a group, and fail closed when upstream context changes. CI and upstream sync both apply the overlays.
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

### 2026-12-23: Step 4 review, WARP add-on bootstrap
- Added an experimental Home Assistant add-on using the official Cloudflare Linux package on Debian 13. It persists registration under `/data/warp`, starts a private D-Bus instance and `warp-svc` under S6 supervision, and requires explicit TOS acceptance.
- The add-on is manual-start and exposes no host ports. It requests only `NET_ADMIN` and `/dev/net/tun`; `host_network`, host PID, host D-Bus, and full host access remain disabled.
- Added an amd64/arm64 Docker build workflow. Image build is pending. This is only a WARP tunnel bootstrap: no CONNECT proxy, kill-switch, management API, reconnect button, or sensors exist yet. Do not configure the integration to use it.

### 2026-12-23: Step 3 review, stable upstream and CI
- Replaced the moving Home Assistant `dev` branch with stable Core `2026.12.3` and aligned HACS minimum version to `2026.12.3`. The stable integration pins `homematicip==2.23.1`; its exact commit is recorded in `custom_components/homematicip_cloud_warp/upstream.json`.
- The first CI run caught a substring-match bug in the domain rewrite. The sync now requires exactly one full `DOMAIN = "homematicip_cloud"` line. The regression test now covers the `INTEGRATION_DOMAIN` false-positive.
- Upstream sync against stable `2026.12.3` completed successfully: overlay application, JSON validation, Python compilation, and unit tests all passed. Regular CI also passed on Python 3.14.

### 2026-12-23: Step 2 review, Cloudflare and Homematic transport
- Reviewed Cloudflare's official Linux and client-mode documentation. Local proxy mode is rejected because requests exceeding ten seconds are dropped; the persistent Homematic WebSocket makes that unsuitable. The candidate design is a full WARP tunnel isolated inside the add-on container, with an HTTP CONNECT proxy sharing that container network namespace. This remains a proposal until tested on ARM64 Home Assistant OS.
- Reviewed the pinned Homematic IP client source. REST/initial lookup uses an injected HTTPX2 client, WebSocket creates a separate aiohttp session without a proxy, and recovery URL lookup does not reuse the initial client. A REST-only proxy patch would leak WebSocket/recovery traffic.
- Refined the integration design to use per-config-entry clients and adapters. No global HTTP client, process-wide proxy environment, or global module monkey-patching is permitted.
- Added ADR-0001 and ADR-0002 with explicit constraints and proof-of-concept acceptance criteria.
- Added a durable unified-diff overlay runner so future proxy patches survive upstream mirror refreshes and fail closed on upstream drift.
- CI exposed an unsafe substring replacement in the sync script (`INTEGRATION_DOMAIN` could match `DOMAIN`). The rewrite now requires exactly one complete `DOMAIN = ...` line. The final regression run is pending.

### 2026-12-23: Step 1 review, sync reliability and CI
- Added a staging-and-validation path to the upstream sync script. It validates the upstream domain and expected constant before replacing the current mirror, and restores the previous mirror if the final directory swap fails.
- Added unit tests for successful domain rewriting and preservation of the current destination when upstream input is invalid.
- Split CI from upstream sync. CI runs on pushes and pull requests; upstream sync runs on schedule or manual dispatch, is serialized, and rebases before pushing rather than force-pushing.
- Review status: code and tests committed; CI result is pending. The sync overlay mechanism remains an explicit blocker before any custom integration patch is added.

### 2026-12-23: Initial repository review
- Confirmed upstream mirror files exist and compile in the first workflow run.
- Found that the sync script deletes/replaces the mirrored integration directory. Project-specific changes must therefore live outside that directory and be applied as a separate, testable overlay after sync.
- Found a Git push race in the initial workflow: two workflow runs overlapped with manual commits and the bot push was rejected. Remove automatic push-triggered runs and serialize scheduled/manual runs; handle concurrent main-branch updates safely.
- Found the current integration constructs its REST context and WebSocket home using Home Assistant's shared HTTP client. A safe implementation must replace both transports per integration instance, not mutate the global client.
- No WARP add-on, proxy transport, reconnect API, or diagnostic entities are implemented yet.
