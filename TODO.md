# Roadmap and TODO

This file is the source of truth for project progress. Completed items are struck through and include a review note. Do not mark an item complete until its acceptance criteria have been checked.


## North-star objective: installable and verifiably safe HAOS release

**Goal:** Deliver a repeatably installable Home Assistant OS App plus HACS integration that routes only Homematic IP Cloud traffic through an isolated Cloudflare WARP tunnel, fails closed when the proxy path is unhealthy, survives normal restarts/upgrades, and can be rolled back without losing direct-mode access.

**Current release state: NOT READY FOR USER INSTALLATION.** The repository has implementation code, unit/CI coverage and successful historical multi-architecture image builds. It has not yet passed a real HAOS installation, app-network connectivity, end-to-end Homematic REST/WebSocket, or packet-capture leak validation. Keep the App at experimental stage and do not publish a production release until the gates below are met.

### Release gates and order

1. **G0, reproducible source and dependencies**
   - [ ] Pin every runtime dependency to a reviewed, reproducible version or immutable commit; remove floating `>=` runtime requirements where reproducibility/security requires an exact tested pin.
   - [ ] Decide and document how the Homematic library fork is consumed. The integration currently declares `homematicip>=2.23.1`, so it does **not** consume `JavanXD/homematicip-rest-api`. Do not switch to the fork until its shared throttle changes, tests, and upstream compatibility are accepted.
   - [ ] Finish the library fork's upstream-sync/patch workflow and establish a tested immutable commit for the integration dependency.
   - [x] Add forward-compatible `egress_id` propagation through WARP context construction, recovery URL lookup and the custom WebSocket handler. The key is stable per normalized gateway host; direct connections keep the default coordinator.
   - [ ] Pin the integration manifest to the immutable library fork commit after its full CI passes and upstream compatibility is accepted. Until then, compatibility detection keeps the released dependency working and egress isolation remains inactive on versions without the new API.
   - [x] Add a separate CI-only compatibility job that installs the tested library fork commit by SHA and exercises the real egress builder/coordinator APIs without changing the production manifest dependency.
   - [ ] Validate WARP/direct isolation and cross-config-entry sharing against the pinned library fork.
   - [ ] Keep Home Assistant Core mirror, project overlays, and library fork changes in separate, reviewable layers. An upstream change must either reapply cleanly and pass tests or stop with an actionable conflict; never silently overwrite project patches.
   - [ ] Add license attribution for the Homematic IP Python dependency and preserve upstream notices.
   - [ ] Make scheduled Home Assistant Core update checks detect the latest stable release, open an update PR, and run overlay, hassfest, compatibility and integration tests. Do not let the scheduled job blindly bump production pins.
   - [ ] Add a parallel scheduled upstream check for the Homematic library fork, generating a reviewed update PR rather than pushing untested changes to the integration.

2. **G1, CI and security baseline**
   - [ ] Get all required CI, App build, CodeQL and security-analysis workflows green on one identical main commit. Cancelled superseded runs do not count as validation.
   - [ ] Resolve the current hassfest failure and record the failing diagnostic and fix in the review log.
   - [ ] Run the complete test suite, Ruff, type checks where practical, shell/YAML/action lint, app metadata validation, dependency audit and overlay drift tests.
   - [ ] Add deterministic integration tests for config flow, direct-mode compatibility, proxy-mode selection, reauthentication, REST, WebSocket, recovery lookup, timer persistence, unload/reload and session cleanup.
   - [ ] Add regression coverage for proxy 407/502, connect timeout, gateway restart, WARP disconnect, DNS failure, WebSocket handshake 429 and request cancellation.
   - [ ] Keep security exceptions minimal, owner-documented, tied to exact upstream versions, and reviewed whenever those versions change.
   - [ ] Confirm Dependabot alerts/security updates and required branch checks in GitHub settings. No auto-merge may bypass required checks or merge runtime dependency updates without dedicated integration validation.

