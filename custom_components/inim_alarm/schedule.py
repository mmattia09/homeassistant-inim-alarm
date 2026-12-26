"""Time-of-day schedule for the panel refresh (RequestPoll).

The schedule works like a thermostat program: every entry says from what time
of day an interval applies, and it stays in force until the next entry. The
last entry of the day carries over past midnight, so a schedule always covers
the whole day, without gaps or overlaps.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import time, timedelta
from typing import Any

DAY = timedelta(days=1)

FIELD_START = "start"
FIELD_INTERVAL = "interval"


class DuplicateStartError(ValueError):
    """Two entries start at the same time."""


@dataclass(frozen=True)
class Period:
    """A part of the day with its own refresh interval."""

    start: time
    end: time
    interval: timedelta

    @property
    def requests(self) -> float:
        """Return how many requests this period sends per day."""
        length = _since_midnight(self.end) - _since_midnight(self.start)
        if length <= timedelta(0):
            length += DAY  # crosses midnight, or a single all-day entry
        return length / self.interval


def _since_midnight(value: time) -> timedelta:
    return timedelta(hours=value.hour, minutes=value.minute, seconds=value.second)


def parse_schedule(entries: Iterable[Mapping[str, Any]]) -> list[Period]:
    """Turn stored entries (start "HH:MM[:SS]", interval in minutes) into periods."""
    starts: dict[time, timedelta] = {}
    for entry in entries:
        start = time.fromisoformat(entry[FIELD_START])
        if start in starts:
            raise DuplicateStartError(entry[FIELD_START])
        starts[start] = timedelta(minutes=float(entry[FIELD_INTERVAL]))

    ordered = sorted(starts)
    return [
        Period(start, ordered[(index + 1) % len(ordered)], starts[start])
        for index, start in enumerate(ordered)
    ]


def interval_at(periods: list[Period], now: time) -> timedelta | None:
    """Return the interval in force at a time of day, None without a schedule."""
    if not periods:
        return None
    # Before the first start of the day, yesterday's last entry still applies
    current = periods[-1]
    for period in periods:
        if period.start <= now:
            current = period
    return current.interval


def requests_per_day(periods: list[Period]) -> int:
    """Return the most requests the schedule can send in a day."""
    return math.ceil(sum(period.requests for period in periods))
