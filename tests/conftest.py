"""Shared fixtures for INIM Alarm tests."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.inim_alarm.const import (
    CONF_BRAND,
    CONF_PASSWORD,
    CONF_USER_CODE,
    CONF_USERNAME,
    DOMAIN,
)

DEVICE_ID = 12345
USER_CODE = "1234"

# Zone ids used by the fake panel
ZONE_INPUT = 1
ZONE_PULSE_OUTPUT = 101
ZONE_BISTABLE_OUTPUT = 102


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Allow Home Assistant to load the integration from custom_components."""


def _zone(zone_id: int, zone_type: int, name: str, monost: int = 0) -> dict[str, Any]:
    """Build a zone entry shaped like an INIM Cloud GetDevicesExtended zone."""
    return {
        "ZoneId": zone_id,
        "Type": zone_type,
        "TerminalId": zone_id,
        "Name": name,
        "Areas": 1,
        "Status": 1,
        "AlarmMemory": 0,
        "TamperMemory": 0,
        "Bypassed": 0,
        "OutputOn": 0,
        "OutputValue": 0,
        "Monost": monost,
        "OutputFlags": 255 if zone_type in (3, 4) else 0,
        "Visibility": 1,
    }


def make_device() -> dict[str, Any]:
    """Return a fake panel with one sensor, one pulse and one bistable output."""
    return {
        "DeviceId": DEVICE_ID,
        "Name": "Test Panel",
        "SerialNumber": "0000000000000000",
        "ModelFamily": "CE",
        "ModelNumber": "1050",
        "FirmwareVersionMajor": "6",
        "FirmwareVersionMinor": "09",
        "Voltage": 13.8,
        "ActiveScenario": 4,
        "NetworkStatus": 4,
        "Faults": 0,
        "Areas": [
            {
                "AreaId": 0,
                "Name": "Perimeter",
                "Armed": 4,
                "Alarm": 0,
                "AlarmMemory": 0,
                "Tamper": 0,
                "TamperMemory": 0,
                "AutoInsert": 1,
            }
        ],
        "Scenarios": [
            {"ScenarioId": 0, "Name": "TOTALE", "AreaSet": "1", "AreaMask": 1},
            {"ScenarioId": 4, "Name": "SPENTO", "AreaSet": "4", "AreaMask": 1},
        ],
        "Zones": [
            _zone(ZONE_INPUT, 1, "Front door"),
            # Step relay for a light: the panel output is monostable
            _zone(ZONE_PULSE_OUTPUT, 4, "Living light", monost=255),
            _zone(ZONE_BISTABLE_OUTPUT, 4, "Garden pump", monost=0),
        ],
        "Peripherals": [],
        "Thermostats": [],
    }


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """Return a config entry for a Sicurit (brand 1) account."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Test Panel",
        unique_id="user@example.com",
        data={
            CONF_USERNAME: "user@example.com",
            CONF_PASSWORD: "secret",
            CONF_USER_CODE: USER_CODE,
            CONF_BRAND: "1",
        },
    )


@pytest.fixture
def mock_api() -> Generator[dict[str, AsyncMock]]:
    """Patch the INIM Cloud client and the WebSocket so no network is used."""
    api_path = "custom_components.inim_alarm.api.InimApi"
    ws_path = "custom_components.inim_alarm.websocket.InimWebSocketClient"
    mocks = {
        "authenticate": AsyncMock(return_value=True),
        "get_devices": AsyncMock(side_effect=lambda: [make_device()]),
        "request_poll": AsyncMock(return_value=None),
        "set_output": AsyncMock(return_value=True),
        "insert_areas": AsyncMock(return_value=True),
        "activate_scenario": AsyncMock(return_value=True),
        "bypass_zone": AsyncMock(return_value=True),
    }
    with (
        patch.multiple(api_path, **mocks),
        patch(f"{ws_path}.start", AsyncMock()),
        patch(f"{ws_path}.stop", AsyncMock()),
    ):
        yield mocks
