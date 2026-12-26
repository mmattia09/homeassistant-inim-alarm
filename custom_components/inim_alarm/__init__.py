"""The INIM Alarm integration."""

from __future__ import annotations

import logging
from datetime import timedelta

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import InimApi, InimApiError, InimAuthError
from .const import (
    ATTR_DEVICE_ID,
    ATTR_SCENARIO_ID,
    ATTR_ZONE_ID,
    CONF_AREA_SCENARIOS,
    CONF_ARM_AWAY_SCENARIO,
    CONF_ARM_HOME_SCENARIO,
    CONF_AWAY_ONLY_AREAS,
    CONF_BRAND,
    CONF_DISARM_SCENARIO,
    CONF_ENABLE_SIA,
    CONF_REQUEST_POLL_INTERVAL,
    CONF_REQUEST_POLL_SCHEDULE,
    CONF_REQUIRE_CODE_TO_DISARM,
    CONF_SCAN_INTERVAL,
    CONF_SIA_ACCOUNT,
    CONF_SIA_PORT,
    CONF_USER_CODE,
    DEFAULT_BRAND,
    DEFAULT_REQUEST_POLL_INTERVAL_SECONDS,
    DEFAULT_SIA_PORT,
    DOMAIN,
    PLATFORMS,
    REQUEST_POLL_ISSUE_PREFIX,
    SERVICE_ACTIVATE_SCENARIO,
    SERVICE_BYPASS_ZONE,
)
from .coordinator import InimConfigEntry, InimDataUpdateCoordinator, InimRuntimeData
from .schedule import parse_schedule
from .sia_server import async_start_sia_server

_LOGGER = logging.getLogger(__name__)

# The integration is set up from the UI only
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

DEFAULT_SCAN_INTERVAL_SECONDS = 30
# When SIA-IP is active, polling is only a fallback for state reconciliation
SIA_FALLBACK_SCAN_INTERVAL_SECONDS = 300

SERVICE_BYPASS_ZONE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): cv.positive_int,
        vol.Required(ATTR_ZONE_ID): cv.positive_int,
        vol.Optional("bypass", default=True): cv.boolean,
        vol.Optional("user_code"): cv.string,
    }
)

SERVICE_ACTIVATE_SCENARIO_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): cv.positive_int,
        vol.Required(ATTR_SCENARIO_ID): vol.Coerce(int),
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the integration services once, independently of entries."""
    _async_register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: InimConfigEntry) -> bool:
    """Set up INIM Alarm from a config entry."""
    api = InimApi(
        username=entry.data[CONF_USERNAME],
        password=entry.data[CONF_PASSWORD],
        session=async_get_clientsession(hass),
        brand=entry.data.get(CONF_BRAND, DEFAULT_BRAND),
    )

    try:
        await api.authenticate()
    except InimAuthError as err:
        raise ConfigEntryAuthFailed(f"Authentication failed: {err}") from err
    except InimApiError as err:
        raise ConfigEntryNotReady(f"Failed to connect: {err}") from err

    sia_enabled = bool(entry.options.get(CONF_ENABLE_SIA) or entry.data.get(CONF_ENABLE_SIA))
    scan_interval_seconds = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_SECONDS)
    if sia_enabled and scan_interval_seconds <= DEFAULT_SCAN_INTERVAL_SECONDS:
        # SIA-IP provides real-time local updates, polling is just a fallback
        scan_interval_seconds = SIA_FALLBACK_SCAN_INTERVAL_SECONDS
        _LOGGER.info(
            "SIA-IP enabled: polling interval raised to %ds (fallback only)",
            scan_interval_seconds,
        )

    # RequestPoll is throttled separately: INIM Cloud rate-limits it
    request_poll_interval_seconds = entry.options.get(
        CONF_REQUEST_POLL_INTERVAL, DEFAULT_REQUEST_POLL_INTERVAL_SECONDS
    )
    request_poll_schedule = parse_schedule(entry.options.get(CONF_REQUEST_POLL_SCHEDULE, []))
    if request_poll_schedule:
        # RequestPoll is sent during a state read, so reads must be at least as
        # frequent as the shortest interval in the schedule
        shortest = min(period.interval for period in request_poll_schedule)
        scan_interval_seconds = min(scan_interval_seconds, int(shortest.total_seconds()))

    coordinator = InimDataUpdateCoordinator(
        hass,
        entry,
        api,
        timedelta(seconds=scan_interval_seconds),
        request_poll_interval=timedelta(seconds=request_poll_interval_seconds),
        request_poll_schedule=request_poll_schedule,
    )
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = InimRuntimeData(
        api=api,
        coordinator=coordinator,
        options={
            CONF_SCAN_INTERVAL: scan_interval_seconds,
            CONF_REQUEST_POLL_INTERVAL: request_poll_interval_seconds,
            # User code from entry.data (setup) with fallback to options (legacy)
            CONF_USER_CODE: entry.data.get(
                CONF_USER_CODE, entry.options.get(CONF_USER_CODE, "")
            ),
            # Check codes entered in HA against the user code when disarming
            CONF_REQUIRE_CODE_TO_DISARM: entry.options.get(CONF_REQUIRE_CODE_TO_DISARM, True),
            # Optional scenario mapping for the main panel (empty = use InsertAreas)
            CONF_ARM_AWAY_SCENARIO: entry.options.get(CONF_ARM_AWAY_SCENARIO),
            CONF_ARM_HOME_SCENARIO: entry.options.get(CONF_ARM_HOME_SCENARIO),
            CONF_DISARM_SCENARIO: entry.options.get(CONF_DISARM_SCENARIO),
            CONF_AWAY_ONLY_AREAS: entry.options.get(CONF_AWAY_ONLY_AREAS, []),
            CONF_AREA_SCENARIOS: entry.options.get(CONF_AREA_SCENARIOS, {}),
        },
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Start WebSocket for real-time updates
    await coordinator.async_start_websocket()

    if sia_enabled:
        sia_port = (
            entry.options.get(CONF_SIA_PORT)
            or entry.data.get(CONF_SIA_PORT)
            or DEFAULT_SIA_PORT
        )
        sia_account = entry.options.get(CONF_SIA_ACCOUNT) or entry.data.get(CONF_SIA_ACCOUNT)
        try:
            entry.runtime_data.sia_server = await async_start_sia_server(
                hass, coordinator, sia_port, sia_account or None
            )
            _LOGGER.info("SIA-IP server started on port %s", sia_port)
        except OSError as err:
            _LOGGER.error("Failed to start SIA-IP server on port %s: %s", sia_port, err)

    entry.async_on_unload(entry.add_update_listener(async_update_options))
    return True


async def async_update_options(hass: HomeAssistant, entry: InimConfigEntry) -> None:
    """Reload the entry when its options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: InimConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        data = entry.runtime_data
        await data.coordinator.async_stop_websocket()
        if data.sia_server:
            data.sia_server.close()
            await data.sia_server.wait_closed()
            _LOGGER.info("SIA-IP server stopped")
        await data.api.close()
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: InimConfigEntry) -> None:
    """Remove the rate-limit repair issues when the entry is deleted."""
    issue_registry = ir.async_get(hass)
    for domain, issue_id in list(issue_registry.issues):
        if domain == DOMAIN and issue_id.startswith(REQUEST_POLL_ISSUE_PREFIX):
            ir.async_delete_issue(hass, DOMAIN, issue_id)