3. **G2, gateway app installability on real HAOS**
   - [ ] Validate the App manifest against the current Supervisor/App schema and current App validation tooling.
   - [ ] Review AppArmor profile, capabilities, device access and Supervisor security rating; justify every permission, especially `NET_ADMIN` and `/dev/net/tun`.
   - [ ] Install the app on a real 64-bit HAOS Raspberry Pi 5 using the repository/App Store flow, not only Docker build CI.
   - [ ] Verify first boot, TOS acceptance, token handling, D-Bus, WARP daemon, TUN interface, firewall, S6 supervision, restart and cold backup/restore.
   - [ ] Verify the app's management API and CONNECT proxy are reachable from the intended HA app network only; confirm no host ports or unintended LAN exposure.
   - [ ] Verify app-to-app DNS for the configured internal hostname from Home Assistant Core. Confirm the integration can resolve the hostname after app start and after restart.
   - [ ] Verify ARM64 runtime behaviour and resource usage on the actual target device. amd64 image builds are not a substitute.

4. **G3, integration behaviour and end-to-end proxy**
   - [ ] Install the HACS integration on the same HAOS host and confirm existing config entries/default direct mode remain functional.
   - [ ] Verify config flow, options flow, gateway token validation and reauthentication without exposing secrets in logs or diagnostics.
   - [ ] Verify initial host lookup, registration, REST calls, WebSocket handshake/messages, recovery host lookup and reconnect all use the same per-entry proxy when WARP mode is enabled.
   - [ ] Verify unrelated Home Assistant traffic and other config entries remain direct and are not affected by proxy settings.
   - [ ] Verify the WARP switch is fail-closed: proxy errors must not trigger direct fallback. Verify Off explicitly returns this integration to direct Homematic IP Cloud.
   - [ ] Verify short timer, default timer, persistent mode, timer expiry, restart restoration, manual Off, rapid toggles and concurrent reloads.
   - [ ] Verify reconnect API cooldown, serialization, IP-change reporting and recovery from gateway/WARP restart.
   - [ ] Verify diagnostics/entities never expose API tokens, WARP registration material, Homematic auth tokens or sensitive full URLs.

5. **G4, network isolation and failure-injection proof**
   - [ ] Capture traffic on the HAOS host and inside the app during normal operation and proxy mode. Document the expected interfaces and destinations.
   - [ ] Prove IPv4 and IPv6 public egress from the proxy process can only use CloudflareWARP.
   - [ ] Prove DNS from the proxy process cannot bypass the WARP DNS path; test the local WARP DNS stub and resolver failure.
   - [ ] Disconnect WARP, stop the proxy, kill the WARP daemon, restart the gateway API and remove the tunnel interface independently. Prove Homematic proxy traffic fails closed in every case.
   - [ ] Prove the physical host, Home Assistant Core and unrelated apps retain their ordinary network path.
   - [ ] Test malformed CONNECT, disallowed host/port, suffix-confusion, private/link-local IP, unauthenticated access, IPv6 literals and management API authentication on the actual network.
   - [ ] Save redacted test evidence and update ADR-0004 with observed results. Do not include tokens, auth headers or private registration data.

6. **G5, controlled user-test candidate**
   - [ ] Publish immutable multi-architecture App images to GHCR only after G2 and G4 pass, with provenance/SBOM and vulnerability scan.
   - [ ] Create a versioned alpha release with exact integration/library/App/Core compatibility matrix and rollback instructions.
   - [ ] Run the staged test on a non-production HAOS instance: backup, install app, install integration in direct mode, configure gateway, enable proxy for 5–10 minutes, observe device updates, switch back to direct, and verify recovery.
   - [ ] Only after all previous checks pass, change App stage from experimental to the intended release stage and tell the user that installation/testing is ready.
   - [ ] Keep production release blocked until repeated runtime tests, leak tests, upgrade/rollback and security review are complete.

### Definition of "ready for Javan to install"

Do not tell the user to install yet unless all of the following are true:
- A single main commit has green CI, security analysis, CodeQL and multi-architecture App build.
- The App has been installed and started successfully on HAOS ARM64, ideally the target Raspberry Pi 5.
- The integration loads in direct mode and proxy mode on that host.
- REST, WebSocket and recovery lookup are verified through the proxy.
- Short-duration switching and rollback to direct mode work.
- WARP disconnect/proxy crash tests prove fail-closed behaviour and no IPv4/IPv6/DNS bypass.
- A tested release/tag and installation instructions are available.

