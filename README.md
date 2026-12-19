# Allsky for Home Assistant

Unofficial Home Assistant integration for [Allsky](https://github.com/AllskyTeam/allsky). It works with

- **an original Allsky install** on Raspberry Pi OS with Home Assistant on another machine, through the standalone API of [allsky-ha](https://github.com/jan-tdy/allsky-ha/tree/main/standalone) (every variable, keogram, startrails, start/stop), or through Allsky's own, much thinner API, or
- **the [allsky-ha add-on](https://github.com/jan-tdy/allsky-ha)** (0.8.0 or newer), which runs Allsky inside Home Assistant OS.

Not affiliated with or endorsed by the Allsky Team.

## What you get

| Entity | Standalone API / add-on | Allsky's own API |
|---|---|---|
| `camera.allsky`: latest image | yes | yes |
| `binary_sensor.allsky_capturing` | yes | yes |
| `sensor.allsky_status`, `sensor.allsky_last_image` | yes | yes |
| `button.allsky_start_capture`, `..._restart_capture` | yes | yes |
| `button.allsky_stop_capture` | yes | no |
| `sensor.allsky_allsky_version` | yes | no |
| `image.allsky_keogram`, `image.allsky_startrails` | yes | no |
| One sensor per Allsky variable (exposure, gain, module data such as SQM or dew heater) | yes | no |

Sensors get a unit and device class where Allsky tells us the type.
Text, date and on/off variables are created disabled; enable them under *Settings → Devices & services → Allsky → entities*.
If the Dew Heater module is enabled, its values (dew point, margin, heater state, PWM duty) show up like every other module variable.

## Installation

Install the integration with HACS: *HACS → ⋮ → Custom repositories* → add
`https://github.com/jan-tdy/allsky-ha-integration` as **Integration**, then download **Allsky** and restart Home Assistant.

### Original Allsky on Raspberry Pi OS (recommended: standalone API)

On the Pi that runs Allsky:

```
curl -fsSL https://raw.githubusercontent.com/jan-tdy/allsky-ha/main/standalone/install.sh | sudo bash
```

The installer prints the URL and the API token and advertises the API over mDNS (`_allsky._tcp`).
When Home Assistant is on the same network, an **Allsky** card shows up under *Settings → Devices & services*;
enter the token to finish. Otherwise choose *Add integration → Allsky → Allsky add-on or standalone API (token)*
and enter the address, port `8099` and the token from `/etc/allsky-ha-api/token`.
Options and details: [standalone README](https://github.com/jan-tdy/allsky-ha/tree/main/standalone).

### Original Allsky on Raspberry Pi OS (Allsky's own API)

Works without installing anything extra, with the limits below.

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
3. In Home Assistant: *Add integration → Allsky → Allsky's own API*, enter the host, API port `8090`, the user and
   password. The image comes from Allsky's web server (port `80`, `/current/<file>`, default `image.jpg`).

Login is sent as plain HTTP, so keep this on a trusted network.

### Allsky add-on

Install and start the add-on from [allsky-ha](https://github.com/jan-tdy/allsky-ha).
It announces itself: confirm the **Allsky** card under *Settings → Devices & services*. No host or token needs to be typed.
To add it by hand choose *Allsky add-on or standalone API (token)*, port `8099` and the token from `/data/allsky-ha-api-token`.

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
