"""Binary sensors for Allsky."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import AllskyConfigEntry, AllskyCoordinator
from .entity import AllskyEntity
from .variables import VariableSpec, build_spec, duplicate_descriptions


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AllskyConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Allsky binary sensors."""
    coordinator = entry.runtime_data
    async_add_entities([AllskyCapturingSensor(coordinator)])

    known: set[str] = set()

    @callback
    def _add_new_variables() -> None:
        variables = (coordinator.data or {}).get("variables") or {}
        duplicates = duplicate_descriptions(variables)
        new: list[AllskyVariableBinarySensor] = []
        for key, meta in variables.items():
            if key in known:
                continue
            spec = build_spec(key, meta, duplicates)
            if spec.platform != "binary_sensor":
                continue
            known.add(key)
            new.append(AllskyVariableBinarySensor(coordinator, spec))
        if new:
            async_add_entities(new)

    _add_new_variables()
    entry.async_on_unload(coordinator.async_add_listener(_add_new_variables))


class AllskyCapturingSensor(AllskyEntity, BinarySensorEntity):
    """On while Allsky is running and capturing images."""

    _attr_translation_key = "capturing"
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, coordinator: AllskyCoordinator) -> None:
        super().__init__(coordinator, "capturing")

    @property
    def is_on(self) -> bool:
        allsky = self.state_data.get("allsky", {})
        return allsky.get("status") == "Running" and allsky.get("service") == "active"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        allsky = self.state_data.get("allsky", {})
        return {
            "service": allsky.get("service"),
            "paused_from_home_assistant": allsky.get("paused"),
        }


class AllskyVariableBinarySensor(AllskyEntity, BinarySensorEntity):
    """A boolean Allsky variable."""

    def __init__(self, coordinator: AllskyCoordinator, spec: VariableSpec) -> None:
        super().__init__(coordinator, f"var_{spec.key}")
        self._key = spec.key
        self._attr_name = spec.name
        self._attr_entity_registry_enabled_default = spec.enabled
        self._attr_entity_category = spec.category
        self._attr_device_class = spec.device_class
        self._attr_icon = spec.icon

    @property
    def is_on(self) -> bool | None:
        value = ((self.state_data.get("variables") or {}).get(self._key) or {}).get(
            "value"
        )
        return value if isinstance(value, bool) else None
