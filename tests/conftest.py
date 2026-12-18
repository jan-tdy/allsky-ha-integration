"""Shared fixtures for the Allsky tests."""

from __future__ import annotations

import copy
from collections.abc import Generator
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.allsky.const import DOMAIN

HOST = "abc123-allsky"
BASE = f"http://{HOST}:8099/api/v1"
TOKEN = "secret-token"

STATE: dict[str, Any] = {
    "api_version": 1,
    "time": 1766090000.0,
    "allsky": {
        "version": "v2026.10.01_01",
        "status": "Running",
        "status_timestamp": "2026-12-18 20:00:00",
        "service": "active",
        "paused": False,
        "installed": True,
    },
    "camera": {"type": "RPi", "model": "imx477", "number": 0},
    "day_night": "NIGHT",
    "image": {"available": True, "updated": 1766089990.0},
    "media": {"keogram": 1766000000.0, "startrails": None},
    "variables": {
        "AS_EXPOSURE_US": {
            "key": "AS_EXPOSURE_US",
            "value": 1500000,
            "type": "number",
            "group": "Image Data",
            "description": "Exposure in microseconds",
            "source": "Allsky",
            "format": "",
        },
        "AS_GAIN": {
            "key": "AS_GAIN",
            "value": 12.5,
            "type": "number",
            "group": "Image Data",
            "description": "Gain value",
            "source": "Allsky",
            "format": "",
        },
        "AS_DAY_OR_NIGHT": {
            "key": "AS_DAY_OR_NIGHT",
            "value": "NIGHT",
            "type": "string",
            "group": "Image Data",
            "description": "Time of Day",
            "source": "Allsky",
            "format": "",
        },
        "AS_AUTOEXPOSURE": {
            "key": "AS_AUTOEXPOSURE",
            "value": True,
            "type": "bool",
            "group": "Image Data",
            "description": "Use auto exposure",
            "source": "Allsky",
            "format": "",
        },
        "AS_DATE": {
            "key": "AS_DATE",
            "value": "20261218",
            "type": "date",
            "group": "Image Data",
            "description": "Date of last image",
            "source": "Allsky",
            "format": "",
        },
        "AS_CPUTEMP_C": {
            "key": "AS_CPUTEMP_C",
            "value": 43.2,
            "type": "temperature",
            "group": "Pi",
            "description": "CPU Temperature (In Centigrade)",
            "source": "allsky_pistatus",
            "format": "",
        },
        "AS_CPUTEMP": {
            "key": "AS_CPUTEMP",
            "value": 43.2,
            "type": "temperature",
            "group": "Pi",
            "description": "CPU Temperature (In C or F)",
            "source": "allsky_pistatus",
            "format": "{dp2|deg|temp_unit}",
        },
        "AS_DISKFREE": {
            "key": "AS_DISKFREE",
            "value": 126700000000,
            "type": "filesize",
            "group": "Pi",
            "description": "Storage free size",
            "source": "allsky_pistatus",
            "format": "",
        },
        "AS_DISKUSEDPERCENT": {
            "key": "AS_DISKUSEDPERCENT",
            "value": 16.5,
            "type": "number",
            "group": "Pi",
            "description": "Storage used percent",
            "source": "allsky_pistatus",
            "format": "",
        },
        "AS_RESIZE_WIDTH": {
            "key": "AS_RESIZE_WIDTH",
            "value": 0,
            "type": "number",
            "group": "Image Data",
            "description": "Height of resized image",
            "source": "Allsky",
            "format": "",
        },
        "AS_RESIZE_HEIGHT": {
            "key": "AS_RESIZE_HEIGHT",
            "value": 0,
            "type": "number",
            "group": "Image Data",
            "description": "Height of resized image",
            "source": "Allsky",
            "format": "",
        },
        "CUSTOM_SQM": {
            "key": "CUSTOM_SQM",
            "value": "21.4",
            "type": "number",
            "group": "My module",
            "description": "Sky quality (SQM)",
            "source": "my_module",
            "format": "",
        },
    },
}


@pytest.fixture(autouse=True)
def _enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Let Home Assistant load custom_components in tests."""


@pytest.fixture
def state() -> dict[str, Any]:
    """A fresh copy of the sample add-on state."""
    return copy.deepcopy(STATE)


@pytest.fixture
def entry() -> MockConfigEntry:
    """A config entry for the sample add-on."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Allsky",
        unique_id=HOST,
        data={"host": HOST, "port": 8099, "token": TOKEN},
    )


@pytest.fixture
def api(
    aioclient_mock: AiohttpClientMocker, state: dict[str, Any]
) -> Generator[AiohttpClientMocker]:
    """Mock the add-on API."""
    aioclient_mock.get(f"{BASE}/state", json=state)
    aioclient_mock.get(
        f"{BASE}/media/image", content=b"\xff\xd8image", headers={"ETag": '"1"'}
    )
    aioclient_mock.get(
        f"{BASE}/media/keogram", content=b"\xff\xd8keogram", headers={"ETag": '"2"'}
    )
    aioclient_mock.get(f"{BASE}/media/startrails", status=404, json={})
    aioclient_mock.post(f"{BASE}/control", json={"ok": True})
    yield aioclient_mock
