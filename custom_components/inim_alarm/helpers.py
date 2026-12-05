"""Small helpers shared by INIM Alarm platforms."""

from __future__ import annotations

from typing import Any

from .const import ZONE_TYPES_OUTPUT


def is_output(zone: dict[str, Any]) -> bool:
    """Return True if the zone is a command output rather than a sensor."""
    return zone.get("Type") in ZONE_TYPES_OUTPUT


def is_pulse_output(zone: dict[str, Any]) -> bool:
    """Return True if the output is monostable (a momentary pulse).

    INIM outputs with a non-zero monostable time (``Monost``) switch on and
    then return to off by themselves, e.g. an output driving a step relay for a
    light. Their ``OutputOn`` value does not reflect the real device state, so
    they are exposed as a button (one press = one pulse) instead of a switch.
    Bistable outputs (``Monost == 0``) keep a meaningful on/off state and are
    exposed as switches.
    """
    return is_output(zone) and bool(zone.get("Monost"))
