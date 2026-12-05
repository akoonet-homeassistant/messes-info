"""Intégration Messes Info pour Home Assistant (non officielle)."""

from __future__ import annotations

from datetime import date

import voluptuous as vol

from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import MessesInfoClient, MessesInfoError, sanitize_query
from .const import DOMAIN, SERVICE_REFRESH, SERVICE_SEARCH
from .coordinator import MessesInfoConfigEntry, MessesInfoCoordinator

PLATFORMS: list[Platform] = [Platform.BUTTON, Platform.CALENDAR, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SEARCH_SCHEMA = vol.Schema(
    {
        vol.Required("recherche"): vol.All(cv.string, vol.Length(min=2, max=200)),
        vol.Optional("date"): cv.date,
        vol.Optional("toutes_celebrations", default=False): cv.boolean,
        vol.Optional("limite", default=20): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Déclare les actions (services) de l'intégration."""

    async def _search(call: ServiceCall) -> ServiceResponse:
        query = sanitize_query(call.data["recherche"])
        day: date | None = call.data.get("date")
        if day:
            query = f"{query} {day.strftime('%d-%m-%Y')}"
        if call.data["toutes_celebrations"]:
            query = f"{query} all-celebration"
        client = MessesInfoClient(async_get_clientsession(hass))
        try:
            masses, _ = await client.search(query)
        except MessesInfoError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="api_error",
                translation_placeholders={"error": str(err)},
            ) from err
        limit: int = call.data["limite"]
        return {"messes": [m.as_dict() for m in masses[:limit]]}

    async def _refresh(call: ServiceCall) -> None:
        entries: list[MessesInfoConfigEntry] = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_loaded")
        for entry in entries:
            await entry.runtime_data.async_request_refresh()

    hass.services.async_register(
        DOMAIN, SERVICE_SEARCH, _search, schema=SEARCH_SCHEMA, supports_response=SupportsResponse.ONLY
    )
    hass.services.async_register(DOMAIN, SERVICE_REFRESH, _refresh)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: MessesInfoConfigEntry) -> bool:
    """Configure une entrée."""
    coordinator = MessesInfoCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    unsub = coordinator.async_start_tracking()
    if unsub is not None:
        entry.async_on_unload(unsub)
    entry.async_on_unload(coordinator.async_cancel_pending)
    entry.async_on_unload(entry.add_update_listener(_async_reload))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_reload(hass: HomeAssistant, entry: MessesInfoConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: MessesInfoConfigEntry) -> bool:
    """Décharge une entrée."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
