"""Data update coordinator for Allsky."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AllskyApi, AllskyAuthError, AllskyConnectionError, AllskyNativeApi
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type AllskyConfigEntry = ConfigEntry[AllskyCoordinator]


class AllskyCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls the add-on for the current Allsky state."""

    config_entry: AllskyConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: AllskyConfigEntry,
        api: AllskyApi | AllskyNativeApi,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.api = api

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.api.async_get_state()
        except AllskyAuthError as err:
            raise ConfigEntryAuthFailed from err
        except AllskyConnectionError as err:
            raise UpdateFailed(f"Cannot reach Allsky: {err}") from err
