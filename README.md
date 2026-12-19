# Allsky for Home Assistant

Unofficial Home Assistant integration for [Allsky](https://github.com/AllskyTeam/allsky). It works with

- **an original Allsky install** (Raspberry Pi OS, Home Assistant anywhere on the network), through Allsky's own API, or
- **the [allsky-ha add-on](https://github.com/jan-tdy/allsky-ha)** (0.8.0 or newer), which runs Allsky inside Home Assistant OS and adds an API with every Allsky variable.

Not affiliated with or endorsed by the Allsky Team.

## What you get

| Entity | Original Allsky | Add-on |
|---|---|---|
| `camera.allsky`: latest image | yes | yes |
| `binary_sensor.allsky_capturing` | yes | yes |
| `sensor.allsky_status`, `sensor.allsky_last_image` | yes | yes |
| `button.allsky_start_capture`, `..._restart_capture` | yes | yes |
| `button.allsky_stop_capture` | no | yes |
| `sensor.allsky_allsky_version` | no | yes |
| `image.allsky_keogram`, `image.allsky_startrails` | no | yes |
| One sensor per Allsky variable (exposure, gain, module data such as SQM or dew heater) | no | yes |

Original Allsky's own API does not offer the "no" rows, see [Limits](#limits-of-allskys-own-api).
The add-on exposes variables as sensors with units and device classes where Allsky tells us the type.
Text, date and on/off variables are created disabled; enable them under *Settings → Devices & services → Allsky → entities*.
If the Dew Heater module is enabled, its values (dew point, margin, heater state, PWM duty) show up like every other module variable.

## Installation

Install the integration with HACS: *HACS → ⋮ → Custom repositories* → add
`https://github.com/jan-tdy/allsky-ha-integration` as **Integration**, then download **Allsky** and restart Home Assistant.

### Original Allsky (Raspberry Pi OS)

1. Make Allsky's server reachable. It is a separate service (`allskyserver`) that listens on `127.0.0.1:8090` only.
   Let it listen on the network with a drop-in (adjust the path to your Allsky directory):

   ```
   sudo systemctl edit allskyserver
   ```
   ```
   [Service]
   ExecStart=
   ExecStart=/home/pi/allsky/venv/bin/gunicorn --workers 1 --threads 4 --bind 0.0.0.0:8090 app:app
   ```
   ```
   sudo systemctl restart allskyserver
   ```

2. Users: use the Allsky WebUI login. Alternatively the server creates the user `local` on first start and writes
   its password to `config/myFiles/allsky_server_initial_password.txt` in the Allsky directory.
3. In Home Assistant: *Add integration → Allsky → Allsky on Raspberry Pi OS*, enter the host, API port `8090`, the user and
   password. The image comes from Allsky's web server (port `80`, `/current/<file>`, default `image.jpg`).

Login is sent as plain HTTP, so keep this on a trusted network.

### Allsky add-on

Install and start the add-on from [allsky-ha](https://github.com/jan-tdy/allsky-ha).
It announces itself: confirm the **Allsky** card under *Settings → Devices & services*. No host or token needs to be typed.
To add it by hand choose *Allsky add-on*, port `8099` and the token from `/data/allsky-ha-api-token`.

## Limits of Allsky's own API

Checked against AllskyTeam/allsky `server/` (v2026.10.01_01):

- It offers `POST /login` (JWT, valid 30 minutes), `GET /allsky/status`, `GET /allsky/start|restart|stopall|stopallsky`,
  plus `/gpio`, `/lightning`, `/i2c`, `/onewire`, `/serial`. There is no endpoint for overlay or module variables, keogram, startrails or the current image.
- Stop is not offered: `allskyserver.service` is `PartOf=allsky.service`, so stopping Allsky also stops the API and nothing could start it again.
  Restart works; Home Assistant simply sees the API vanish for a moment.
- For variables Allsky ships the `publishdata` module, which sends them to Home Assistant over MQTT.

## Development

```
pip install -r requirements_test.txt
pytest
```
