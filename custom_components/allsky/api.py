"""Client for the API served by the Allsky add-on."""

from __future__ import annotations

from typing import Any

import aiohttp

from .const import CONTROL_TIMEOUT, REQUEST_TIMEOUT


class AllskyError(Exception):
    """Base error for the Allsky API."""


class AllskyConnectionError(AllskyError):
    """The add-on could not be reached."""


class AllskyAuthError(AllskyError):
    """The add-on rejected the token."""


class AllskyApi:
    """Thin async wrapper around the add-on's HTTP API."""

    def __init__(
        self, session: aiohttp.ClientSession, host: str, port: int, token: str
    ) -> None:
        self._session = session
        self._base = f"http://{host}:{port}/api/v1"
        self._headers = {"Authorization": f"Bearer {token}"}

    async def _request(
        self,
        method: str,
        path: str,
        *,
        timeout: int = REQUEST_TIMEOUT,
        headers: dict[str, str] | None = None,
        json: dict[str, Any] | None = None,
    ) -> aiohttp.ClientResponse:
        try:
            resp = await self._session.request(
                method,
                f"{self._base}{path}",
                headers={**self._headers, **(headers or {})},
                json=json,
                timeout=aiohttp.ClientTimeout(total=timeout),
            )
        except (aiohttp.ClientError, TimeoutError) as err:
            raise AllskyConnectionError(str(err)) from err
        if resp.status in (401, 403):
            resp.release()
            raise AllskyAuthError("Invalid token")
        return resp

    async def async_get_state(self) -> dict[str, Any]:
        """Return the full add-on state."""
        resp = await self._request("GET", "/state")
        try:
            if resp.status != 200:
                raise AllskyConnectionError(f"Unexpected status {resp.status}")
            return await resp.json(content_type=None)
        except (aiohttp.ClientError, ValueError) as err:
            raise AllskyConnectionError(str(err)) from err
        finally:
            resp.release()

    async def async_get_media(
        self, kind: str, etag: str | None = None
    ) -> tuple[bytes | None, str | None]:
        """Fetch an image; returns (None, etag) when the cached copy is current."""
        headers = {"If-None-Match": etag} if etag else None
        resp = await self._request("GET", f"/media/{kind}", headers=headers)
        try:
            if resp.status == 304:
                return None, etag
            if resp.status == 404:
                return b"", None
            if resp.status != 200:
                raise AllskyConnectionError(f"Unexpected status {resp.status}")
            return await resp.read(), resp.headers.get("ETag")
        except aiohttp.ClientError as err:
            raise AllskyConnectionError(str(err)) from err
        finally:
            resp.release()

    async def async_control(self, action: str) -> None:
        """Start, stop or restart capture."""
        resp = await self._request(
            "POST", "/control", timeout=CONTROL_TIMEOUT, json={"action": action}
        )
        try:
            if resp.status != 200:
                message = ""
                try:
                    message = (await resp.json(content_type=None)).get("message", "")
                except (aiohttp.ClientError, ValueError, AttributeError):
                    pass
                raise AllskyError(message or f"Control request failed ({resp.status})")
        finally:
            resp.release()