When the user-test gate is reached, provide the exact repository install steps, release/tag, tested HAOS/Core versions, known limitations and rollback instructions. Until then, explicitly say "not ready to install for testing" and identify the remaining blocker.

### Execution priority

Work in this order; do not spend time on optional features before the install path works:
- **P0:** fix current CI/hassfest failure; finish library fork decision and pinning; validate app manifest and runtime startup on HAOS.
- **P1:** complete integration end-to-end tests, per-entry lifecycle/timer tests and app-to-app networking.
- **P2:** packet-capture/failure-injection proof, AppArmor review, diagnostics/security review.
- **P3:** GHCR publication, alpha release, upgrade/rollback documentation and optional UI polish.

Out of scope until the first usable alpha: multiple egress profiles, alternate WireGuard/VPS providers, elaborate dashboards, screenshots, and nonessential entity expansion.


## 0. Repository hygiene and upstream mirror

- [x] Create public monorepo and document the intended traffic-isolation architecture.
- [x] Set GitHub repository metadata: description `Home Assistant integration and isolated Cloudflare WARP gateway for routing Homematic IP Cloud traffic through WARP`; disable Wiki and Projects. **Review:** Live GitHub metadata now confirms the exact description, `has_wiki=false` and `has_projects=false`.
- [x] Bootstrap a mirror of the Home Assistant Homematic IP Cloud integration.
- [x] Make upstream sync concurrency-safe: scheduled/manual runs are serialized and rebase before pushing. **Review:** automatic push-triggered sync was removed after the initial race. The separate CI workflow handles pushes. Project-owned proxy patches still require the overlay mechanism below.
- [x] Add automated tests for the sync script, domain rewrite, manifest validation, and upstream layout drift. **Review:** CI passed on Python 3.14. Tests cover domain rewrite, invalid/missing upstream files, exact constant layout, overlay application, and JSON validation.
- [ ] Add license attribution for the Homematic IP Python dependency and preserve upstream file notices.
- [x] Pin sync to stable Home Assistant Core 2026.12.3 and record the exact upstream commit. **Review:** Confirmed against the official stable channel manifest; Raspberry Pi 5 64-bit and default stable both report 2026.12.3.
- [x] Add CI for linting, unit tests, and Home Assistant integration validation. **Review:** Added hassfest, Ruff (including security rules), yamllint, actionlint, ShellCheck, Hadolint and the Home Assistant App linter. Formatting and typing checks remain separate follow-up work.

## 1. Current Home Assistant Apps presentation

- [x] Migrate the WARP container from the legacy addons folder to apps/warp_gateway.
- [x] Add app-level README.md, DOCS.md, and CHANGELOG.md.
- [x] Add the required root repository.yaml with repository name, URL and maintainer.
- [x] Add the official My Home Assistant repository-add badge to the root README.
- [x] Add the direct My Home Assistant app-page badge using the verified Supervisor repository ID.
- [x] Add a HACS custom-repository button to the root README.
- [x] Pin app minimum Core version to 2026.12.3, the latest stable Core verified on 2026-12-23.
- [x] Add official-format 128×128 PNG app icon. **Review:** PNG asset committed and app validator checks its presence.
- [x] Add official-format 250×100 PNG app logo. **Review:** PNG asset committed and app validator checks its presence. A refreshed scalable SVG brand mark is used by the repository README, and the Home Assistant app-store PNG assets have also been regenerated at the required 128×128 icon and 250×100 logo dimensions.
- [x] Add English and German translations for the app configuration option.
- [ ] Review AppArmor profile and security rating on a real HAOS host.
- [ ] Validate the app manifest against the current Supervisor schema and test install on HAOS.
- [ ] Publish a multi-architecture GHCR image and release workflow after runtime validation.

## 2. Architecture and threat model

