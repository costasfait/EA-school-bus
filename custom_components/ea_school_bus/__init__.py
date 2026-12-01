"""EA School Bus: tracks the Ελληνογερμανική Αγωγή school bus from parents.ea.gr."""
from __future__ import annotations

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import EAAuthError, EAClient
from .const import CONF_SST_ID, DOMAIN, PLATFORMS
from .coordinator import EABusCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
BUS_PICTURE_URL = "/ea_school_bus/bus.svg"


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Serve the yellow-bus picture used as the tracker's map marker."""
    from pathlib import Path
    from homeassistant.components.http import StaticPathConfig

    await hass.http.async_register_static_paths([
        StaticPathConfig(BUS_PICTURE_URL, str(Path(__file__).parent / "www" / "bus.svg"), True)
    ])
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # own cookie jar: the portal uses an ASP session cookie
    session = async_create_clientsession(hass, cookie_jar=aiohttp.CookieJar())
    client = EAClient(session, entry.data[CONF_EMAIL], entry.data[CONF_PASSWORD],
                      entry.data.get(CONF_SST_ID, ""))
    try:
        await client.login()
    except EAAuthError as err:
        await session.close()
        raise ConfigEntryAuthFailed(str(err)) from err
    except (aiohttp.ClientError, TimeoutError) as err:
        await session.close()
        raise ConfigEntryNotReady(f"parents.ea.gr unreachable: {err}") from err

    coordinator = EABusCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = (coordinator, session)
    entry.async_on_unload(entry.add_update_listener(_reload_on_options))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _reload_on_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        _, session = hass.data[DOMAIN].pop(entry.entry_id)
        await session.close()
    return ok
