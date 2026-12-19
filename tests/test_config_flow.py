"""Tests for the Allsky config flow."""

from __future__ import annotations

from ipaddress import ip_address

import aiohttp
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.hassio import HassioServiceInfo
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.allsky.const import DOMAIN

from .conftest import BASE, HOST, TOKEN

USER_INPUT = {"host": HOST, "port": 8099, "token": TOKEN}


def _hassio_info(token: str = TOKEN) -> HassioServiceInfo:
    return HassioServiceInfo(
        config={"host": HOST, "port": 8099, "token": token},
        name="Allsky (unofficial)",
        slug="abc123_allsky",
        uuid="0123456789abcdef",
    )


def _zeroconf_info(
    host: str = "192.168.1.50", hostname: str = "allskypi.local.", id_: str = "allskypi"
) -> ZeroconfServiceInfo:
    return ZeroconfServiceInfo(
        ip_address=ip_address(host),
        ip_addresses=[ip_address(host)],
        port=8099,
        hostname=hostname,
        type="_allsky._tcp.local.",
        name="Allsky on allskypi._allsky._tcp.local.",
        properties={"api": "1", "path": "/api/v1", "id": id_},
    )


async def _start_addon_flow(hass: HomeAssistant):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.MENU
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "addon"}
    )


async def test_user_flow(hass: HomeAssistant, api) -> None:
    result = await _start_addon_flow(hass)
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == USER_INPUT
    assert result["result"].unique_id == HOST


async def test_user_flow_invalid_auth(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(f"{BASE}/state", status=401)
    result = await _start_addon_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_flow_cannot_connect(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(f"{BASE}/state", exc=aiohttp.ClientError)
    result = await _start_addon_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["errors"] == {"base": "cannot_connect"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{BASE}/state", json={"api_version": 1, "variables": {}})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_already_configured(
    hass: HomeAssistant, api, entry: MockConfigEntry
) -> None:
    entry.add_to_hass(hass)
    result = await _start_addon_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_hassio_discovery(hass: HomeAssistant, api) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_HASSIO},
        data=_hassio_info(),
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "hassio_confirm"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == USER_INPUT


async def test_hassio_discovery_updates_existing_entry(
    hass: HomeAssistant, api, entry: MockConfigEntry
) -> None:
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_HASSIO},
        data=_hassio_info("new-token"),
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data["token"] == "new-token"


async def test_reauth(hass: HomeAssistant, api, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"token": "rotated"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["token"] == "rotated"


ZC_BASE = "http://192.168.1.50:8099/api/v1"


async def test_zeroconf_discovery(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(f"{ZC_BASE}/state", json={"api_version": 1, "variables": {}})
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_ZEROCONF},
        data=_zeroconf_info(),
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "zeroconf_confirm"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"token": TOKEN}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Allsky allskypi"
    assert result["data"] == {"host": "192.168.1.50", "port": 8099, "token": TOKEN}
    assert result["result"].unique_id == "allskypi"


async def test_zeroconf_invalid_token(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(f"{ZC_BASE}/state", status=401)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_ZEROCONF},
        data=_zeroconf_info(),
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"token": "bad"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{ZC_BASE}/state", json={"api_version": 1, "variables": {}})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"token": TOKEN}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_zeroconf_updates_address_of_known_device(
    hass: HomeAssistant, api
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="allskypi",
        data={"host": "192.168.1.10", "port": 8099, "token": TOKEN},
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_ZEROCONF},
        data=_zeroconf_info(),
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data["host"] == "192.168.1.50"


async def test_zeroconf_ignores_manually_added_device(hass: HomeAssistant, api) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="allskypi.local",
        data={"host": "allskypi.local", "port": 8099, "token": TOKEN},
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_ZEROCONF},
        data=_zeroconf_info(),
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