- [x] Specify gateway reconnect and diagnostic entity requirements.
- [x] Review Cloudflare's official Linux package, ARM64 support, and client-mode documentation. **Review:** Cloudflare's headless client is used; local proxy mode is not used.
- [x] Review the exact Homematic IP transport implementation, including REST, WebSocket, registration, and reconnect paths. **Review:** REST and initial/recovery lookup use the dedicated HTTPX2 client; WebSocket uses a per-entry aiohttp proxy adapter.
- [x] Document trust boundaries, secrets, exposed ports, DNS, IPv4/IPv6, and failure modes in ADR-0004.
- [x] Keep proxy transport per config entry. No global HTTP client mutation, environment proxy, host route, or host DNS changes.
- [ ] Prove the proxy is reachable only from the intended Home Assistant app network on HAOS.
- [ ] Prove fail-closed behaviour with packet captures for IPv4, IPv6, DNS, WARP disconnect and process crash.

## 3. WARP Home Assistant App

- [x] Implement isolated Cloudflare headless client bootstrap using cloudflare-mesh.
- [x] Implement authenticated HTTP CONNECT proxy with Homematic host/port allowlist.
- [x] Add an unprivileged proxy UID and IPv4/IPv6 owner-based egress firewall.
- [x] Keep host networking disabled and app host-port mappings unpublished.
- [x] Add private API token handling and app-private WARP registration storage.
- [x] Add authenticated GET /api/v1/status with WARP state, proxy health, egress IP, country, colo and latency.
- [x] Add authenticated POST /api/v1/reconnect with serialized operations and five-minute cooldown.
- [x] Verify egress after reconnect and explicitly report whether the observed IP changed.
- [x] Build app images successfully for amd64 and aarch64 in GitHub Actions. **Review:** Image build success only; no HAOS runtime or packet-capture validation yet.
- [ ] Install and test the app on HAOS Raspberry Pi 5.
- [ ] Validate WARP daemon, D-Bus, CloudflareWARP interface and local WARP DNS stub on-device.
- [x] Derive the Supervisor repository ID and set the matching internal app hostname as the integration default. **Review:** ID d8576d56 is SHA-1-derived from the canonical repository URL; actual DNS resolution remains a live HAOS test.
- [ ] Verify app-to-app hostname resolution from Home Assistant Core.
- [ ] Review AppArmor profile and Supervisor security rating on a real HAOS host.
- [ ] Complete packet-capture tests proving no IPv4, IPv6 or DNS leakage when WARP is disconnected.
- [ ] Publish a multi-architecture GHCR image and release workflow only after runtime validation.

## 4. Homematic IP custom integration

- [x] Add a durable overlay/patch mechanism applied after every upstream sync. **Review:** Project-owned source overlays live outside the generated integration directory, are pinned to the exact upstream commit, and fail closed when the upstream baseline changes.
- [x] Add per-config-entry gateway hostname and API token configuration. Existing entries default to direct mode.
- [x] Route initial lookup, registration and REST requests through a dedicated HTTPX2 client when WARP mode is enabled.
- [x] Route WebSocket connections and recovery URL lookups through the same proxy.
- [x] Keep TLS verification enabled and preserve Home Assistant HTTPX defaults through create_async_httpx_client.
- [x] Fail closed when WARP mode is enabled. No automatic direct fallback is implemented.
- [x] Add English entity/configuration translations and an options flow.
- [x] Implement the per-config-entry Use WARP proxy switch. Off selects direct Homematic IP Cloud; On selects proxy-only.
- [x] Add temporary proxy mode with a configurable duration. Default 60 minutes; 0 means no automatic expiry. Expiry is persisted and restored after restart.
- [x] Add a Reconnect WARP button and status entities.
- [ ] Test config flow, reauthentication, REST, WebSocket, recovery lookup, unload/reload and session cleanup against HA Core 2026.12.3.
- [ ] Verify app hostname and token configuration on the target HAOS installation.
- [ ] Test timer persistence, manual Off, persistent mode, rapid toggles and restart behaviour.

## 5. Home Assistant entities and diagnostics

