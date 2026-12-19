# Allsky for Home Assistant

Unofficial Home Assistant integration for [Allsky](https://github.com/AllskyTeam/allsky).
It talks to the REST API of either

- the [allsky-ha add-on](https://github.com/jan-tdy/allsky-ha) (0.8.0 or newer), which runs Allsky inside Home Assistant OS, or
- a [standalone API](https://github.com/jan-tdy/allsky-ha/tree/main/standalone) installed next to the original Allsky on Raspberry Pi OS, while Home Assistant runs on another machine (add-on 0.8.1 or newer repository).

Not affiliated with or endorsed by the Allsky Team.

## What you get

| Entity | Description |
|---|---|
| `camera.allsky` | Latest captured image |
| `image.allsky_keogram`, `image.allsky_startrails` | Newest keogram and startrails of the last nights |
| `binary_sensor.allsky_capturing` | On while Allsky is running and capturing |
| `sensor.allsky_status`, `sensor.allsky_last_image`, `sensor.allsky_allsky_version` | Allsky status text, time of the last image, installed release |
| One sensor per Allsky variable | Everything Allsky's overlay and Publish Data know: core values (exposure, gain, mean, day/night, ...) and the data of every module, including your own. New variables appear on their own |
| `button.allsky_start_capture`, `..._stop_capture`, `..._restart_capture` | Control the capture service |

Sensors get a unit and device class where Allsky tells us the type (temperature, file size, percentages, exposure time).
Text, date and on/off variables are created disabled; enable the ones you want under
*Settings → Devices & services → Allsky → entities*.

Stopping capture from Home Assistant keeps it stopped until you press **Start** or restart the add-on.

## Installation

Install the integration with HACS: *HACS → ⋮ → Custom repositories* → add
`https://github.com/jan-tdy/allsky-ha-integration` as **Integration**, then download **Allsky** and restart Home Assistant.

### Allsky add-on

Install and start the add-on (0.8.0+) from [allsky-ha](https://github.com/jan-tdy/allsky-ha).
It announces itself: confirm the **Allsky** card under *Settings → Devices & services*. No host or token needs to be typed.

### Allsky on Raspberry Pi OS

On the Pi that runs Allsky:

```
curl -fsSL https://raw.githubusercontent.com/jan-tdy/allsky-ha/main/standalone/install.sh | sudo bash
```

The installer prints the URL and the API token and advertises the API over mDNS (`_allsky._tcp`).
When Home Assistant is on the same network, an **Allsky** card shows up under *Settings → Devices & services*;
enter the token to finish. Options and details: [standalone README](https://github.com/jan-tdy/allsky-ha/tree/main/standalone).

### Manual setup

If nothing is discovered (different VLAN, mDNS blocked), choose **Add integration → Allsky** and enter the address,
port `8099` and the token (`/etc/allsky-ha-api/token` on a Pi, `/data/allsky-ha-api-token` in the add-on).

## Dew heater

If the Allsky Dew Heater module is enabled, its values (dew point, dew margin, heater state, PWM duty) appear as sensors
like every other module variable, so they can drive automations or a central thermal management.

## Development

```
pip install -r requirements_test.txt
pytest
```
