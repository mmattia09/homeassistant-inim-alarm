"""Tests for the time-of-day schedule of the panel refresh."""

from __future__ import annotations

from datetime import time, timedelta
from unittest.mock import AsyncMock

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.inim_alarm.const import (
    CONF_REQUEST_POLL_SCHEDULE,
    CONF_SCAN_INTERVAL,
)
from custom_components.inim_alarm.schedule import (
    DuplicateStartError,
    interval_at,
    parse_schedule,
    requests_per_day,
)

DAY_NIGHT = [
    {"start": "07:00:00", "interval": 15},
    {"start": "23:00:00", "interval": 3},
]


@pytest.mark.parametrize(
    ("now", "minutes"),
    [
        (time(0, 0), 3),  # last night's entry carries over midnight
        (time(6, 59, 59), 3),
        (time(7, 0), 15),
        (time(22, 59, 59), 15),
        (time(23, 0), 3),
    ],
)
def test_interval_follows_time_of_day(now: time, minutes: int) -> None:
    """Each entry applies from its start until the next one."""
    # Entry order does not matter
    periods = parse_schedule(reversed(DAY_NIGHT))
    assert interval_at(periods, now) == timedelta(minutes=minutes)


def test_requests_per_day() -> None:
    """16 h every 15 min plus 8 h every 3 min."""
    assert requests_per_day(parse_schedule(DAY_NIGHT)) == 64 + 160


def test_single_entry_covers_the_whole_day() -> None:
    """One row is a fixed interval, whatever its start."""
    periods = parse_schedule([{"start": "09:30:00", "interval": 7.5}])
    assert interval_at(periods, time(1, 0)) == timedelta(minutes=7.5)
    assert requests_per_day(periods) == 192


def test_empty_and_duplicate_schedules() -> None:
    """No rows means no schedule; two rows cannot share a start."""
    assert interval_at(parse_schedule([]), time(12, 0)) is None
    with pytest.raises(DuplicateStartError):
        parse_schedule([DAY_NIGHT[0], DAY_NIGHT[0]])


async def _setup(hass: HomeAssistant, entry: MockConfigEntry, options: dict) -> None:
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options=options)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_coordinator_polls_at_the_scheduled_pace(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_api: dict[str, AsyncMock],
    freezer: FrozenDateTimeFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The panel is refreshed often at night and rarely by day, in local time."""
    monkeypatch.setattr(
        "custom_components.inim_alarm.coordinator.asyncio.sleep", AsyncMock()
    )
    await hass.config.async_set_time_zone("Europe/Rome")

    async def polls_during(start: str, minutes: int) -> int:
        freezer.move_to(dt_util.as_utc(dt_util.parse_datetime(start).replace(
            tzinfo=dt_util.get_default_time_zone())))
        await coordinator.async_refresh()
        mock_api["request_poll"].reset_mock()
        for _ in range(minutes):
            freezer.tick(60)
            await coordinator.async_refresh()
        return mock_api["request_poll"].await_count

    freezer.move_to("2026-01-15 05:00:00+00:00")
    await _setup(hass, config_entry, {CONF_REQUEST_POLL_SCHEDULE: DAY_NIGHT})
    coordinator = config_entry.runtime_data.coordinator

    assert await polls_during("2026-01-15 10:00:00", 60) == 4
    assert await polls_during("2026-01-15 23:30:00", 60) == 20

    # The faster pace starts at 23:00, not after the pending 15 min are over
    assert await polls_during("2026-01-16 22:55:00", 5) == 1


async def test_slow_state_reads_do_not_hold_back_the_schedule(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_api: dict[str, AsyncMock]
) -> None:
    """RequestPoll rides on state reads, so those speed up when needed."""
    await _setup(
        hass, config_entry, {CONF_REQUEST_POLL_SCHEDULE: DAY_NIGHT, CONF_SCAN_INTERVAL: 600}
    )
    assert config_entry.runtime_data.coordinator.update_interval == timedelta(minutes=3)


async def _open_schedule(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "refresh_schedule"}
    )
    assert result["type"] is FlowResultType.FORM
    return result["flow_id"]


async def test_options_flow_saves_after_summary(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_api: dict[str, AsyncMock]
) -> None:
    """The summary shows the day and its total; other options are kept."""
    await _setup(hass, config_entry, {CONF_SCAN_INTERVAL: 60})
    flow_id = await _open_schedule(hass, config_entry)

    result = await hass.config_entries.options.async_configure(
        flow_id, {CONF_REQUEST_POLL_SCHEDULE: DAY_NIGHT[::-1]}
    )
    assert result["type"] is FlowResultType.MENU
    placeholders = result["description_placeholders"]
    assert placeholders["requests"] == "224"
    assert placeholders["rows"].splitlines() == [
        "| 07:00 – 23:00 | 15 min | 64 |",
        "| 23:00 – 07:00 | 3 min | 160 |",
    ]

    # Going back keeps what was typed
    result = await hass.config_entries.options.async_configure(
        flow_id, {"next_step_id": "refresh_schedule"}
    )
    (field,) = result["data_schema"].schema
    assert field.description["suggested_value"] == DAY_NIGHT
    await hass.config_entries.options.async_configure(
        flow_id, {CONF_REQUEST_POLL_SCHEDULE: DAY_NIGHT}
    )

    result = await hass.config_entries.options.async_configure(
        flow_id, {"next_step_id": "refresh_schedule_save"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        CONF_SCAN_INTERVAL: 60,
        CONF_REQUEST_POLL_SCHEDULE: DAY_NIGHT,
    }


@pytest.mark.parametrize(
    ("entries", "error"),
    [
        ([{"start": "00:00:00", "interval": 5}], "over_daily_limit"),  # 288 per day
        ([DAY_NIGHT[0], DAY_NIGHT[0]], "duplicate_start"),
    ],
)
async def test_options_flow_rejects_bad_schedules(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_api: dict[str, AsyncMock],
    entries: list[dict],
    error: str,
) -> None:
    """A schedule that would exhaust the daily quota is not saved."""
    await _setup(hass, config_entry, {})
    flow_id = await _open_schedule(hass, config_entry)

    result = await hass.config_entries.options.async_configure(
        flow_id, {CONF_REQUEST_POLL_SCHEDULE: entries}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}


async def test_options_flow_removing_all_rows_removes_the_schedule(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_api: dict[str, AsyncMock]
) -> None:
    """Without rows the fixed interval applies again."""
    await _setup(
        hass, config_entry, {CONF_REQUEST_POLL_SCHEDULE: DAY_NIGHT, CONF_SCAN_INTERVAL: 60}
    )
    flow_id = await _open_schedule(hass, config_entry)

    result = await hass.config_entries.options.async_configure(flow_id, {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_SCAN_INTERVAL: 60}