- [x] Add WARP tunnel connected and proxy healthy binary sensors.
- [x] Add binary sensor showing whether the last reconnect changed the egress IP.
- [x] Add binary sensor showing whether this config entry currently selects WARP.
- [x] Add egress IP, country, colo, last reconnect, reconnect count, reconnect cooldown and proxy latency sensors.
- [x] Add selected transport mode, proxy expiry and remaining-time sensors.
- [x] Add WARP reconnect button and configurable proxy duration number.
- [ ] Add independent IPv4 and IPv6 egress sensors.
- [ ] Add tunnel uptime and reconnect-result detail where measurable.
- [x] Add an allowlist of WARP diagnostic fields. API token, WARP registration data, Homematic auth tokens and full request URLs are not returned. **Review:** Runtime diagnostic output still needs an HA test.

## 6. Tests and security validation

- [x] Unit-test proxy authentication, allowed host/port combinations, suffix confusion and private-IP rejection.
- [x] Unit-test WARP status parsing, including the Disconnected/Connected substring regression.
- [x] Run the App metadata, translation, Python compile, shell syntax and dual-architecture Docker build checks. **Review:** amd64 and aarch64 image builds passed on the 0.2.0-alpha1 app commit.
- [x] Unit-test management API bearer authentication, reconnect cooldown enforcement and IP-change result reporting.
- [x] Add persistence and concurrent reconnect serialization tests. **Review:** Added tests for restoring the persisted cooldown epoch and proving simultaneous reconnect requests serialize to one success plus one HTTP 429 cooldown response. CI run 281 passed.
- [x] Run a CI import smoke test against the exact Home Assistant Core 2026.12.3 and homematicip 2.23.1 dependencies. **Review:** Import of config flow, transport, entities, diagnostics and gateway modules passed.
- [ ] Test real HTTP CONNECT success, authentication failure, timeout, malformed requests and TLS verification.
- [ ] Test WebSocket handshake, proxy failure, reconnect, cancellation and session cleanup.
- [ ] Prove ordinary Home Assistant traffic does not traverse WARP.
- [ ] Prove Homematic IP traffic cannot bypass the proxy when enabled.
- [ ] Run HA config-flow, entity registry, diagnostics and unload/reload tests.
- [ ] Run HAOS packet-capture leak tests and failure/recovery tests.

## 7. Documentation and release

- [ ] Future enhancement: evaluate multiple per-entry egress profiles (WARP, user-supplied WireGuard/VPS exit, or a mobile uplink) if WARP reconnects do not yield a different IP. Keep the same fail-closed and temporary-duration semantics.

- [x] Update root README with Home Assistant and HACS install badges, proxy mode semantics, timer behaviour and current validation status.
- [x] Document app configuration, API endpoints, proxy allowlist and reconnect limitations.
- [x] Document that WARP reconnect does not guarantee a new egress IP.
- [x] Add installation badges using the official My Home Assistant link formats.
- [x] Add staged HAOS installation, upgrade and rollback instructions. **Review:** Documented a conservative first-install sequence, direct-mode baseline, staged proxy activation, rollback and recovery path; live host validation remains pending.
- [ ] Add screenshots/examples for HA entities and configuration.
- [ ] Run a staged test on a non-production Home Assistant instance.
- [ ] Create a versioned release only after all critical runtime and security tests pass.

## Review log

### 2026-12-24: Repository presentation and CI review
- Rechecked the latest repository CI run (run 51465079983): pinned upstream sync, source overlays, target-Core imports, metadata/JSON validation, compilation and unit tests all passed.
- Rechecked the latest App CI run (run 51465079885): metadata, Python, shell and gateway tests passed; both linux/amd64 and linux/arm64 image builds completed successfully.
- Added a scalable SVG logo for the repository README and regenerated the app-store icon/logo PNG assets at 128×128 and 250×100. The assets were checked for dimensions and transparency.
- Added staged installation, upgrade and rollback guidance. This is documentation only, not a substitute for the pending HAOS runtime test.
- Critical review: repository description and the Wiki/Projects feature toggles still require GitHub repository Administration settings. The connected GitHub actions available in this session support repository reads and file/issue/PR operations, but do not expose the repository-settings update endpoint. No settings change is claimed.
- Next gate remains a real HAOS Raspberry Pi 5 install, app-network reachability verification, end-to-end Homematic REST/WebSocket testing and IPv4/IPv6/DNS leak testing before release or GHCR publication.

