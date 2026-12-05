"""Tests for setup, unload and services of the INIM Alarm integration."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.inim_alarm.api import InimApiError, InimAuthError
from custom_components.inim_alarm.const import DOMAIN

from .conftest import DEVICE_ID, USER_CODE, ZONE_INPUT


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_setup_and_unload(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_api: dict[str, AsyncMock]
) -> None:
    """The entry loads with the configured brand and unloads cleanly."""
    await _setup(hass, config_entry)

    assert config_entry.state is ConfigEntryState.LOADED
    assert config_entry.runtime_data.api.brand == "1"

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_auth_failure_starts_reauth(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_api: dict[str, AsyncMock]
) -> None:
    """Rejected credentials put the entry in setup error and ask for reauth."""
    mock_api["authenticate"].side_effect = InimAuthError("Invalid username or password", 16)

    await _setup(hass, config_entry)

    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    assert any(config_entry.async_get_active_flows(hass, {"reauth"}))


async def test_bypass_service_targets_device(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_api: dict[str, AsyncMock]
) -> None:
    """The service reaches the panel owning the device id, with the user code."""
    await _setup(hass, config_entry)

    await hass.services.async_call(
        DOMAIN,
        "bypass_zone",
        {"device_id": DEVICE_ID, "zone_id": ZONE_INPUT, "bypass": True},
        blocking=True,
    )

    mock_api["bypass_zone"].assert_awaited_once_with(DEVICE_ID, ZONE_INPUT, USER_CODE, True)


async def test_service_unknown_device_is_reported(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_api: dict[str, AsyncMock]
) -> None:
    """A wrong device id is an error in the UI, not a silent log line."""
    await _setup(hass, config_entry)

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "activate_scenario", {"device_id": 999, "scenario_id": 0}, blocking=True
        )
    mock_api["activate_scenario"].assert_not_awaited()


async def test_service_api_error_is_reported(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_api: dict[str, AsyncMock]
) -> None:
    """A failing cloud call surfaces as an error to the caller."""
    await _setup(hass, config_entry)
    mock_api["activate_scenario"].side_effect = InimApiError("boom")

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN,
            "activate_scenario",
            {"device_id": DEVICE_ID, "scenario_id": 0},
            blocking=True,
        )
