"""Image entities for Allsky keogram and startrails."""

from __future__ import annotations

from datetime import UTC, datetime

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import AllskyError
from .const import MEDIA_KEOGRAM, MEDIA_STARTRAILS
from .coordinator import AllskyConfigEntry, AllskyCoordinator
from .entity import AllskyEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AllskyConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up keogram and startrails images."""
    if not entry.runtime_data.api.supports_media:
        return
    async_add_entities(
        AllskyMediaImage(hass, entry.runtime_data, kind)
        for kind in (MEDIA_KEOGRAM, MEDIA_STARTRAILS)
    )


class AllskyMediaImage(AllskyEntity, ImageEntity):
    """The newest keogram or startrails image."""

    _attr_content_type = "image/jpeg"

    def __init__(
        self, hass: HomeAssistant, coordinator: AllskyCoordinator, kind: str
    ) -> None:
        AllskyEntity.__init__(self, coordinator, kind)
        ImageEntity.__init__(self, hass)
        self._kind = kind
        self._attr_translation_key = kind
        self._etag: str | None = None
        self._cached: bytes | None = None
        self._update_timestamp()

    @callback
    def _update_timestamp(self) -> None:
        updated = (self.state_data.get("media") or {}).get(self._kind)
        self._attr_image_last_updated = (
            datetime.fromtimestamp(updated, UTC) if updated else None
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update_timestamp()
        super()._handle_coordinator_update()

    async def async_image(self) -> bytes | None:
        try:
            data, etag = await self.coordinator.api.async_get_media(
                self._kind, self._etag if self._cached else None
            )
        except AllskyError:
            return self._cached
        if data is None:
            return self._cached
        if not data:
            return None
        self._cached, self._etag = data, etag
        return data