### 2026-12-23: Gateway and integration implementation review
- Replaced the initial tunnel-only prototype with a headless Cloudflare Mesh client, an authenticated CONNECT proxy, a fixed Homematic host/port allowlist, and an unprivileged proxy process.
- Added IPv4/IPv6 owner-based OUTPUT firewall rules. DNS to external port 53 is blocked for the proxy UID; public egress is permitted only through CloudflareWARP. The app has no host network and no host port mappings.
- Added authenticated status and reconnect API endpoints. Reconnect operations are serialized, limited to one per five minutes, and report whether the public egress IP actually changed.
- Added a per-config-entry integration transport: dedicated HTTPX2 proxy client for lookup/REST/registration, proxy-aware aiohttp WebSocket handler, and proxy-aware recovery URL lookup.
- Added the Home Assistant Use WARP proxy switch, default Off, and a WARP proxy duration number. Default duration is 60 minutes; 0 disables auto-expiry. The persisted timer returns only this config entry to direct cloud access.
- Added WARP tunnel/proxy health, egress IP/country/colo, latency, last reconnect, reconnect count/cooldown, selected mode, expiry and remaining-time entities, plus a reconnect button.
- Both amd64 and aarch64 App image builds passed on the gateway implementation commit. Proxy unit tests passed.
- Critical review: no live HAOS install, runtime WARP daemon test, app-network DNS confirmation, packet-capture leak test, or full Home Assistant integration test has been completed. The code is experimental and must not be used in production until ADR-0004 acceptance criteria pass.


### 2026-12-23: Step 5 review, current Apps standards and proxy switch
- Reviewed the current Home Assistant Apps documentation for repository layout, app configuration, app presentation, publishing, and stable versions.
- Verified stable Core 2026.12.3 for Raspberry Pi 5 64-bit and the default stable channel using the official stable version manifest. 2026.12.4 is still an unreleased milestone on this date.
- Moved the app to apps/warp_gateway and added app README, DOCS, and CHANGELOG. Added official My Home Assistant repository-add and HACS repository buttons to the root README.
- Added ADR-0003: per-config-entry Use WARP proxy switch. Off = direct Homematic IP Cloud; On = proxy-only with fail-closed behaviour; default Off. Direct Cloud access is explicitly not local Access Point access.
- Added a custom 128×128 PNG icon and English/German option translations. The logo remains optional but is still planned.
- Review: presentation and repository layout migrated. AppArmor review, Supervisor schema validation, CI rerun, and live HAOS installation remain open. No proxy or switch implementation is claimed yet. No proxy or switch implementation is claimed yet.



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


## 8. Automated security maintenance (2026-12-24)

- [x] Add Dependabot for GitHub Actions, Docker base images and pinned Python CI requirements. **Review:** Weekly schedules, seven-day version-update cooldown and capped PR volume. Security updates are not delayed by Dependabot cooldown.
- [x] Pin every third-party GitHub Action used by CI to a full commit SHA and enable bot-managed refreshes. **Review:** checkout, setup-python, Docker build actions, CodeQL and Dependabot metadata action are pinned to immutable commit SHAs.
- [x] Add workflow security analysis with zizmor in pedantic mode and Python dependency vulnerability auditing with pip-audit. **Review:** New scheduled and PR-triggered workflow. CI, app and lint tool requirements are audited. CI-only Home Assistant transitive dependency advisories are narrowly allowlisted and documented in docs/security-exceptions.md; new findings still fail the audit.
- [x] Add weekly CodeQL analysis for Python and PR/push scanning.
- [x] Add Dependabot auto-merge for GitHub Actions patch/minor updates only, after CI reports success. **Review:** Uses pull_request_target without checking out or executing PR code; does not auto-merge Home Assistant, homematicip, Docker, major or arbitrary code changes.
- [x] Ensure merged dependency PR branches are deleted automatically. **Review:** gh pr merge --delete-branch plus repository-level delete_branch_on_merge already enabled.
- [x] Remove accidentally tracked Python bytecode and add repository ignore rules.
- [x] Remove published Home Assistant App host-port mappings; keep the management API and CONNECT proxy app-network-only. **Review:** config no longer declares host ports; watchdog targets the internal app port.
- [ ] Enable GitHub Dependabot alerts and security updates in repository Settings. **Review:** Dependabot version-update configuration is committed. The security-alert/security-fix switches cannot be verified or changed through the connected GitHub actions. The custom auto-merge workflow merges eligible PRs directly after CI and does not depend on GitHub's Allow auto-merge setting.
- [ ] Verify branch protection requires the CI/security checks and confirm whether any review requirement exists. Do not bypass branch protection or required checks.
- [x] Run new security workflows and remediate any findings before considering this project production-ready. **Review:** Security workflow run 27, CI run 232 and CodeQL run 26 all passed. App validation and both amd64/aarch64 builds passed in App build run 71. The pip audit's five unique upstream Home Assistant test-environment advisory IDs are narrowly documented in docs/security-exceptions.md; no other findings remain.


