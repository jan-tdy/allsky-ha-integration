"""Buttons that control the Allsky capture service."""

from __future__ import annotations

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import AllskyError
from .const import ACTION_RESTART, ACTION_START, ACTION_STOP
from .coordinator import AllskyConfigEntry, AllskyCoordinator
from .entity import AllskyEntity

BUTTONS = (ACTION_START, ACTION_STOP, ACTION_RESTART)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AllskyConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the control buttons."""
    coordinator = entry.runtime_data
    async_add_entities(
        AllskyControlButton(coordinator, action)
        for action in BUTTONS
        if action != ACTION_STOP or coordinator.api.supports_stop
    )


class AllskyControlButton(AllskyEntity, ButtonEntity):
    """Start, stop or restart capture."""

    def __init__(self, coordinator: AllskyCoordinator, action: str) -> None:
        super().__init__(coordinator, f"control_{action}")
        self._action = action
        self._attr_translation_key = f"{action}_capture"
        if action == ACTION_RESTART:
            self._attr_device_class = ButtonDeviceClass.RESTART

    async def async_press(self) -> None:
        try:
            await self.coordinator.api.async_control(self._action)
        except AllskyError as err:
            raise HomeAssistantError(f"Allsky {self._action} failed: {err}") from err
        await self.coordinator.async_request_refresh()
