# Roadmap and TODO

This file is the source of truth for project progress. Completed items are struck through and include a review note. Do not mark an item complete until its acceptance criteria have been checked.

## North-star objective: installable and verifiably safe HAOS release

**Goal:** Deliver a repeatably installable Home Assistant OS App plus a separately distributable integration that routes only Homematic IP Cloud traffic through an isolated Cloudflare Mesh/WARP tunnel, fails closed when the proxy path is unhealthy, survives normal restarts/upgrades, and can be rolled back without losing direct-mode access.

**Current release state: NOT READY FOR USER INSTALLATION.** CI and image builds are not substitutes for HAOS runtime, app-network, end-to-end Homematic REST/WebSocket, or packet-capture leak validation. The combined repository also cannot be installed as a Marketplace integration on Home Assistant 2026.11+, so a separate integration repository remains a distribution blocker.

## P0: Make both components installable and functional

- [x] Replace interactive WARP registration with Cloudflare Mesh connector enrollment. The app now requires a Mesh node connector token and persists enrollment across restarts. Source: Cloudflare's current headless Mesh deployment guide.
- [x] Separate the Mesh connector token from the local proxy/API token. They have different trust boundaries and must not be reused.
- [x] Pin Cloudflare Mesh to stable Linux client 2026.9.3927.0. Verify package availability in both amd64 and arm64 image builds.
- [x] Add a deterministic integration-only repository packager and a manual publisher workflow. The snapshot contains only custom_components/homematicip_cloud_warp, HACS metadata, documentation, license notices, focused tests and CI. It explicitly excludes the Home Assistant App.
- [ ] Create the empty public repository JavanXD/homematicip-cloud-warp and add a fine-grained PAT as the INTEGRATION_REPO_TOKEN Actions secret. The connected GitHub tool cannot create new repositories.
- [ ] Run the publish-integration workflow, then verify the target repository passes HACS/Marketplace validation and can be installed from Home Assistant Marketplace.
- [ ] Verify the App repository installs and the app config schema accepts Mesh token, API token and TOS acknowledgement.
- [ ] Verify app first boot, Cloudflare Mesh connector registration, CloudflareWARP interface, authenticated proxy and management API on HAOS.
- [ ] Verify integration direct mode, proxy mode, REST, initial lookup, registration, WebSocket, recovery lookup and reauthentication against a live HAOS host.
- [ ] Verify WARP disconnect, proxy crash, DNS failure, IPv4/IPv6 routing and fail-closed behaviour with packet captures.
- [ ] Only after runtime validation, publish a versioned alpha with tested Core/App/integration compatibility and rollback instructions.

## P1: Source, dependency and update safety

- [ ] Decide and document how the Homematic library fork is consumed. The production integration manifest intentionally retains homematicip>=2.23.1 because hassfest rejects an exact pin for a package Home Assistant manages. CI separately pins homematicip==2.24.0 for the target Core test environment.
- [ ] Do not switch production manifest to the library fork until upstream compatibility, complete test coverage and HAOS runtime are accepted.
- [x] Add scheduled Home Assistant Core stable-release detection, a reviewed-pin gate, deterministic sync/overlay tests and full CI validation on a dedicated candidate branch. The workflow never pushes upstream code directly to main and never auto-merges runtime changes.
- [ ] Add a parallel scheduled upstream check for the Homematic library fork, generating a reviewed update PR rather than pushing untested code.
- [x] Keep CI fork-compatibility testing pinned to an immutable library commit.
- [x] Add security automation: CodeQL, pip-audit, Zizmor, actionlint, Dependabot cooldown and narrowly scoped auto-merge for tooling-only patch/minor updates after checks pass.

## P2: Integration reliability and regression coverage

- [ ] Add deterministic tests for config flow, direct-mode compatibility, proxy-mode selection, reauthentication, REST, WebSocket, recovery lookup, timer persistence, unload/reload and session cleanup.
- [ ] Add regression coverage for proxy 407/502, connect timeout, gateway restart, WARP disconnect, DNS failure, WebSocket handshake 429 and request cancellation.
- [ ] Verify timer expiry, restart restoration, manual Off, persistent mode, rapid toggles and concurrent reloads.
- [ ] Verify diagnostics/entities never expose API tokens, Mesh connector tokens, Homematic auth tokens or sensitive full URLs.

## P3: App hardening and release

- [x] Remove direct private-network egress exceptions from the unprivileged proxy UID. Its firewall now permits only loopback and CloudflareWARP, with a default REJECT; stale chains with extra ACCEPT rules are rebuilt behind a temporary fail-safe REJECT rule. Unit regression test added.
- [ ] Review AppArmor profile, capabilities, device access and Supervisor security rating; justify NET_ADMIN and /dev/net/tun.
- [x] Add a proxy startup DNS guard: only Cloudflare One Client local resolver addresses are accepted in /etc/resolv.conf; Docker, router and public DNS fallbacks keep the proxy stopped. Unit tests cover IPv4, IPv6, malformed and fallback resolver configurations.
- [ ] Verify app-to-app DNS and management API reachability from Home Assistant Core.
- [ ] Verify first boot, TOS acceptance, Mesh token handling, D-Bus, WARP daemon, TUN interface, firewall, S6 supervision, restart and cold backup/restore.
- [ ] Verify proxy accepts only intended Homematic destinations and that local management/proxy ports are not exposed to the host LAN.
- [ ] Publish immutable multi-architecture images with provenance/SBOM and vulnerability scan only after HAOS runtime and leak tests pass.
- [ ] Keep App stage experimental until all previous gates pass.

## Known distribution constraint

Home Assistant 2026.11+ Marketplace refuses a repository containing Home Assistant OS Apps. The App remains in this repository. The integration must live in a separate repository containing only the integration, HACS metadata, documentation, release metadata and CI. Do not add a misleading HACS/Marketplace button to this combined repository.

## Latest implementation review

- Main app and integration CI previously passed, including ARM64 and amd64 image builds.
- The gateway previously installed cloudflare-mesh but called the legacy registration new flow. It now uses the documented Cloudflare Mesh connector new TOKEN flow.
- App configuration now requires two separate password fields: mesh_token for Cloudflare enrollment and api_token for local app/integration authentication.
- Cloudflare Mesh stable client is pinned to 2026.9.3927.0.
- The proxy UID previously had unnecessary direct egress exceptions for RFC1918, CGNAT, link-local and IPv6 ULA networks. These exceptions are removed; the firewall validator now requires exactly five expected rules and rebuilds the chain fail-closed if any unexpected rule is present.
- Proxy startup now checks that /etc/resolv.conf contains only Cloudflare One Client's documented local DNS resolver addresses. A non-WARP fallback prevents the proxy from starting.
- No real HAOS installation or live Homematic traffic has been verified. This project remains experimental and not ready for user installation.