### 2026-12-24 security automation review

- GitHub Actions are pinned to full commit SHAs; checkout credentials are not persisted; workflow permissions default to empty and are granted per job.
- zizmor pedantic audit passed. One intentionally ignored dangerous-trigger rule is documented in the Dependabot merge workflow; that workflow never checks out or executes pull-request code.
- pip-audit passed after documenting five unique advisories in transitive dependencies of the Home Assistant Core CI test environment. The exception list is narrow and must be reviewed when the pinned Core version changes.
- CodeQL Python analysis passed.
- CI import, overlay, metadata, compilation and unit tests passed.
- Home Assistant App metadata, shell checks, gateway tests and linux/amd64 plus linux/arm64 builds passed.
- Repository metadata was independently rechecked: description populated, Wiki and Projects disabled, delete-branch-on-merge enabled.
- No repository rulesets were returned. The legacy branch-protection endpoint is not readable by the connected GitHub integration, so any required-review rule could not be verified. The auto-merge workflow does not bypass such a rule.
- Remaining security gates: enable Dependabot security alerts/security updates; confirm branch protection and required status checks; complete HAOS runtime, AppArmor and packet-capture leak tests.


### 2026-12-24: Home Assistant-native validation and linting

- [x] Add Home Assistant hassfest validation for the custom integration on every push and pull request. **Review:** The first run exposed stale upstream documentation metadata, a pinned Core dependency, and a missing custom translation file. Fixed these in durable overlays: custom docs/issue tracker/codeowners, minimum homematicip requirement, and translations/en.json.
- [x] Add Hadolint for the gateway Dockerfile and retain the dedicated Home Assistant App metadata validator. **Review:** The upstream App-linter action was tested but its GHCR image pull was denied in Actions, so it was removed rather than leaving a failing dependency.
- [x] Add ShellCheck for all three S6 service entrypoints. **Review:** Kept bash -n checks as well; ShellCheck adds static shell analysis.
- [x] Add Ruff with security lint rules, yamllint and actionlint. **Review:** Tool versions are pinned in requirements-lint.txt; actionlint is installed at an exact version.
- [x] Include lint tooling in pip-audit and Dependabot coverage.
- [ ] Evaluate formatting and type checking after the first lint run. Do not introduce broad formatting churn into the mirrored upstream integration.
- [ ] Evaluate HACS Marketplace eligibility separately. The repository combines a custom integration with a Home Assistant OS App; current Marketplace guidance says repositories containing Home Assistant OS Apps are not accepted as Marketplace entries. Keep custom-repository support distinct from Marketplace submission.

