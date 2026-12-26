# INIM Alarm Integration for Home Assistant

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=mmattia09&repository=homeassistant-inim-alarm&category=integration)
[![GitHub Release](https://img.shields.io/github/release/mmattia09/homeassistant-inim-alarm.svg)](https://github.com/mmattia09/homeassistant-inim-alarm/releases)
[![Validate](https://github.com/mmattia09/homeassistant-inim-alarm/actions/workflows/validate.yaml/badge.svg)](https://github.com/mmattia09/homeassistant-inim-alarm/actions/workflows/validate.yaml)
[![License](https://img.shields.io/github/license/mmattia09/homeassistant-inim-alarm.svg)](LICENSE)
<!-- ha-marketplace:exclude-end -->

A Home Assistant custom integration for INIM alarm systems (SmartLiving, Prime, etc.) via INIM Cloud, with optional local real-time updates.

> **This fork** ([mmattia09](https://github.com/mmattia09/homeassistant-inim-alarm)) of [pla10/homeassistant_inim_alarm](https://github.com/pla10/homeassistant_inim_alarm) adds support for INIM Cloud **resellers** (configurable brand), a panel refresh that actually reaches the panel, and **pulse outputs as buttons** (e.g. a light on a step relay). It stays in sync with upstream and is tested against **Sicurit Cloud Combimax Evolution** (INIM-based, `ModelFamily "CE"`). See [Fork changes](#-fork-changes).

## ✨ Features

- 🔐 **Alarm Control Panel** - Arm/disarm all areas at once
  - Simple UX: only Armed Away and Disarmed states
  - Uses InsertAreas API directly (no scenarios required)
- 🏠 **Area Control Panels** - Individual control for each configured area
  - Arm/disarm single areas independently
  - Perfect for partial arming (e.g., arm only ground floor)
- 🚪 **Zone Sensors** - Monitor all zones (doors, windows, motion sensors, tamper)
  - Automatic device class detection
  - Alarm memory, tamper memory, bypass status
- 🔀 **Zone Bypass** - Bypass/reinstate zones via switches
- 📊 **Area Status Sensors** - Monitor area armed status (armed, armed_partial, disarmed)
- 🔋 **Peripheral Sensors** - Monitor voltage of keypads, expanders, and modules
- 📶 **GSM/Nexus Sensor** - Monitor cellular module (operator, signal strength, 4G status)
- 🌡️ **Temperature Sensors** - Monitor JOY MAX keyboard temperatures
- ⚠️ **Fault Sensors** - Monitor system faults
- 🎬 **Scenario Buttons** - Quick buttons to activate any scenario (disabled by default for security)
- 💡 **Outputs** - Bistable outputs as on/off switches; monostable (pulse) outputs, e.g. a light on a step relay, as buttons
- 🏷️ **Configurable Brand** - Works with INIM Cloud resellers (e.g. Sicurit Combimax), not only Inim Home
- ⚙️ **Configurable Options** - Customize polling interval and SIA-IP settings
- 🔄 **Automatic token refresh** - Handles token expiration automatically
- 🌍 **Multi-language** - English and Italian translations

## 📡 Real-Time Updates

The integration supports three communication channels for maximum reliability and speed:

| Channel | Latency | Direction | Use Case |
|---------|---------|-----------|----------|
| **WebSocket** (cloud push) | 1-3s | Panel → Cloud → HA | Alarm events, arming/disarming |
| **State read** (`GetDevicesExtended`) | polling interval (30s) | HA → Cloud | Reads the state INIM Cloud holds |
| **Panel refresh** (`RequestPoll`) | panel refresh interval (450s) or [schedule](#refresh-schedule) | HA → Cloud → Panel | Makes the panel report fresh state, e.g. keypad changes |
| **SIA-IP** (local push) | < 1s | Panel → HA (direct LAN) | Zone open/close, tamper, burglar alarm |

- **WebSocket** is always active and provides near-instant notifications for alarm-critical events (sirens, arming state changes) via INIM Cloud.
- **Panel refresh** is what brings changes the cloud did not hear about (for example a keypad disarm) into Home Assistant. INIM Cloud rate-limits it (~250/day), so it runs on its own, slower interval.
- **SIA-IP** is an optional local listener that receives SIA-DC09 messages directly from the panel over your LAN — no cloud dependency, sub-second latency for all sensor events.
- When SIA-IP is enabled, state reads are automatically reduced to every 5 minutes.

## 📋 Supported Devices

This integration works with INIM alarm panels connected to INIM Cloud:

- SmartLiving series (515, 1050, 10100, etc.)
- Prime series
- **Sicurit Cloud Combimax Evolution** (INIM-based, `ModelFamily "CE"`) — use Brand `1`
- Other INIM panels / resellers compatible with the INIM Cloud app

## 📦 Prerequisites

1. An INIM alarm system registered on INIM Cloud
2. Your cloud app credentials — **Inim Home** (brand `0`) or **Sicurit Cloud Combimax Evolution** (brand `1`) — email and password
3. Your alarm **User Code** (the PIN you use to arm/disarm)
4. Home Assistant 2025.10.0 or newer

<!-- ha-marketplace:exclude-start -->
## 🚀 Installation

### Marketplace (Home Assistant 2026.11 and newer)

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=mmattia09&repository=homeassistant-inim-alarm&category=integration)

Or add it by hand:

1. Go to **Settings** → **Marketplace**
2. In the upper-right corner, select **Add from link**
3. Under **GitHub link**, enter `mmattia09/homeassistant-inim-alarm` and select **Add** (connect GitHub if asked)
4. Open **INIM Alarm**, select **Download**, then restart Home Assistant

### HACS (Home Assistant 2026.10 and older)

1. Open **HACS** → three dots menu (⋮) → **Custom repositories**
2. Add `https://github.com/mmattia09/homeassistant-inim-alarm` with category **Integration**
3. Search for **INIM Alarm**, select **Download**, then restart Home Assistant

> Coming from HACS? After upgrading to Home Assistant 2026.11, HACS becomes the Marketplace and this repository keeps updating there; nothing to reinstall.

### Manual Installation

1. Download `inim_alarm.zip` from the [latest release](https://github.com/mmattia09/homeassistant-inim-alarm/releases/latest)
2. Extract it into `config/custom_components/inim_alarm/`
3. Restart Home Assistant
<!-- ha-marketplace:exclude-end -->

## ⚙️ Configuration

### Initial Setup

1. Go to **Settings** → **Devices & Services**
2. Click **+ Add Integration**
3. Search for "INIM Alarm"
4. Enter:
   - **Email** - Your INIM Cloud email (same as the app you use)
   - **Password** - Your INIM Cloud password
   - **User Code** - Your alarm PIN code (required for arm/disarm)
   - **Brand** - INIM Cloud brand id: `0` for Inim Home, `1` for **Sicurit Cloud Combimax Evolution** (default `1`)

> **Which brand?** The brand selects the INIM Cloud tenant your account lives in. Inim Home accounts use `0`; Sicurit/Combimax accounts use `1`. If login fails with *"Invalid username or password"* despite correct credentials, try the other brand.

### Options (After Setup)

Go to **Settings** → **Devices & Services** → **INIM Alarm** → **Configure**

| Option | Description | Default |
|--------|-------------|---------|
| **Polling Interval** | How often to read the full state from INIM Cloud (10-3600s) | 30s (300s if SIA-IP enabled) |
| **Panel refresh interval** | How often the panel is asked to push fresh zone data to INIM Cloud (`RequestPoll`, 60-3600s) | 450s |
| **Enable SIA-IP** | Enable local SIA-IP TCP listener | Off |
| **SIA-IP Port** | TCP port for SIA-IP listener | 6001 |
| **SIA Account ID** | Filter by SIA account (leave empty for all) | Empty |
| **Armed Away / Armed Home / Disarm scenario** | Optional scenarios for the main alarm control | Empty |
| **Away-only areas** | Areas that should offer Armed Away but not Armed Home | Empty |
| **Require code to disarm** | Disarming from Home Assistant requires the configured user code | On |
| **Per-area scenario mappings** | Optional scenario mappings for individual area controls | Empty |

> **INIM Cloud rate limit:** INIM Cloud allows roughly 250 panel refresh requests per day. The default panel refresh interval (450s = 192/day) leaves headroom under it; lower values may hit the limit. When INIM Cloud rate-limits the panel, the integration pauses refresh requests, logs a warning and raises a repair issue. The pause starts at 30 minutes and doubles after each further rejection, up to 4 hours; the repair issue stays until a refresh request succeeds again, also when the integration is reloaded.

#### Refresh schedule

**Configure** → **Refresh frequency by time of day** sets how often the panel is refreshed at each time of day, like a thermostat program: every row says from what time and how often, and applies until the next row, also past midnight. Times are local.

| From | Refresh every | Applies | Refreshes per day |
|------|---------------|---------|-------------------|
| 07:00 | 15 min | 07:00 – 23:00 | 64 |
| 23:00 | 3 min | 23:00 – 07:00 | 160 |

Before saving you see the resulting day and its total. A schedule above 250 refreshes per day is rejected, because INIM Cloud would stop answering until its daily quota resets (midnight UTC).

While a schedule is set, it replaces **Panel refresh interval**; remove all rows to go back to it. The interval in force is in the `panel_refresh_interval_seconds` attribute of the main alarm panel.

#### Scenario mappings

Scenario mappings are optional. If no scenario is configured, the integration keeps using the `InsertAreas` API with your configured user code.

The main alarm control and the individual area controls have separate scenario mappings, even though they use the same action names:

- **Main alarm scenarios** apply to `alarm_control_panel.<name>` and are useful when one panel scenario should arm or disarm all configured areas.
- **Per-area scenario mappings** apply to `alarm_control_panel.<area_name>` and are useful when a specific area needs its own explicit Away, Home, or Disarm scenario.

The mappings are also used to show the right armed state. When the panel's active scenario is your Armed Away or Armed Home scenario, the alarm shows that state, even if it was armed from a keypad, the INIM app or an automatic insertion. Area controls check their own mapping first, then the main one. Without mappings, the integration can only remember the mode last armed from Home Assistant and defaults to Armed Home.

### SIA-IP Setup (Optional)

SIA-IP provides the fastest updates by receiving events directly from the panel over your local network. This requires configuration on the INIM panel by your installer:

1. **On the INIM panel** (via installer or SmartLeague software):
   - Enable SIA-IP reporting on the SmartLAN/SI module
   - Set the **Home Assistant IP address** as the receiving center
   - Set the **port** (default: 6001)
   - Protocol: SIA-DC09 over TCP
2. **In Home Assistant**:
   - Go to integration options
   - Enable **SIA-IP listener**
   - Set the same **port** configured on the panel
   - Optionally set the **SIA Account ID** to filter messages

#### Real-time zone updates

To see doors and sensors open and close in real time (not only alarms), add SIA-IP to the
**"Real-time zone"** event of each zone you need (activation and restore). The integration
understands these SIA codes:

| Codes | Meaning | Notes |
| --- | --- | --- |
| `UA` / `UR` | Zone open / closed | Recommended: pick the "Untyped zone alarm" pair in the event's SIA codes. Each message says whether the zone opened or closed. |
| `UX` | Zone changed | Sent by the dialer's automatic codes for both activation and restore, so the integration flips the zone each time. A lost message leaves the zone inverted until the next poll (up to 5 minutes). |
| `BA` / `BR`, `TA` / `TR` | Burglary / tamper alarm and restore | Also set the zone's alarm memory. |

Motion sensors send an event every time they detect movement, which can fill the panel's
dialer queue: enable the real-time event only on the zones you need.

> **Note:** SIA-IP requires your HA instance to be reachable from the panel on the configured port. Make sure your firewall allows incoming TCP connections on that port.

## 🏠 Entities Created

### Alarm Control Panels
| Entity | Description |
|--------|-------------|
| `alarm_control_panel.<name>` | Main alarm control (arms/disarms ALL areas) |
| `alarm_control_panel.<area_name>` | Area-specific control (e.g., Perimetrale PT) |

**Main panel** - Arms/disarms all configured areas at once. Simple UX with only Armed Away / Disarmed states.

**Area panels** - Control individual areas independently.

### Binary Sensors (Zones)
| Entity | Description |
|--------|-------------|
| `binary_sensor.<name>_<zone>` | Zone status (open/closed) |

**Attributes:** alarm_memory, tamper_memory, bypassed, output_on

### Switches (Zone Bypass)
| Entity | Description |
|--------|-------------|
| `switch.<name>_bypass_<zone>` | Bypass/reinstate a zone |

### Switches (Outputs)
| Entity | Description |
|--------|-------------|
| `switch.<name>_<output>` | Turn a bistable output (zone `Type` 3 or 4, `Monost` = 0) on/off |

Turning on sends `InsertZone` with `Mode: 0`, turning off with `Mode: 3` (both `Value: 1`), using your **User Code**. Monostable outputs are buttons instead (see below).

### Sensors (Area Status)
| Entity | Description |
|--------|-------------|
| `sensor.<name>_<area>` | Area armed status (armed, armed_partial, disarmed) |

### Sensors (System)
| Entity | Description |
|--------|-------------|
| `sensor.<name>_voltage` | Central unit voltage |
| `sensor.<name>_faults` | System fault count |
| `sensor.<name>_<peripheral>_voltage` | Peripheral voltage (keypads, expanders) |
| `sensor.<name>_nexus_gsm` | GSM module info |
| `sensor.<name>_<thermostat>_temperature` | JOY MAX keyboard temperature |

**GSM Attributes:** signal_strength, operator, IMEI, is_4g, has_gprs, battery_charge

### Buttons (Scenarios) ⚠️
| Entity | Description |
|--------|-------------|
| `button.<name>_scenario_<scenario>` | Activate a specific scenario |

> **⚠️ Security Warning:** Scenario buttons are **disabled by default** because they don't require PIN confirmation. To enable them:
> 1. Go to Settings → Devices & Services → INIM Alarm
> 2. Click on the device
> 3. Show disabled entities
> 4. Enable the scenario buttons you need

### Buttons (Pulse Outputs)
| Entity | Description |
|--------|-------------|
| `button.<name>_<output>` | Send one pulse to a monostable output, e.g. a light on a step relay |

Outputs with a **monostable time** (INIM `Monost` ≠ 0) switch on and return to off by themselves, so their on/off value says nothing about the device behind them (typically a **step/impulse relay** for a light). They are exposed as **buttons** instead of switches: each press activates the output once (`InsertZone`, `Mode: 0`, `Value: 1`) with your **User Code**, exactly like a physical wall button. **Bistable** outputs (`Monost` = 0) remain on/off switches (see *Switches (Outputs)*).

## 🔢 Alarm Code

When a user code is configured, the alarm panels show a numeric keypad and the integration checks the code entered in Home Assistant against it:

- **Disarm** requires the user code. A missing or wrong code is rejected.
- **Arm Home / Arm Away** work without a code, but a wrong code is rejected.

Automations that disarm must pass the code:

```yaml
action: alarm_control_panel.alarm_disarm
target:
  entity_id: alarm_control_panel.your_alarm
data:
  code: "1234"
```

or turn off **Require code to disarm** in the integration options. Without a user code, no keypad is shown and no code is checked.

> **Note:** Scenario buttons and the `inim_alarm.activate_scenario` service do not ask for a code. Restrict access to them if a scenario disarms the alarm.

## 📖 Actions

```yaml
# Arm Away (all areas)
action: alarm_control_panel.alarm_arm_away
target:
  entity_id: alarm_control_panel.your_alarm

# Disarm (all areas) — needs the code when "Require code to disarm" is on
action: alarm_control_panel.alarm_disarm
target:
  entity_id: alarm_control_panel.your_alarm
data:
  code: "1234"

# Arm a specific area
action: alarm_control_panel.alarm_arm_away
target:
  entity_id: alarm_control_panel.perimetrale_pt

# Bypass a zone (device_id is the INIM device id shown in the entity attributes)
action: inim_alarm.bypass_zone
data:
  device_id: 12345
  zone_id: 1
  bypass: true  # false to reinstate

# Activate a scenario (advanced)
action: inim_alarm.activate_scenario
data:
  device_id: 12345
  scenario_id: 2
```

`inim_alarm.*` actions report a wrong `device_id`, a missing user code or a failed cloud call as an error in the UI instead of failing silently.

## 🤖 Example Automations

### Arm when everyone leaves
```yaml
automation:
  - alias: "Arm alarm when leaving"
    triggers:
      - trigger: state
        entity_id: zone.home
        to: "0"
    actions:
      - action: alarm_control_panel.alarm_arm_away
        target:
          entity_id: alarm_control_panel.your_alarm
```

### Arm only ground floor at night
```yaml
automation:
  - alias: "Arm ground floor at night"
    triggers:
      - trigger: time
        at: "23:00:00"
    actions:
      - action: alarm_control_panel.alarm_arm_away
        target:
          entity_id: alarm_control_panel.perimetrale_pt
```

### Alert on window open while armed
```yaml
automation:
  - alias: "Window opened while armed"
    triggers:
      - trigger: state
        entity_id: binary_sensor.your_alarm_living_room_window
        to: "on"
    conditions:
      - condition: not
        conditions:
          - condition: state
            entity_id: alarm_control_panel.your_alarm
            state: disarmed
    actions:
      - action: notify.mobile_app
        data:
          message: "Window opened while alarm is armed!"
```

### Monitor low voltage
```yaml
automation:
  - alias: "Low voltage warning"
    triggers:
      - trigger: numeric_state
        entity_id: sensor.your_alarm_voltage
        below: 12
    actions:
      - action: notify.mobile_app
        data:
          message: "Alarm system voltage is low: {{ states('sensor.your_alarm_voltage') }}V"
```

## 🔒 Security & Privacy

- **Credentials stay local** - Stored encrypted in Home Assistant only
- **No third-party servers** - Direct communication with INIM Cloud only
- **No credential logging** - Passwords/tokens never in logs
- **HTTPS only** - All cloud communication encrypted
- **SIA-IP local only** - Local listener never leaves your LAN
- **Scenario buttons disabled by default** - No accidental arm/disarm without PIN

## 🐛 Troubleshooting

### Cannot connect
- Verify the credentials work in the app you use (Inim Home or Sicurit Cloud Combimax Evolution)
- *"Invalid username or password"* with correct credentials usually means the wrong **Brand**: Inim Home accounts use `0`, Sicurit/Combimax accounts use `1`
- Check internet connection

### Entities not updating
- Check polling interval and panel refresh interval in options
- If a "rate-limiting" repair issue appears, increase the **Panel refresh interval**, or the intervals in the refresh schedule if you use one
- WebSocket updates should appear in debug logs
- If using SIA-IP, verify the panel can reach HA on the configured port
- Enable debug logging (see below)

### Arm/Disarm not working
- Delete and re-add the integration
- Make sure to enter the user code during setup

### SIA-IP not receiving events
- Verify the panel is configured to send SIA-IP events to your HA IP
- Check that the port matches on both sides
- Ensure no firewall is blocking incoming TCP connections
- Check debug logs for "SIA-IP" messages

### Debug Logging
```yaml
logger:
  logs:
    custom_components.inim_alarm: debug
```

## 🍴 Fork changes

This fork tracks upstream [pla10/homeassistant_inim_alarm](https://github.com/pla10/homeassistant_inim_alarm) and adds:

- **Configurable brand** — the login (`RegisterClient`) and the WebSocket handshake hardcode brand `0` (Inim Home) upstream, which rejects reseller accounts with *"Invalid username or password"*. The **Brand** field (default `1`) makes the integration work with **Sicurit Cloud Combimax Evolution** and other INIM Cloud resellers.
- **Panel refresh that reaches the panel** — `RequestPoll` uses `Type 1`, the poll the mobile app sends on refresh. Upstream's `Type 5` is accepted by INIM Cloud but does not make the panel report: verified live, a keypad change stayed invisible with `Type 5` and appeared within seconds with `Type 1`.
- **Refresh schedule** — how often the panel is refreshed can change with the time of day, with the daily total checked against the INIM Cloud quota before saving. See [Refresh schedule](#refresh-schedule).
- **Pulse outputs as buttons** — outputs with a monostable time (`Monost` ≠ 0), such as a light on a step relay, are buttons (one press = one pulse) instead of on/off switches, whose state would be meaningless for them.
- **Request timeout** — every INIM Cloud request gives up after 30 s, so a stalled connection can no longer freeze state updates.
- **Marketplace ready** — `hacs.json`, brand icon, manifest and validation workflows follow the Home Assistant Marketplace (2026.11) requirements; tests run in CI.

### History

| Version | Change |
|---------|--------|
| `2.7.0` | Panel refresh schedule by time of day |
| `2.6.0` | Synced with upstream (rate-limit backoff, alarm code check, output switches, SIA-IP zone updates); `entry.runtime_data`; services find the panel by `device_id` and report errors; request timeout; Marketplace packaging; test suite |
| `2.5.0` | `RequestPoll` throttled after INIM Cloud `429` rate limits (now superseded by upstream's configurable throttle with backoff) |
| `2.4.3` | `RequestPoll` `Type 1` |
| `2.4.2` | Output buttons |
| `2.4.1` | Configurable brand |

## 🧪 Development

```bash
uv venv --python 3.14
uv pip install pytest-homeassistant-custom-component ruff
# Use the dependency versions this Home Assistant release is built for
uv pip install -c .venv/lib/python3.14/site-packages/homeassistant/package_constraints.txt pytest-homeassistant-custom-component
.venv/bin/ruff check custom_components tests
.venv/bin/python -m pytest
```

The tests run the integration inside a real Home Assistant instance with INIM Cloud mocked, so they need no account and never touch a real panel.

## 🤝 Contributing

Contributions welcome! Please open issues or pull requests.

## ⚠️ Disclaimer

This integration is **not affiliated with INIM Electronics S.r.l.**

This is a community project using the publicly available INIM Cloud API.
Use at your own risk.

## 📄 License

MIT License - see [LICENSE](LICENSE)

## 👏 Credits

- Original project developed by [Placido Falqueto](https://github.com/pla10)
- This fork by [@mmattia09](https://github.com/mmattia09): reseller brand support (Sicurit Combimax), panel refresh fix, pulse outputs, Marketplace packaging
- Thanks to [@thekoma](https://github.com/thekoma) for WebSocket improvements and SIA-IP concept
- Thanks to the Home Assistant community
