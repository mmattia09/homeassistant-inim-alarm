"""Tests for the INIM Alarm config flow."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.inim_alarm.api import InimAuthError
from custom_components.inim_alarm.const import (
    CONF_BRAND,
    CONF_PASSWORD,
    CONF_USER_CODE,
    CONF_USERNAME,
    DOMAIN,
)

USER_INPUT = {
    CONF_USERNAME: "user@example.com",
    CONF_PASSWORD: "secret",
    CONF_USER_CODE: "1234",
    CONF_BRAND: "1",
}


async def test_user_flow_creates_entry_with_brand(
    hass: HomeAssistant, mock_api: dict[str, AsyncMock]
) -> None:
    """A successful login stores the brand with the entry."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    with patch(
        "custom_components.inim_alarm.async_setup_entry", return_value=True
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Test Panel"
    assert result["data"][CONF_BRAND] == "1"


async def test_user_flow_invalid_auth(
    hass: HomeAssistant, mock_api: dict[str, AsyncMock]
) -> None:
    """Wrong credentials (or the wrong brand) show an error instead of failing."""
    mock_api["authenticate"].side_effect = InimAuthError("Invalid username or password", 16)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}