### 2026-12-24: Installability roadmap and readiness audit
- Added the north-star release objective and explicit G0–G5 gates for reproducible dependencies, CI/security, HAOS installation, integration transport, network isolation, and controlled alpha testing.
- Added a concrete definition of "ready for user testing" and P0–P3 execution order. Optional egress profiles and UI polish are deferred until the first usable alpha.
- Confirmed the integration manifest currently uses `homematicip>=2.23.1`; it does not yet consume `JavanXD/homematicip-rest-api`. Fork integration is deliberately gated on a tested immutable commit and accepted fork tests.
- Confirmed the gateway App remains `stage: experimental`, supports aarch64/amd64, and currently builds from source on the HA host. GHCR publishing is intentionally deferred.
- Reviewed the staged HAOS guide. It is a useful procedure but explicitly assumes runtime checks that have not yet been performed.
- CI status at review: recent runs were repeatedly cancelled by subsequent rapid commits. Run 51578630607 and run 51578793082 failed at the Home Assistant hassfest step; all later steps were skipped. The exact hassfest diagnostic was not available from the connected GitHub run metadata. A newer run for commit `45ed6205bb8ee6dbdfe8d379fc86478a1d4c00fd` was queued at the time of this review and is not counted as passing.
- Upstream sync run 51578757186 completed successfully for commit `58a35e406a153fb46c09d879c2f2aa402aa53ff1`. This validates the sync workflow only, not HAOS runtime.
- No real HAOS Raspberry Pi 5 installation, app-network DNS/connectivity check, end-to-end REST/WebSocket test, or packet-capture leak test has been evidenced. **Release readiness remains NOT READY.**
- Next actions: obtain the full hassfest diagnostic from Actions logs, fix and rerun all checks on one stable commit; then validate the app on the actual HAOS host before considering an install candidate.


## Review log: hassfest manifest-order failure (2026-12-24)

- [x] Retrieved the full failed CI job log for run 51578793082. **Finding:** upstream sync and project overlays completed successfully; Home Assistant hassfest rejected `custom_components/homematicip_cloud_warp/manifest.json` because keys after `domain` and `name` were not alphabetical. This is a deterministic project overlay defect, not a Home Assistant runtime or dependency failure.
- [x] Reordered the project-owned source manifest at `patches/homeassistant-integration/files/manifest.json` so its first two keys are `domain`, `name`, followed by alphabetical keys. This is the source of truth copied over the upstream manifest during CI.
- [x] Added a regression test that reads the tracked overlay manifest and enforces hassfest key ordering.
- [ ] Verify the new main-branch CI run passes hassfest and all subsequent steps on one SHA. Do not mark the CI gate complete until the full run finishes.
- [ ] Re-run the remaining integration, App build, CodeQL and security checks after the fix; current release remains NOT READY FOR USER INSTALLATION.


### 2026-12-24: Static analysis and reconnect concurrency review

- [x] Fix the three Home Assistant hassfest findings in the durable source overlays. **Review:** Custom documentation and issue-tracker URLs, Home Assistant-compatible minimum dependency requirement, sorted manifest keys and custom translations are now applied after upstream sync. Hassfest passed in CI run 281.
- [x] Add an explicit Ruff security-rule set, yamllint and actionlint. **Review:** Ruff, YAML validation and GitHub Actions syntax validation all passed in CI run 281. Ruff caught one unused test variable, which was removed.
- [x] Add ShellCheck and Hadolint to the App validation workflow. **Review:** App validation passed in App build run 94. ShellCheck findings were reviewed: Bash dialect is declared for S6 scripts, firewall rules are parsed into arrays instead of unsafe unquoted word splitting, and cleanup's indirect EXIT-trap invocation is documented. Hadolint's DL3008 is narrowly ignored because Debian security updates intentionally follow current Trixie repository versions; pipefail is enabled for piped commands.
- [x] Add persistence and concurrent reconnect tests. **Review:** CI run 281 passed, including state restoration and concurrent reconnect serialization/cooldown tests.
- [x] Upgrade pinned checkout, setup-python and Docker build actions to current Node 24-compatible releases and immutable commit SHAs. **Review:** Dependabot remains responsible for refreshing these pins; security workflow passed.
- [x] Re-run workflow and dependency security checks after the new tooling was added. **Review:** Security analysis run 76 passed; CodeQL run 75 passed.
- [ ] Complete the multi-architecture App image build. **Review:** App build run 94 passed validation and linux/amd64; linux/arm64 was still running at the last check.
- [ ] Add a formatter check and a practical type-checking baseline without reformatting mirrored upstream code.
- [ ] Complete live HAOS installation, AppArmor review and packet-capture acceptance tests. These require the actual Raspberry Pi 5 host and cannot be proven by GitHub-hosted CI.
