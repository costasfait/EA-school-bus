"""Config + options flow."""
from __future__ import annotations

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, OptionsFlow
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import EAAuthError, EAClient
from .const import (
    CONF_DELIVERY_AFTER, CONF_DELIVERY_BEFORE, CONF_PICKUP_AFTER, CONF_PICKUP_BEFORE,
    CONF_POLL, CONF_SST_ID, DEFAULTS, DOMAIN,
)

USER_SCHEMA = vol.Schema({
    vol.Required(CONF_EMAIL): str,
    vol.Required(CONF_PASSWORD): str,
    vol.Optional(CONF_SST_ID, default=""): str,
})


async def _validate(hass, data) -> str | None:
    session = async_create_clientsession(hass, cookie_jar=aiohttp.CookieJar())
    try:
        await EAClient(session, data[CONF_EMAIL], data[CONF_PASSWORD]).login()
    except EAAuthError:
        return "invalid_auth"
    except (aiohttp.ClientError, TimeoutError):
        return "cannot_connect"
    finally:
        await session.close()
    return None


class EABusConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            await self.async_set_unique_id(
                f"{user_input[CONF_EMAIL].lower()}_{user_input.get(CONF_SST_ID, '')}")
            self._abort_if_unique_id_configured()
            if not (err := await _validate(self.hass, user_input)):
                return self.async_create_entry(title="EA School Bus", data=user_input)
            errors["base"] = err
        return self.async_show_form(step_id="user", data_schema=USER_SCHEMA, errors=errors)

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        errors = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            data = {**entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD]}
            if not (err := await _validate(self.hass, data)):
                return self.async_update_reload_and_abort(entry, data=data)
            errors["base"] = err
        return self.async_show_form(step_id="reauth_confirm", errors=errors,
                                    data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return EABusOptionsFlow()


class EABusOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        o = self.config_entry.options

        def rng(lo, hi):
            return vol.All(vol.Coerce(int), vol.Range(min=lo, max=hi))

        schema = vol.Schema({
            vol.Optional(CONF_POLL, default=o.get(CONF_POLL, DEFAULTS[CONF_POLL])): rng(20, 300),
            vol.Optional(CONF_PICKUP_BEFORE, default=o.get(CONF_PICKUP_BEFORE, DEFAULTS[CONF_PICKUP_BEFORE])): rng(0, 180),
            vol.Optional(CONF_PICKUP_AFTER, default=o.get(CONF_PICKUP_AFTER, DEFAULTS[CONF_PICKUP_AFTER])): rng(0, 180),
            vol.Optional(CONF_DELIVERY_BEFORE, default=o.get(CONF_DELIVERY_BEFORE, DEFAULTS[CONF_DELIVERY_BEFORE])): rng(0, 240),
            vol.Optional(CONF_DELIVERY_AFTER, default=o.get(CONF_DELIVERY_AFTER, DEFAULTS[CONF_DELIVERY_AFTER])): rng(0, 180),
        })
        return self.async_show_form(step_id="init", data_schema=schema)
