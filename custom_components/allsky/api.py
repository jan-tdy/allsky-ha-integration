"""Clients for the Allsky add-on API and the API of a stock Allsky install."""

from __future__ import annotations

import time
from email.utils import parsedate_to_datetime
from typing import Any

import aiohttp

from .const import (
    ACTION_RESTART,
    ACTION_START,
    ACTION_STOP,
    CONTROL_TIMEOUT,
    MEDIA_IMAGE,
    REQUEST_TIMEOUT,
)


class AllskyError(Exception):
    """Base error for the Allsky API."""


class AllskyConnectionError(AllskyError):
    """The add-on could not be reached."""


class AllskyAuthError(AllskyError):
    """The add-on rejected the token."""


class AllskyApi:
    """Thin async wrapper around the add-on's HTTP API."""

    supports_stop = True
    supports_media = True
    supports_version = True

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


NATIVE_ACTIONS = {ACTION_START: "start", ACTION_RESTART: "restart"}


class AllskyNativeApi:
    """Client for a stock Allsky install.

    Talks to Allsky's own server (JWT login, /allsky/status, /allsky/start,
    /allsky/restart) and fetches the current image from its web server.
    """

    supports_stop = False
    supports_media = False
    supports_version = False

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        port: int,
        username: str,
        password: str,
        web_port: int,
        image_file: str,
    ) -> None:
        self._session = session
        self._base = f"http://{host}:{port}"
        self._image_url = f"http://{host}:{web_port}/current/{image_file}"
        self._username = username
        self._password = password
        self._jwt: str | None = None

    async def _login(self) -> None:
        try:
            async with self._session.post(
                f"{self._base}/login",
                json={"username": self._username, "password": self._password},
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
            ) as resp:
                if resp.status in (400, 401, 403):
                    raise AllskyAuthError("Invalid credentials")
                if resp.status != 200:
                    raise AllskyConnectionError(f"Login failed ({resp.status})")
                self._jwt = (await resp.json(content_type=None))["access_token"]
        except (aiohttp.ClientError, TimeoutError, KeyError, ValueError) as err:
            raise AllskyConnectionError(str(err)) from err

    async def _call(self, path: str, timeout: int = REQUEST_TIMEOUT) -> tuple[int, Any]:
        """GET an authenticated path, logging in again when the JWT is stale."""
        for attempt in (1, 2):
            if self._jwt is None:
                await self._login()
            try:
                async with self._session.get(
                    f"{self._base}{path}",
                    headers={"Authorization": f"Bearer {self._jwt}"},
                    timeout=aiohttp.ClientTimeout(total=timeout),
                ) as resp:
                    if resp.status == 401:
                        self._jwt = None
                        if attempt == 2:
                            raise AllskyAuthError("Invalid credentials")
                        continue
                    if resp.status == 403:
                        raise AllskyError("This Allsky user may not do that")
                    body = await resp.json(content_type=None)
                    return resp.status, body
            except (aiohttp.ClientError, TimeoutError, ValueError) as err:
                raise AllskyConnectionError(str(err)) from err
        raise AllskyAuthError("Invalid credentials")

    async def _image_updated(self) -> float | None:
        """Modification time of the current image, None when it is missing."""
        try:
            async with self._session.head(
                self._image_url, timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
            ) as resp:
                if resp.status != 200:
                    return None
                modified = resp.headers.get("Last-Modified")
        except (aiohttp.ClientError, TimeoutError):
            return None
        try:
            return parsedate_to_datetime(modified).timestamp() if modified else None
        except (TypeError, ValueError):
            return None

    async def async_get_state(self) -> dict[str, Any]:
        """Return the state in the shape the add-on API uses."""
        status, body = await self._call("/allsky/status")
        if status != 200 or not isinstance(body, dict):
            raise AllskyConnectionError(f"Unexpected status {status}")
        allsky = body.get("allsky") or {}
        text = allsky.get("status") or "Unknown"
        updated = await self._image_updated()
        return {
            "api_version": 1,
            "time": time.time(),
            "allsky": {
                "version": None,
                "status": text,
                "status_timestamp": allsky.get("timestamp"),
                "service": "active" if text == "Running" else "inactive",
                "paused": False,
                "installed": True,
            },
            "camera": {},
            "day_night": None,
            "image": {"available": updated is not None, "updated": updated},
            "media": {},
            "variables": {},
        }

    async def async_get_media(
        self, kind: str, etag: str | None = None
    ) -> tuple[bytes | None, str | None]:
        """Fetch the current image; (None, etag) when the cached copy is current."""
        if kind != MEDIA_IMAGE:
            return b"", None
        headers = {"If-None-Match": etag} if etag else {}
        try:
            async with self._session.get(
                self._image_url,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
            ) as resp:
                if resp.status == 304:
                    return None, etag
                if resp.status == 404:
                    return b"", None
                if resp.status != 200:
                    raise AllskyConnectionError(f"Unexpected status {resp.status}")
                return await resp.read(), resp.headers.get("ETag")
        except (aiohttp.ClientError, TimeoutError) as err:
            raise AllskyConnectionError(str(err)) from err

    async def async_control(self, action: str) -> None:
        """Start or restart capture.

        Stopping is not offered: allskyserver.service is PartOf allsky.service,
        so stopping Allsky also stops the API and nothing could start it again.
        A restart drops the connection while the API restarts too; that is fine.
        """
        if action == ACTION_STOP or action not in NATIVE_ACTIONS:
            raise AllskyError(f"{action} is not supported by Allsky's own API")
        try:
            await self._call(f"/allsky/{NATIVE_ACTIONS[action]}", CONTROL_TIMEOUT)
        except AllskyConnectionError:
            if action != ACTION_RESTART:
                raise
