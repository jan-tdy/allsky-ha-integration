"""Camera entity serving the latest Allsky image."""

from __future__ import annotations

from homeassistant.components.camera import Camera
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import AllskyError
from .const import MEDIA_IMAGE
from .coordinator import AllskyConfigEntry, AllskyCoordinator
from .entity import AllskyEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AllskyConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Allsky camera."""
    async_add_entities([AllskyCamera(entry.runtime_data)])


class AllskyCamera(AllskyEntity, Camera):
    """The most recent image captured by Allsky."""

    _attr_translation_key = "sky"
    _attr_name = None
    _attr_content_type = "image/jpeg"

    def __init__(self, coordinator: AllskyCoordinator) -> None:
        AllskyEntity.__init__(self, coordinator, MEDIA_IMAGE)
        Camera.__init__(self)
        self._etag: str | None = None
        self._cached: bytes | None = None

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        try:
            data, etag = await self.coordinator.api.async_get_media(
                MEDIA_IMAGE, self._etag if self._cached else None
            )
        except AllskyError:
            return self._cached
        if data is None:
            return self._cached
        if not data:
            return None
        self._cached, self._etag = data, etag
        return data