def _entry_for_device(hass: HomeAssistant, device_id: int) -> InimConfigEntry:
    """Return the loaded config entry that owns the given INIM device."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is not ConfigEntryState.LOADED:
            continue
        if entry.runtime_data.coordinator.get_device(device_id):
            return entry
    raise ServiceValidationError(f"No loaded INIM panel with device id {device_id}")


@callback
def _async_register_services(hass: HomeAssistant) -> None:
    """Register the INIM Alarm services."""

    async def handle_bypass_zone(call: ServiceCall) -> None:
        """Bypass or reinstate a zone on the panel that owns the device id."""
        device_id = call.data[ATTR_DEVICE_ID]
        zone_id = call.data[ATTR_ZONE_ID]
        bypass = call.data["bypass"]
        data = _entry_for_device(hass, device_id).runtime_data

        user_code = call.data.get("user_code") or data.options.get(CONF_USER_CODE, "")
        if not user_code:
            raise ServiceValidationError(
                "No user code: set it in the integration or pass user_code"
            )

        try:
            await data.api.bypass_zone(device_id, zone_id, user_code, bypass)
        except InimApiError as err:
            raise HomeAssistantError(f"Failed to bypass zone {zone_id}: {err}") from err
        await data.coordinator.async_request_refresh()

    async def handle_activate_scenario(call: ServiceCall) -> None:
        """Activate a scenario on the panel that owns the device id."""
        device_id = call.data[ATTR_DEVICE_ID]
        scenario_id = call.data[ATTR_SCENARIO_ID]
        data = _entry_for_device(hass, device_id).runtime_data

        try:
            await data.api.activate_scenario(device_id, scenario_id)
        except InimApiError as err:
            raise HomeAssistantError(
                f"Failed to activate scenario {scenario_id}: {err}"
            ) from err
        _LOGGER.info("Activated scenario %s on device %s", scenario_id, device_id)
        await data.coordinator.async_request_refresh()

    hass.services.async_register(
        DOMAIN, SERVICE_BYPASS_ZONE, handle_bypass_zone, schema=SERVICE_BYPASS_ZONE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ACTIVATE_SCENARIO,
        handle_activate_scenario,
        schema=SERVICE_ACTIVATE_SCENARIO_SCHEMA,
    )
