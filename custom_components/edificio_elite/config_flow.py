"""Config flow for Edificio Elite integration."""

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from aiohttp import ClientError
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, UnknownEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import API_BASE_URL, DOMAIN

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): str,
        vol.Required(CONF_PASSWORD): str,
    }
)

REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_PASSWORD): str})


class EliteClimateConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Edificio Elite."""

    VERSION = 1

    async def _async_validate_credentials(
        self, email: str, password: str
    ) -> str | None:
        """Return an error key, or None when the credentials are valid."""
        try:
            session = async_get_clientsession(self.hass)
            async with session.post(
                f"{API_BASE_URL}/auth/login",
                json={
                    "email": email,
                    "password": password,
                    "source": "home-assistant",
                },
            ) as resp:
                if resp.status == 200:
                    return None
                if resp.status in (401, 403):
                    return "invalid_auth"
                return "cannot_connect"
        except ClientError:
            return "cannot_connect"

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            error = await self._async_validate_credentials(
                user_input[CONF_EMAIL], user_input[CONF_PASSWORD]
            )
            if error is None:
                email_lower = user_input[CONF_EMAIL].lower()
                await self.async_set_unique_id(email_lower)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=email_lower, data=user_input)
            errors["base"] = error

        return self.async_show_form(
            step_id="user",
            data_schema=USER_SCHEMA,
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start the reauthentication flow."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the current password and store it."""
        try:
            entry = self._get_reauth_entry()
        except UnknownEntry:
            return self.async_abort(reason="reauth_entry_not_found")

        errors: dict[str, str] = {}

        if user_input is not None:
            error = await self._async_validate_credentials(
                entry.data[CONF_EMAIL], user_input[CONF_PASSWORD]
            )
            if error is None:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]},
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=REAUTH_SCHEMA,
            description_placeholders={"email": entry.data[CONF_EMAIL]},
            errors=errors,
        )
