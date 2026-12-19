"""Tests for the Allsky integration setup and entities."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import aiohttp
from homeassistant.components.camera import async_get_image
from homeassistant.components.image import async_get_image as async_get_media_image
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.allsky.const import SCAN_INTERVAL

from .conftest import BASE


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_entities(hass: HomeAssistant, api, entry: MockConfigEntry) -> None:
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED

    assert hass.states.get("binary_sensor.allsky_capturing").state == "on"
    assert hass.states.get("sensor.allsky_status").state == "Running"
    assert hass.states.get("sensor.allsky_allsky_version").state == "v2026.10.01_01"
    assert hass.states.get("sensor.allsky_last_image").state.startswith("2025-12-")
    assert hass.states.get("camera.allsky") is not None
    assert hass.states.get("image.allsky_keogram") is not None

    exposure = hass.states.get("sensor.allsky_exposure")
    assert float(exposure.state) == 1500000
    assert exposure.attributes["unit_of_measurement"] == "μs"
    assert exposure.attributes["device_class"] == "duration"
    assert hass.states.get("sensor.allsky_gain").state == "12.5"
    assert hass.states.get("sensor.allsky_day_or_night").state == "NIGHT"
    assert (
        hass.states.get("sensor.allsky_cpu_temperature_in_centigrade").state == "43.2"
    )
    assert (
        hass.states.get("sensor.allsky_storage_used_percent").attributes[
            "unit_of_measurement"
        ]
        == "%"
    )
    assert hass.states.get("sensor.allsky_sky_quality_sqm").state == "21.4"
    assert float(hass.states.get("sensor.allsky_storage_free_size").state) == 126.7


async def test_hidden_variables_are_disabled(
    hass: HomeAssistant, api, entry: MockConfigEntry
) -> None:
    await _setup(hass, entry)
    registry = er.async_get(hass)

    for key in ("AS_AUTOEXPOSURE", "AS_DATE", "AS_CPUTEMP"):
        entity_id = registry.async_get_entity_id(
            "binary_sensor" if key == "AS_AUTOEXPOSURE" else "sensor",
            "allsky",
            f"{entry.entry_id}_var_{key}",
        )
        assert entity_id is not None, key
        reg = registry.async_get(entity_id)
        assert reg.disabled_by is er.RegistryEntryDisabler.INTEGRATION, key
        assert hass.states.get(entity_id) is None

    width = registry.async_get_entity_id(
        "sensor", "allsky", f"{entry.entry_id}_var_AS_RESIZE_WIDTH"
    )
    height = registry.async_get_entity_id(
        "sensor", "allsky", f"{entry.entry_id}_var_AS_RESIZE_HEIGHT"
    )
    assert width != height
    assert registry.async_get(width).entity_category.value == "diagnostic"


async def test_new_variable_appears(
    hass: HomeAssistant, api, entry: MockConfigEntry, state: dict[str, Any]
) -> None:
    await _setup(hass, entry)
    assert hass.states.get("sensor.allsky_star_count") is None

    state["variables"]["AS_STARCOUNT"] = {
        "key": "AS_STARCOUNT",
        "value": 87,
        "type": "number",
        "group": "Stars",
        "description": "Star count",
        "source": "allsky_starcount",
        "format": "",
    }
    api.clear_requests()
    api.get(f"{BASE}/state", json=state)
    async_fire_time_changed(
        hass, dt_util.utcnow() + SCAN_INTERVAL + timedelta(seconds=1)
    )
    await hass.async_block_till_done()

    assert hass.states.get("sensor.allsky_star_count").state == "87"


async def test_capturing_off_when_stopped(
    hass: HomeAssistant, api, entry: MockConfigEntry, state: dict[str, Any]
) -> None:
    state["allsky"]["service"] = "inactive"
    state["allsky"]["status"] = "Stopped"
    api.clear_requests()
    api.get(f"{BASE}/state", json=state)
    await _setup(hass, entry)
    assert hass.states.get("binary_sensor.allsky_capturing").state == "off"


async def test_camera_and_images(
    hass: HomeAssistant, api, entry: MockConfigEntry
) -> None:
    await _setup(hass, entry)
    image = await async_get_image(hass, "camera.allsky")
    assert image.content == b"\xff\xd8image"

    keogram = await async_get_media_image(hass, "image.allsky_keogram")
    assert keogram.content == b"\xff\xd8keogram"

    startrails = hass.states.get("image.allsky_startrails")
    assert startrails is not None


async def test_buttons(hass: HomeAssistant, api, entry: MockConfigEntry) -> None:
    await _setup(hass, entry)
    for action in ("start", "stop", "restart"):
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": f"button.allsky_{action}_capture"},
            blocking=True,
        )
    bodies = [call[2] for call in api.mock_calls if call[0] == "POST"]
    assert bodies == [
        {"action": "start"},
        {"action": "stop"},
        {"action": "restart"},
    ]


async def test_button_error(hass: HomeAssistant, api, entry: MockConfigEntry) -> None:
    import pytest
    from homeassistant.exceptions import HomeAssistantError

    await _setup(hass, entry)
    api.clear_requests()
    api.post(f"{BASE}/control", status=500, json={"ok": False, "message": "boom"})
    with pytest.raises(HomeAssistantError, match="boom"):
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.allsky_stop_capture"},
            blocking=True,
        )


async def test_unreachable_retries_setup(
    hass: HomeAssistant, aioclient_mock, entry: MockConfigEntry
) -> None:
    aioclient_mock.get(f"{BASE}/state", exc=aiohttp.ClientError)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_bad_token_starts_reauth(
    hass: HomeAssistant, aioclient_mock, entry: MockConfigEntry
) -> None:
    aioclient_mock.get(f"{BASE}/state", status=401)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler("allsky")
    assert any(flow["context"]["source"] == "reauth" for flow in flows)


async def test_unload(hass: HomeAssistant, api, entry: MockConfigEntry) -> None:
    await _setup(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_dew_heater_variables_are_enabled(
    hass: HomeAssistant, api, entry: MockConfigEntry, state: dict[str, Any]
) -> None:
    for key, vtype, value, description in (
        ("AS_DEWHEATER", "bool", True, "Dew heater on"),
        ("AS_DEWPOINT", "temperature", 4.2, "Dew point"),
        ("AS_DEWHEATERPWMPERCENT", "number", 35, "Heater PWM percentage"),
    ):
        state["variables"][key] = {
            "key": key,
            "value": value,
            "type": vtype,
            "group": "Dew",
            "description": description,
            "source": "allsky_dew",
            "format": "",
        }
    api.clear_requests()
    api.get(f"{BASE}/state", json=state)
    await _setup(hass, entry)
    registry = er.async_get(hass)

    heater = registry.async_get_entity_id(
        "binary_sensor", "allsky", f"{entry.entry_id}_var_AS_DEWHEATER"
    )
    assert hass.states.get(heater).state == "on"
    assert hass.states.get(heater).attributes["device_class"] == "running"

    dew_point = registry.async_get_entity_id(
        "sensor", "allsky", f"{entry.entry_id}_var_AS_DEWPOINT"
    )
    assert hass.states.get(dew_point).state == "4.2"

    duty = registry.async_get_entity_id(
        "sensor", "allsky", f"{entry.entry_id}_var_AS_DEWHEATERPWMPERCENT"
    )
    assert hass.states.get(duty).state == "35"
    assert hass.states.get(duty).attributes["unit_of_measurement"] == "%"
