# Staged Home Assistant OS installation and rollback

> **Experimental software.** Use a non-production Home Assistant OS installation first. The current CI proves source imports, unit tests and container image builds. It does not prove that WARP starts correctly on your HAOS host or that traffic cannot leak around the tunnel.

## Preconditions

- Home Assistant OS with Supervisor, running on a supported 64-bit architecture.
- Home Assistant Core 2026.12.3 or newer, subject to the app's manifest minimum.
- A working backup of Home Assistant, including app data.
- Console or SSH access to the HAOS host for recovery.
- A Homematic IP Cloud integration already working in direct mode.
- Acceptance of Cloudflare's consumer WARP Terms of Service.

Do not perform the first installation while depending on this integration for heating, alarms or other safety-critical automations.

## 1. Capture a known-good baseline

1. Create a full Home Assistant backup and confirm that it is available for restore.
2. Confirm that the existing Homematic IP integration is loaded and devices update in **direct** mode.
3. Record the current integration configuration and note a few devices whose state changes can be observed.
4. Keep the integration's **Use WARP proxy** switch Off throughout gateway installation.

## 2. Install the gateway app

1. Add this repository to Home Assistant using the **Add repository** button in the project README.
2. Refresh the app store and install **Homematic IP WARP Gateway**.
3. Generate a unique API token on a trusted machine:

   ```sh
   openssl rand -hex 32
   ```

4. In the app configuration, set `api_token` to that value and set `accept_tos` to `true` only after reviewing and accepting Cloudflare's Terms of Service.
5. Start the app and inspect its logs. Do not proceed if the WARP daemon, D-Bus, TUN device, firewall or proxy reports an error.
6. Confirm the app reports WARP Connected and a healthy proxy. The egress probe should return an IP address and Cloudflare location metadata.

The API token is a secret. Do not put it in screenshots, issue reports, commit history or public logs. Use the same token in the integration config flow.

## 3. Integration installation is currently blocked

This repository combines a Home Assistant OS App and a custom integration. On Home Assistant 2026.11 and later, the built-in Marketplace refuses repositories that contain Home Assistant OS Apps. The former HACS custom-repository button was removed from the README for this reason.

**Do not try to add this combined repository as a Marketplace integration.** The gateway App can be installed from the App repository, but the integration needs a separate integration-only repository before this staged procedure can continue. That split has not been completed, so the end-to-end HAOS test is not currently ready to run.

After the dedicated integration repository exists and has passed its release gates, perform these direct-mode checks:

1. Install the integration from the dedicated repository using Home Assistant Marketplace.
2. Add or reload the Homematic IP Cloud integration.
3. Keep **Use WARP proxy** Off. Existing config entries should remain direct by default.
4. In the integration options, configure the gateway host as:

   ```text
   d8576d56-homematicip-warp-gateway
   ```

5. Enter the exact API token configured in the app.
6. Save and confirm that the integration remains healthy in direct mode.

The gateway's management API is intended for app-network communication only. No host port mapping should be added.

## 4. Enable proxy mode in a controlled test

1. Set **WARP proxy duration** to 5 or 10 minutes for the first test.
2. Confirm the WARP connected and proxy healthy entities are both On.
3. Turn **Use WARP proxy** On.
4. Verify that Homematic devices continue to update and that the integration's WebSocket connection remains active.
5. Check the egress IP, country, colo, latency and proxy-mode entities.
6. Turn the switch Off again and confirm the integration returns to direct cloud access.
7. Repeat with the default 60-minute duration only after the short test passes.

A reconnect request is rate-limited to one per five minutes. It does not guarantee a different public IP. Check the egress-IP-changed entity instead of assuming rotation occurred.

## 5. Upgrade procedure

1. Create a fresh full backup before updating the app, integration or Home Assistant Core.
2. Turn **Use WARP proxy** Off and confirm direct Homematic connectivity.
3. Update one component at a time. Do not combine a Core upgrade, app upgrade and integration upgrade in one change window.
4. Start/reload the updated component while still in direct mode.
5. Confirm the gateway status, integration setup and device updates before enabling proxy mode again.
6. Repeat the short-duration proxy test before restoring the normal duration.

## 6. Rollback and recovery

If proxy mode causes failures:

1. Turn **Use WARP proxy** Off in the integration. This selects direct Homematic IP Cloud access, not local Access Point mode.
2. If the integration UI is unavailable, stop the gateway app and reload Home Assistant. The integration's default and existing configuration should remain direct unless the switch was explicitly enabled.
3. If the app fails to start, leave the integration in direct mode and inspect the app logs from the Supervisor UI.
4. If the integration remains broken, remove and re-add the custom integration in direct mode, or restore the pre-test Home Assistant backup.
5. Only uninstall the gateway app after the integration has been confirmed in direct mode.
6. Preserve the backup and logs for diagnosis. Do not publish API tokens, auth tokens or full diagnostic payloads.

## 7. Required acceptance tests before production use

This procedure is not a substitute for these outstanding tests:

- Verify app-to-app DNS and gateway API reachability on the actual HAOS host.
- Verify initial lookup, registration, reauthentication, REST requests and WebSocket traffic through the proxy.
- Verify timer expiry, restart persistence, manual Off, persistent mode and rapid switch toggles.
- Capture traffic during normal operation and while WARP is disconnected. Prove that IPv4, IPv6 and DNS cannot bypass WARP.
- Kill the proxy and WARP processes independently and prove fail-closed behaviour.
- Prove unrelated Home Assistant traffic continues to use the normal network path.
- Review AppArmor and Supervisor security rating on the target host.

Do not publish a production release or GHCR image until these acceptance tests pass.
