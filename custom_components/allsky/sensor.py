"""Sensors for Allsky: status values plus one per Allsky variable."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import AllskyConfigEntry, AllskyCoordinator
from .entity import AllskyEntity
from .variables import (
    MAX_STATE_LENGTH,
    NUMERIC_TYPES,
    VariableSpec,
    build_spec,
    duplicate_descriptions,
    numeric_value,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AllskyConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Allsky sensors and keep adding sensors for new variables."""
    coordinator = entry.runtime_data
    sensors: list[SensorEntity] = [
        AllskyStatusSensor(coordinator),
        AllskyLastImageSensor(coordinator),
    ]
    if coordinator.api.supports_version:
        sensors.append(AllskyVersionSensor(coordinator))
    async_add_entities(sensors)

    known: set[str] = set()

    @callback
    def _add_new_variables() -> None:
        variables = (coordinator.data or {}).get("variables") or {}
        duplicates = duplicate_descriptions(variables)
        new: list[AllskyVariableSensor] = []
        for key, meta in variables.items():
            if key in known:
                continue
            spec = build_spec(key, meta, duplicates)
            if spec.platform != "sensor":
                continue
            known.add(key)
            new.append(AllskyVariableSensor(coordinator, spec))
        if new:
            async_add_entities(new)

    _add_new_variables()
    entry.async_on_unload(coordinator.async_add_listener(_add_new_variables))


class AllskyStatusSensor(AllskyEntity, SensorEntity):
    """Allsky's own status text (Running, Stopped, ...)."""

    _attr_translation_key = "status"

    def __init__(self, coordinator: AllskyCoordinator) -> None:
        super().__init__(coordinator, "status")

    @property
    def native_value(self) -> str | None:
        return self.state_data.get("allsky", {}).get("status")


class AllskyLastImageSensor(AllskyEntity, SensorEntity):
    """When the latest image was written."""

    _attr_translation_key = "last_image"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: AllskyCoordinator) -> None:
        super().__init__(coordinator, "last_image")

    @property
    def native_value(self) -> datetime | None:
        updated = self.state_data.get("image", {}).get("updated")
        return datetime.fromtimestamp(updated, UTC) if updated else None


class AllskyVersionSensor(AllskyEntity, SensorEntity):
    """Installed Allsky release."""

    _attr_translation_key = "version"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: AllskyCoordinator) -> None:
        super().__init__(coordinator, "version")

    @property
    def native_value(self) -> str | None:
        return self.state_data.get("allsky", {}).get("version") or None


class AllskyVariableSensor(AllskyEntity, SensorEntity):
    """One Allsky variable (core, module or custom)."""

    def __init__(self, coordinator: AllskyCoordinator, spec: VariableSpec) -> None:
        super().__init__(coordinator, f"var_{spec.key}")
        self._key = spec.key
        self._attr_name = spec.name
        self._attr_device_class = spec.device_class
        self._attr_native_unit_of_measurement = spec.unit
        self._attr_state_class = spec.state_class
        self._attr_entity_registry_enabled_default = spec.enabled
        self._attr_entity_category = spec.category
        self._attr_icon = spec.icon
        if spec.suggested_unit:
            self._attr_suggested_unit_of_measurement = spec.suggested_unit

    @property
    def _variable(self) -> dict[str, Any]:
        return (self.state_data.get("variables") or {}).get(self._key) or {}

    @property
    def native_value(self) -> float | int | str | None:
        variable = self._variable
        value = variable.get("value")
        if value is None or value == "":
            return None
        if str(variable.get("type", "")).lower() in NUMERIC_TYPES:
            return numeric_value(value)
        return str(value)[:MAX_STATE_LENGTH]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        variable = self._variable
        return {
            "variable": self._key,
            "group": variable.get("group"),
            "source": variable.get("source"),
        }
