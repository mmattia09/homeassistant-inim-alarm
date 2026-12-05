"""Tests for how panel outputs are exposed (buttons vs switches)."""

from __future__ import annotations

from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import (
    DEVICE_ID,
    USER_CODE,
    ZONE_BISTABLE_OUTPUT,
    ZONE_INPUT,
    ZONE_PULSE_OUTPUT,
)


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, er.RegistryEntry]:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    return {
        (e.domain, e.unique_id): e
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
    }


async def test_outputs_are_split_by_monostable_time(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_api: dict[str, AsyncMock]
) -> None:
    """Pulse outputs get a button, bistable outputs a switch, never both."""
    entities = await _setup(hass, config_entry)

    pulse = f"{DEVICE_ID}_output_{ZONE_PULSE_OUTPUT}"
    bistable = f"{DEVICE_ID}_output_{ZONE_BISTABLE_OUTPUT}"

    assert ("button", pulse) in entities
    assert ("switch", pulse) not in entities
    assert ("switch", bistable) in entities
    assert ("button", bistable) not in entities

    # Outputs are commands, so they never get a bypass switch
    assert ("switch", f"{DEVICE_ID}_bypass_{ZONE_PULSE_OUTPUT}") not in entities
    assert ("switch", f"{DEVICE_ID}_bypass_{ZONE_BISTABLE_OUTPUT}") not in entities
    # Sensor zones keep their bypass switch
    assert ("switch", f"{DEVICE_ID}_bypass_{ZONE_INPUT}") in entities


async def test_pulse_button_sends_one_activation(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_api: dict[str, AsyncMock]
) -> None:
    """Pressing the button activates the output once with the user code."""
    entities = await _setup(hass, config_entry)
    entity_id = entities[("button", f"{DEVICE_ID}_output_{ZONE_PULSE_OUTPUT}")].entity_id

    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id}, blocking=True
    )

    mock_api["set_output"].assert_awaited_once_with(
        DEVICE_ID, ZONE_PULSE_OUTPUT, USER_CODE, on=True
    )


async def test_bistable_switch_turns_on_and_off(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_api: dict[str, AsyncMock]
) -> None:
    """The bistable output switch drives set_output on and off."""
    entities = await _setup(hass, config_entry)
    entity_id = entities[("switch", f"{DEVICE_ID}_output_{ZONE_BISTABLE_OUTPUT}")].entity_id

    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": entity_id}, blocking=True
    )
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": entity_id}, blocking=True
    )

    calls = [c.kwargs.get("on", c.args[3] if len(c.args) > 3 else None)
             for c in mock_api["set_output"].await_args_list]
    assert calls == [True, False]
