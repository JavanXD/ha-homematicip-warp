# ADR-0002: Proxy isolation at the Homematic IP transport layer

- Status: accepted for implementation planning; implementation pending
- Date: 2026-12-23

## Current upstream transport findings

The mirrored Home Assistant integration and its pinned `homematicip==2.24.0` dependency have three distinct outbound paths that must be considered:

1. **REST and initial URL lookup.** Home Assistant's `hap.py` calls `ConnectionContextBuilder.build_context_async(..., httpx_client_session=get_async_client(hass))`. It also passes Home Assistant's shared `get_async_client(hass)` into `AsyncHome.init_with_context`. The library's `RestConnection` uses that injected client for REST calls. This is the global HA client and must not be modified or have proxy settings applied globally.
2. **WebSocket.** The library's `WebsocketHandler._connect` creates a new `aiohttp.ClientSession()` and calls `session.ws_connect(...)` without a proxy argument. Supplying an HTTPX proxy alone will not proxy this persistent WebSocket.
3. **Host re-lookup during recovery.** `ConnectionContext.relookup_urls_async` invokes `ConnectionUrlResolver.lookup_urls_async` without the injected HTTPX client. The URL lookup can therefore bypass the proxy during reconnect/recovery unless this path is explicitly patched.

The registration/config-flow path also creates a `RestConnection` and uses the shared HA HTTPX client, so it must be considered when proxy mode is selected before setup.

## Consequences

- A proxy patch limited to REST calls is incomplete and unsafe.
- A proxy patch limited to `AsyncHome.init_with_context` is incomplete because WebSocket and recovery lookup can bypass it.
- Changing Home Assistant's global `get_async_client(hass)`, process-wide proxy environment variables, or global `aiohttp` defaults is rejected because it can affect unrelated integrations.
- Reconnect of the WARP gateway must be separate from the Homematic WebSocket's own reconnect loop.

## Implementation direction

Prefer small per-config-entry transport adapters around the exact pinned `homematicip==2.24.0` dependency, with no global monkey-patching and no replacement of the shared `homematicip` import namespace. The implementation should:

- injecting a dedicated `httpx2.AsyncClient` into REST and URL lookup operations;
- injecting a proxy URL into the library's WebSocket `ws_connect` call;
- preserving the existing throttling, host re-lookup, heartbeat, reconnect backoff, TLS verification, and cancellation behaviour.

The vendored package must use a unique Python import namespace. Do not alias or replace the global `homematicip` module in `sys.modules`, because the stock Home Assistant integration may be installed alongside this custom integration. Keep the upstream library license and copyright notices with the vendored code.

Before implementing the vendor overlay, verify the `httpx2.AsyncClient` proxy API for the exact pinned dependency and add tests proving that REST, initial lookup, recovery re-lookup, registration, and WSS all use the dedicated proxy. The vendored source sync must be independent of the Home Assistant Core integration sync and must never overwrite project patches.

## Acceptance criteria

- [ ] No changes to Home Assistant global HTTPX/aiohttp clients or process-wide proxy environment.
- [ ] REST and initial lookup use the dedicated proxy client.
- [ ] Recovery URL lookup uses the same dedicated proxy client.
- [ ] WebSocket uses the proxy and remains connected beyond ten seconds.
- [ ] Registration flow uses the proxy when configured.
- [ ] Native `homematicip_cloud` and this custom integration can coexist without import collisions.
- [ ] Proxy failure never falls back to direct connections.
- [ ] Existing library throttling and reconnect semantics remain intact.

## Upstream references

- Home Assistant integration: https://github.com/home-assistant/core/tree/dev/homeassistant/components/homematicip_cloud
- Homematic IP library: https://github.com/hahn-th/homematicip-rest-api
- Library WebSocket handler: https://github.com/hahn-th/homematicip-rest-api/blob/master/src/homematicip/connection/websocket_handler.py
- Library connection context: https://github.com/hahn-th/homematicip-rest-api/blob/master/src/homematicip/connection/connection_context.py
- Library REST connection: https://github.com/hahn-th/homematicip-rest-api/blob/master/src/homematicip/connection/rest_connection.py
