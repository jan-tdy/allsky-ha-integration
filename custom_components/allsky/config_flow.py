"""Config flow for Allsky."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.hassio import HassioServiceInfo
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import AllskyApi, AllskyAuthError, AllskyConnectionError
from .const import CONF_TOKEN, DEFAULT_PORT, DOMAIN


class AllskyConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Allsky."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovered: dict[str, Any] = {}

    async def _async_validate(self, data: Mapping[str, Any]) -> dict[str, str]:
        api = AllskyApi(
            async_get_clientsession(self.hass),
            data[CONF_HOST],
            data[CONF_PORT],
            data[CONF_TOKEN],
        )
        try:
            await api.async_get_state()
        except AllskyAuthError:
            return {"base": "invalid_auth"}
        except AllskyConnectionError:
            return {"base": "cannot_connect"}
        return {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manual setup with host, port and token."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            data = {
                **user_input,
                CONF_HOST: host,
                CONF_TOKEN: user_input[CONF_TOKEN].strip(),
            }
            await self.async_set_unique_id(host.lower())
            self._abort_if_unique_id_configured()
            errors = await self._async_validate(data)
            if not errors:
                return self.async_create_entry(title="Allsky", data=data)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): str,
                    vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
                    vol.Required(CONF_TOKEN): str,
                }
            ),
            errors=errors,
        )

    async def async_step_hassio(
        self, discovery_info: HassioServiceInfo
    ) -> ConfigFlowResult:
        """Handle discovery announced by the Allsky add-on."""
        config = discovery_info.config
        data = {
            CONF_HOST: config[CONF_HOST],
            CONF_PORT: config.get(CONF_PORT, DEFAULT_PORT),
            CONF_TOKEN: config[CONF_TOKEN],
        }
        await self.async_set_unique_id(data[CONF_HOST].lower())
        self._abort_if_unique_id_configured(updates=data)
        self._discovered = data
        return await self.async_step_hassio_confirm()

    async def async_step_hassio_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm adding the discovered add-on."""
        if user_input is not None:
            errors = await self._async_validate(self._discovered)
            if errors:
                return self.async_abort(reason=errors["base"])
            return self.async_create_entry(title="Allsky", data=self._discovered)
        self._set_confirm_only()
        return self.async_show_form(step_id="hassio_confirm")

    async def async_step_zeroconf(
        self, discovery_info: ZeroconfServiceInfo
    ) -> ConfigFlowResult:
        """Handle an Allsky API advertised over mDNS by a standalone install."""
        hostname = discovery_info.hostname.rstrip(".").removesuffix(".local")
        host = discovery_info.host
        port = discovery_info.port or DEFAULT_PORT
        unique_id = (discovery_info.properties.get("id") or hostname).lower()
        await self.async_set_unique_id(unique_id)
        self._abort_if_unique_id_configured(updates={CONF_HOST: host, CONF_PORT: port})
        known = {host.lower(), hostname.lower(), f"{hostname.lower()}.local"}
        for entry in self._async_current_entries():
            if str(entry.data.get(CONF_HOST, "")).lower() in known:
                return self.async_abort(reason="already_configured")
        self._discovered = {CONF_HOST: host, CONF_PORT: port, "name": hostname}
        self.context["title_placeholders"] = {"name": hostname}
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the token of the discovered Allsky API."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {
                CONF_HOST: self._discovered[CONF_HOST],
                CONF_PORT: self._discovered[CONF_PORT],
                CONF_TOKEN: user_input[CONF_TOKEN].strip(),
            }
            errors = await self._async_validate(data)
            if not errors:
                return self.async_create_entry(
                    title=f"Allsky {self._discovered['name']}", data=data
                )
        return self.async_show_form(
            step_id="zeroconf_confirm",
            data_schema=vol.Schema({vol.Required(CONF_TOKEN): str}),
            description_placeholders={
                "name": self._discovered["name"],
                "host": self._discovered[CONF_HOST],
            },
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Ask for a new token after the add-on rejected the old one."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Collect the new token."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, CONF_TOKEN: user_input[CONF_TOKEN]}
            errors = await self._async_validate(data)
            if not errors:
                return self.async_update_reload_and_abort(entry, data=data)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_TOKEN): str}),
            errors=errors,
        )
