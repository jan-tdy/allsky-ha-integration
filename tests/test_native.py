"""Tests for an original Allsky install, reached through Allsky's own API."""

from __future__ import annotations

import aiohttp
from homeassistant import config_entries
from homeassistant.components.camera import async_get_image
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)

from custom_components.allsky.const import DOMAIN

HOST = "allsky.local"
API = f"http://{HOST}:8090"
IMAGE = f"http://{HOST}:80/current/image.jpg"
DATA = {
    "mode": "native",
    "host": HOST,
    "port": 8090,
    "username": "admin",
    "password": "pw",
    "web_port": 80,
    "image_file": "image.jpg",
}
STATUS = {
    "allsky": {"status": "Running", "timestamp": "2026-12-19 22:00:00"},
    "modules": {},
    "debug": {},
    "status_html": "<div/>",
}
MODIFIED = "Sat, 19 Dec 2026 22:00:00 GMT"


def _mock(aioclient_mock, status=STATUS):
    aioclient_mock.post(f"{API}/login", json={"access_token": "jwt-1"})
    aioclient_mock.get(f"{API}/allsky/status", json=status)
    aioclient_mock.get(f"{API}/allsky/start", json={"status": "Allsky started"})
    aioclient_mock.get(f"{API}/allsky/restart", json={"status": "Allsky started"})
    aioclient_mock.head(IMAGE, headers={"Last-Modified": MODIFIED})
    aioclient_mock.get(IMAGE, content=b"\xff\xd8image", headers={"ETag": '"a"'})
    return aioclient_mock


def _entry() -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, title="Allsky", unique_id=HOST, data=DATA)


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_flow(hass: HomeAssistant, aioclient_mock) -> None:
    _mock(aioclient_mock)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "native"}
    )
    assert result["step_id"] == "native"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {k: v for k, v in DATA.items() if k != "mode"} | {"host": f" {HOST} "},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == DATA
    assert aioclient_mock.mock_calls[0][2] == {"username": "admin", "password": "pw"}


async def test_flow_invalid_auth_then_ok(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.post(f"{API}/login", status=401, json={"error": "Invalid"})
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "native"}
    )
    form = {k: v for k, v in DATA.items() if k != "mode"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], form)
    assert result["errors"] == {"base": "invalid_auth"}

    aioclient_mock.clear_requests()
    _mock(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], form)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_flow_cannot_connect(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.post(f"{API}/login", exc=aiohttp.ClientError)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "native"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {k: v for k, v in DATA.items() if k != "mode"}
    )
    assert result["errors"] == {"base": "cannot_connect"}


async def test_entities(hass: HomeAssistant, aioclient_mock) -> None:
    _mock(aioclient_mock)
    entry = _entry()
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED

    assert hass.states.get("sensor.allsky_status").state == "Running"
    assert hass.states.get("binary_sensor.allsky_capturing").state == "on"
    assert hass.states.get("sensor.allsky_last_image").state.startswith("2026-12-19")
    assert hass.states.get("button.allsky_start_capture") is not None
    assert hass.states.get("button.allsky_restart_capture") is not None
    assert hass.states.get("button.allsky_stop_capture") is None
    assert hass.states.get("image.allsky_keogram") is None
    assert hass.states.get("sensor.allsky_allsky_version") is None

    image = await async_get_image(hass, "camera.allsky")
    assert image.content == b"\xff\xd8image"


async def test_stopped(hass: HomeAssistant, aioclient_mock) -> None:
    _mock(aioclient_mock, {"allsky": {"status": "Not Running"}})
    await _setup(hass, _entry())
    assert hass.states.get("binary_sensor.allsky_capturing").state == "off"


async def test_relogin_when_jwt_expires(hass: HomeAssistant, aioclient_mock) -> None:
    _mock(aioclient_mock)
    entry = _entry()
    await _setup(hass, entry)
    api = entry.runtime_data.api
    assert api._jwt == "jwt-1"

    seen: list[str | None] = []

    async def _start(method, url, data):
        # The recorded request headers are not passed in, so use the login order.
        seen.append(api._jwt)
        if len(seen) == 1:
            return AiohttpClientMockResponse(method, url, status=401, json={})
        return AiohttpClientMockResponse(method, url, json={"status": "ok"})

    aioclient_mock.clear_requests()
    aioclient_mock.post(f"{API}/login", json={"access_token": "jwt-2"})
    aioclient_mock.get(f"{API}/allsky/start", side_effect=_start)
    await api.async_control("start")
    assert seen == ["jwt-1", "jwt-2"]


async def test_wrong_password_starts_reauth(
    hass: HomeAssistant, aioclient_mock
) -> None:
    aioclient_mock.post(f"{API}/login", status=401, json={})
    entry = _entry()
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert any(f["context"]["source"] == config_entries.SOURCE_REAUTH for f in flows)


async def test_reauth_asks_for_password(hass: HomeAssistant, aioclient_mock) -> None:
    _mock(aioclient_mock)
    entry = _entry()
    await _setup(hass, entry)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    assert "password" in result["data_schema"].schema

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"password": "new"}
    )
    assert result["reason"] == "reauth_successful"
    assert entry.data["password"] == "new"


async def test_buttons(hass: HomeAssistant, aioclient_mock) -> None:
    _mock(aioclient_mock)
    await _setup(hass, _entry())
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.allsky_start_capture"},
        blocking=True,
    )
    assert any(str(c[1]).endswith("/allsky/start") for c in aioclient_mock.mock_calls)

    aioclient_mock.clear_requests()
    aioclient_mock.post(f"{API}/login", json={"access_token": "jwt-1"})
    aioclient_mock.get(f"{API}/allsky/restart", exc=aiohttp.ServerDisconnectedError)
    aioclient_mock.get(f"{API}/allsky/status", exc=aiohttp.ClientError)
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.allsky_restart_capture"},
        blocking=True,
    )

    aioclient_mock.get(f"{API}/allsky/start", status=403, json={"error": "no"})
    try:
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.allsky_start_capture"},
            blocking=True,
        )
    except HomeAssistantError as err:
        assert "may not" in str(err)
    else:
        raise AssertionError("403 should surface as an error")
