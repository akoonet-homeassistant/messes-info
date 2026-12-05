"""Assistant de configuration Messes Info."""

from __future__ import annotations

import logging
from statistics import fmean
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import ATTR_LATITUDE, ATTR_LONGITUDE
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import Church, MessesInfoClient, MessesInfoError, sanitize_query
from .coordinator import parse_watch_times
from .const import (
    CONF_ALL_CELEBRATIONS,
    CONF_COMMUNITY_ID,
    CONF_COMMUNITY_NAME,
    CONF_DAYS_AHEAD,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_MODE,
    CONF_MOVE_THRESHOLD,
    CONF_NUMBERED,
    CONF_NAME,
    CONF_QUERY,
    CONF_RADIUS,
    CONF_SCAN_INTERVAL,
    CONF_TRACKED_ENTITY,
    CONF_WATCH_TIMES,
    DEFAULT_ALL_CELEBRATIONS,
    DEFAULT_DAYS_AHEAD,
    DEFAULT_MOVE_THRESHOLD,
    DEFAULT_NUMBERED,
    DEFAULT_RADIUS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_NUMBERED,
    MODE_AROUND,
    MODE_PARISH,
)

_LOGGER = logging.getLogger(__name__)

_DAYS_SELECTOR = selector.NumberSelector(
    selector.NumberSelectorConfig(min=1, max=14, step=1, mode=selector.NumberSelectorMode.BOX)
)
_RADIUS_SELECTOR = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=0.5, max=50, step=0.5, unit_of_measurement="km", mode=selector.NumberSelectorMode.BOX
    )
)
_INTERVAL_SELECTOR = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=1, max=24, step=1, unit_of_measurement="h", mode=selector.NumberSelectorMode.BOX
    )
)
_NUMBERED_SELECTOR = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=0, max=MAX_NUMBERED, step=1, mode=selector.NumberSelectorMode.BOX
    )
)
_MOVE_SELECTOR = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=0.2, max=20, step=0.1, unit_of_measurement="km", mode=selector.NumberSelectorMode.BOX
    )
)


def _parishes(churches: dict[str, Church]) -> dict[str, dict[str, Any]]:
    """Regroupe les lieux par paroisse (communauté)."""
    parishes: dict[str, dict[str, Any]] = {}
    for church in churches.values():
        key = church.community_id or church.community
        if not key:
            continue
        item = parishes.setdefault(
            key,
            {"name": church.community or key, "type": church.community_type, "churches": []},
        )
        item["churches"].append(church)
    return parishes


class MessesInfoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Gère l'ajout d'une source d'horaires."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialise l'assistant."""
        self._query: str = ""
        self._parishes: dict[str, dict[str, Any]] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Options."""
        return MessesInfoOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choix du mode."""
        return self.async_show_menu(step_id="user", menu_options=[MODE_PARISH, MODE_AROUND])

    # ------------------------------------------------------------- Ma paroisse
    async def async_step_parish(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Recherche d'une paroisse par commune, code postal ou nom."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._query = sanitize_query(user_input[CONF_QUERY])
            if len(self._query) < 2:
                errors[CONF_QUERY] = "query_too_short"
            else:
                client = MessesInfoClient(async_get_clientsession(self.hass))
                try:
                    _, churches = await client.search(self._query)
                except MessesInfoError:
                    errors["base"] = "cannot_connect"
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("Erreur inattendue lors de la recherche")
                    errors["base"] = "unknown"
                else:
                    self._parishes = _parishes(churches)
                    if not self._parishes:
                        errors[CONF_QUERY] = "no_parish"
                    else:
                        return await self.async_step_parish_select()

        return self.async_show_form(
            step_id="parish",
            data_schema=vol.Schema(
                {vol.Required(CONF_QUERY, default=self._query): selector.TextSelector()}
            ),
            errors=errors,
        )

    async def async_step_parish_select(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choix de la paroisse dans les résultats."""
        if user_input is not None:
            key = user_input[CONF_COMMUNITY_ID]
            parish = self._parishes[key]
            churches: list[Church] = parish["churches"]
            located = [c for c in churches if c.latitude is not None and c.longitude is not None]
            if not located:
                return self.async_abort(reason="no_coordinates")
            await self.async_set_unique_id(f"{MODE_PARISH}_{key}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=parish["name"],
                data={
                    CONF_MODE: MODE_PARISH,
                    CONF_QUERY: self._query,
                    CONF_COMMUNITY_ID: key,
                    CONF_COMMUNITY_NAME: parish["name"],
                    CONF_LATITUDE: fmean(c.latitude for c in located),  # type: ignore[misc]
                    CONF_LONGITUDE: fmean(c.longitude for c in located),  # type: ignore[misc]
                },
                options={
                    CONF_DAYS_AHEAD: user_input.get(CONF_DAYS_AHEAD, DEFAULT_DAYS_AHEAD),
                    CONF_ALL_CELEBRATIONS: user_input.get(
                        CONF_ALL_CELEBRATIONS, DEFAULT_ALL_CELEBRATIONS
                    ),
                    CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                },
            )

        options = [
            selector.SelectOptionDict(
                value=key,
                label=(
                    f"{p['name']} — "
                    + ", ".join(sorted({c.city.title() for c in p["churches"] if c.city}))
                    + f" ({len(p['churches'])})"
                ),
            )
            for key, p in sorted(self._parishes.items(), key=lambda kv: kv[1]["name"])
        ]
        return self.async_show_form(
            step_id="parish_select",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_COMMUNITY_ID): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=options, mode=selector.SelectSelectorMode.LIST
                        )
                    ),
                    vol.Required(CONF_DAYS_AHEAD, default=DEFAULT_DAYS_AHEAD): _DAYS_SELECTOR,
                    vol.Required(
                        CONF_ALL_CELEBRATIONS, default=DEFAULT_ALL_CELEBRATIONS
                    ): selector.BooleanSelector(),
                }
            ),
            description_placeholders={"count": str(len(options)), "query": self._query},
        )

    # ------------------------------------------------------- Autour de quelqu'un
    async def async_step_around(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Paroisses autour d'une personne (ou d'un traceur, d'une zone)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            entity_id = user_input[CONF_TRACKED_ENTITY]
            state = self.hass.states.get(entity_id)
            if state is None:
                errors[CONF_TRACKED_ENTITY] = "entity_not_found"
            elif (
                state.attributes.get(ATTR_LATITUDE) is None
                or state.attributes.get(ATTR_LONGITUDE) is None
            ):
                errors[CONF_TRACKED_ENTITY] = "no_position"
            else:
                radius = float(user_input[CONF_RADIUS])
                await self.async_set_unique_id(f"{MODE_AROUND}_{entity_id}_{radius:g}")
                self._abort_if_unique_id_configured()
                name = str(user_input.get(CONF_NAME) or "").strip() or (
                    f"{state.name} ({radius:g} km)"
                )
                return self.async_create_entry(
                    title=name[:80],
                    data={CONF_MODE: MODE_AROUND, CONF_TRACKED_ENTITY: entity_id},
                    options={
                        CONF_RADIUS: radius,
                        CONF_DAYS_AHEAD: user_input[CONF_DAYS_AHEAD],
                        CONF_ALL_CELEBRATIONS: user_input[CONF_ALL_CELEBRATIONS],
                        CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                        CONF_MOVE_THRESHOLD: DEFAULT_MOVE_THRESHOLD,
                    },
                )

        return self.async_show_form(
            step_id="around",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_TRACKED_ENTITY): selector.EntitySelector(
                        selector.EntitySelectorConfig(domain=["person", "device_tracker", "zone"])
                    ),
                    vol.Required(CONF_RADIUS, default=DEFAULT_RADIUS): _RADIUS_SELECTOR,
                    vol.Required(CONF_DAYS_AHEAD, default=DEFAULT_DAYS_AHEAD): _DAYS_SELECTOR,
                    vol.Required(
                        CONF_ALL_CELEBRATIONS, default=DEFAULT_ALL_CELEBRATIONS
                    ): selector.BooleanSelector(),
                    vol.Optional(CONF_NAME): selector.TextSelector(),
                }
            ),
            errors=errors,
        )


class MessesInfoOptionsFlow(OptionsFlow):
    """Options modifiables après installation."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Formulaire d'options."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                times = parse_watch_times(user_input.get(CONF_WATCH_TIMES))
            except ValueError:
                errors[CONF_WATCH_TIMES] = "invalid_times"
            else:
                return self.async_create_entry(
                    data={**user_input, CONF_WATCH_TIMES: ", ".join(times)}
                )

        opts = {**self.config_entry.options, **(user_input or {})}
        schema: dict[Any, Any] = {
            vol.Required(
                CONF_DAYS_AHEAD, default=opts.get(CONF_DAYS_AHEAD, DEFAULT_DAYS_AHEAD)
            ): _DAYS_SELECTOR,
            vol.Required(
                CONF_ALL_CELEBRATIONS,
                default=opts.get(CONF_ALL_CELEBRATIONS, DEFAULT_ALL_CELEBRATIONS),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_SCAN_INTERVAL, default=opts.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ): _INTERVAL_SELECTOR,
            vol.Required(
                CONF_NUMBERED, default=opts.get(CONF_NUMBERED, DEFAULT_NUMBERED)
            ): _NUMBERED_SELECTOR,
            vol.Optional(
                CONF_WATCH_TIMES,
                description={"suggested_value": opts.get(CONF_WATCH_TIMES, "")},
            ): selector.TextSelector(),
        }
        if self.config_entry.data[CONF_MODE] == MODE_AROUND:
            schema[
                vol.Required(CONF_RADIUS, default=opts.get(CONF_RADIUS, DEFAULT_RADIUS))
            ] = _RADIUS_SELECTOR
            schema[
                vol.Required(
                    CONF_MOVE_THRESHOLD, default=opts.get(CONF_MOVE_THRESHOLD, DEFAULT_MOVE_THRESHOLD)
                )
            ] = _MOVE_SELECTOR
        return self.async_show_form(
            step_id="init", data_schema=vol.Schema(schema), errors=errors
        )
