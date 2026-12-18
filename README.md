# Allsky for Home Assistant

Unofficial Home Assistant integration for [Allsky](https://github.com/AllskyTeam/allsky).
It talks to the [allsky-ha add-on](https://github.com/jan-tdy/allsky-ha) (version 0.8.0 or newer),
which runs the unmodified Allsky software inside Home Assistant OS.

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

1. Install and start the Allsky add-on (0.8.0+) from [allsky-ha](https://github.com/jan-tdy/allsky-ha).
2. Install this integration with HACS: *HACS → ⋮ → Custom repositories* → add
   `https://github.com/jan-tdy/allsky-ha-integration` as **Integration**, then download **Allsky**.
3. Restart Home Assistant.
4. The add-on announces itself: confirm the **Allsky** card under *Settings → Devices & services*.
   No host or token needs to be typed.

### Manual setup

If discovery does not show up (Allsky running somewhere else than a Supervisor add-on), add the integration manually
and enter the add-on's address, port `8099` and the token from `/data/allsky-ha-api-token`.

## Development

```
pip install -r requirements_test.txt
pytest
```
