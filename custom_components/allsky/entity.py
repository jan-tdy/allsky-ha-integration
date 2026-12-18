"""Base entity for Allsky."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import AllskyCoordinator


class AllskyEntity(CoordinatorEntity[AllskyCoordinator]):
    """Entity attached to the single Allsky device of a config entry."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: AllskyCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name="Allsky",
            manufacturer="Allsky Team",
            model=self.state_data.get("camera", {}).get("model") or "Allsky camera",
            sw_version=self.state_data.get("allsky", {}).get("version") or None,
        )

    @property
    def state_data(self) -> dict[str, Any]:
        """The latest state document from the add-on."""
        return self.coordinator.data or {}
