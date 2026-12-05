"""Tests for the INIM Cloud API client request payloads."""

from __future__ import annotations

import json
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.inim_alarm.api import (
    InimApi,
    InimApiError,
    InimAuthError,
    InimRateLimitError,
)
from custom_components.inim_alarm.const import API_BASE_URL

OK = {"Status": 0, "ErrMsg": "", "Data": {"Token": "token", "TTL": 86400}}


def _sent_requests(aioclient_mock: AiohttpClientMocker) -> list[dict[str, Any]]:
    """Decode the JSON carried in the ?req= query of each mocked call."""
    return [json.loads(call[1].query["req"]) for call in aioclient_mock.mock_calls]


async def _api(hass: HomeAssistant, brand: str = "1") -> InimApi:
    return InimApi("user@example.com", "secret", async_get_clientsession(hass), brand)


@pytest.mark.parametrize("brand", ["0", "1"])
async def test_login_sends_configured_brand(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, brand: str
) -> None:
    """RegisterClient must carry the configured brand (resellers are not 0)."""
    aioclient_mock.get(API_BASE_URL, json=OK)
    api = await _api(hass, brand)

    await api.authenticate()

    (request,) = _sent_requests(aioclient_mock)
    assert request["Method"] == "RegisterClient"
    assert request["Params"]["Brand"] == brand
    assert api.token == "token"


async def test_request_poll_uses_type_1(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Type 5 is accepted by the API but never refreshes the panel state."""
    aioclient_mock.get(API_BASE_URL, json=OK)
    api = await _api(hass)
    await api.authenticate()

    await api.request_poll(12345)

    poll = _sent_requests(aioclient_mock)[-1]
    assert poll["Method"] == "RequestPoll"
    assert poll["Params"] == {"DeviceId": 12345, "Type": 1}


@pytest.mark.parametrize(("on", "mode"), [(True, 0), (False, 3)])
async def test_set_output_modes(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, on: bool, mode: int
) -> None:
    """Outputs are driven through InsertZone: Mode 0 = on, Mode 3 = off."""
    aioclient_mock.get(API_BASE_URL, json=OK)
    api = await _api(hass)
    await api.authenticate()

    await api.set_output(12345, 101, "1234", on=on)

    command = _sent_requests(aioclient_mock)[-1]
    assert command["Method"] == "InsertZone"
    assert command["Params"] == {
        "ZoneId": 101,
        "Mode": mode,
        "DeviceId": "12345",
        "Code": "1234",
        "Value": 1,
    }


async def test_invalid_token_raises_auth_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Status 19 (invalid token) must trigger the re-authentication path."""
    aioclient_mock.get(API_BASE_URL, json={"Status": 19, "ErrMsg": "Invalid Token"})
    api = await _api(hass)

    with pytest.raises(InimAuthError):
        await api.authenticate()


async def test_timeout_raises_api_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A stalled request must fail instead of hanging the coordinator."""
    aioclient_mock.get(API_BASE_URL, exc=TimeoutError())
    api = await _api(hass)

    with pytest.raises(InimApiError, match="Timeout"):
        await api.authenticate()


async def test_http_429_raises_rate_limit_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """HTTP 429 is surfaced as a rate-limit error so the coordinator backs off."""
    aioclient_mock.get(API_BASE_URL, status=429)
    api = await _api(hass)

    with pytest.raises(InimRateLimitError):
        await api.authenticate()
