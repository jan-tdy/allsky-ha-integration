"""The Allsky integration."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AllskyApi, AllskyNativeApi
from .const import (
    CONF_IMAGE_FILE,
    CONF_MODE,
    CONF_PASSWORD,
    CONF_TOKEN,
    CONF_USERNAME,
    CONF_WEB_PORT,
    DEFAULT_IMAGE_FILE,
    DEFAULT_WEB_PORT,
    MODE_NATIVE,
)
from .coordinator import AllskyConfigEntry, AllskyCoordinator

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CAMERA,
    Platform.IMAGE,
    Platform.SENSOR,
]


async def async_setup_entry(hass: HomeAssistant, entry: AllskyConfigEntry) -> bool:
    """Set up Allsky from a config entry."""
    session = async_get_clientsession(hass)
    data = entry.data
    api: AllskyApi | AllskyNativeApi
    if data.get(CONF_MODE) == MODE_NATIVE:
        api = AllskyNativeApi(
            session,
            data[CONF_HOST],
            data[CONF_PORT],
            data[CONF_USERNAME],
            data[CONF_PASSWORD],
            data.get(CONF_WEB_PORT, DEFAULT_WEB_PORT),
            data.get(CONF_IMAGE_FILE, DEFAULT_IMAGE_FILE),
        )
    else:
        api = AllskyApi(session, data[CONF_HOST], data[CONF_PORT], data[CONF_TOKEN])
    coordinator = AllskyCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AllskyConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
