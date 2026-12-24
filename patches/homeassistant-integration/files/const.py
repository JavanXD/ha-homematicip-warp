"""Constants for the HomematicIP Cloud integration."""

from homematicip.base.enums import DeviceType, FunctionalChannelType

from homeassistant.const import Platform

DOMAIN = "homematicip_cloud_warp"
WARP_EGRESS_ID_PREFIX = f"{DOMAIN}:warp"

PLATFORMS = [
    Platform.ALARM_CONTROL_PANEL,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CLIMATE,
    Platform.COVER,
    Platform.EVENT,
    Platform.FAN,
    Platform.LIGHT,
    Platform.LOCK,
    Platform.SENSOR,
    Platform.NUMBER,
    Platform.SIREN,
    Platform.SWITCH,
    Platform.VALVE,
    Platform.WEATHER,
]

MODE_AWAY = "away"
MODE_HOME = "home"
SIGNAL_ARMING_BLOCKED = f"{DOMAIN}_arming_blocked_{{}}"

CONF_ACCESSPOINT = "accesspoint"
CONF_AUTHTOKEN = "authtoken"
CONF_USE_WARP_PROXY = "use_warp_proxy"
CONF_GATEWAY_HOST = "gateway_host"
CONF_API_TOKEN = "api_token"
CONF_PROXY_DURATION = "proxy_duration"
CONF_PROXY_EXPIRES_AT = "proxy_expires_at"

DEFAULT_GATEWAY_HOST = "d8576d56-homematicip-warp-gateway"
DEFAULT_PROXY_DURATION = 60

HMIPC_NAME = "name"
HMIPC_HAPID = "hapid"
HMIPC_AUTHTOKEN = "authtoken"
HMIPC_PIN = "pin"
HMIPC_CLIENT_ID = "client_id"

SWITCH_CHANNEL_TYPES = (
    FunctionalChannelType.SWITCH_CHANNEL,
    FunctionalChannelType.SWITCH_MEASURING_CHANNEL,
    FunctionalChannelType.MULTI_MODE_INPUT_SWITCH_CHANNEL,
)

# these carry a switch channel, but their entity is a light
LIGHT_OWNED_DEVICE_TYPES = (
    DeviceType.BRAND_SWITCH_NOTIFICATION_LIGHT,
    DeviceType.BRAND_SWITCH_MEASURING,
)
