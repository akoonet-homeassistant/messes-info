"""Coordinateur de mise à jour Messes Info."""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_LATITUDE, ATTR_LONGITUDE
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_time,
    async_track_state_change_event,
)
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    Church,
    Mass,
    MessesInfoClient,
    MessesInfoError,
    geo_query,
    haversine_km,
)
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
    CONF_RADIUS,
    CONF_SCAN_INTERVAL,
    CONF_TRACKED_ENTITY,
    CONF_WATCH_TIMES,
    DEFAULT_ALL_CELEBRATIONS,
    DEFAULT_DAYS_AHEAD,
    DEFAULT_MOVE_THRESHOLD,
    DEFAULT_NUMBERED,
    DEFAULT_PARISH_RADIUS,
    DEFAULT_RADIUS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_NUMBERED,
    MAX_WATCH_TIMES,
    MIN_REFRESH_COOLDOWN,
    MODE_AROUND,
    MODE_PARISH,
)

_LOGGER = logging.getLogger(__name__)

type MessesInfoConfigEntry = ConfigEntry[MessesInfoCoordinator]

_TIME_TOKEN = re.compile(r"^([01]?\d|2[0-3])\s*[:hH]\s*([0-5]\d)?$")


def parse_watch_times(raw: Any) -> list[str]:
    """« 18:30, 10h30 ; 9h » -> ["09:00", "10:30", "18:30"] ; ValueError si illisible."""
    if raw is None:
        return []
    if isinstance(raw, (list, tuple)):
        tokens = [str(t) for t in raw]
    else:
        tokens = re.split(r"[,;\s]+", str(raw).strip())
    times: set[str] = set()
    for token in tokens:
        token = token.strip()
        if not token:
            continue
        match = _TIME_TOKEN.match(token)
        if not match:
            raise ValueError(token)
        times.add(f"{int(match.group(1)):02d}:{match.group(2) or '00'}")
    if len(times) > MAX_WATCH_TIMES:
        raise ValueError("trop d'heures")
    return sorted(times)


@dataclass(slots=True)
class MessesInfoData:
    """Résultat d'une mise à jour."""

    masses: list[Mass] = field(default_factory=list)
    search_latitude: float | None = None
    search_longitude: float | None = None
    nearest_church: Church | None = None
    nearest_distance_km: float | None = None
    position_available: bool = True
    last_update: datetime | None = None

    def upcoming(self, now: datetime | None = None) -> list[Mass]:
        """Célébrations pas encore commencées."""
        now = now or dt_util.now()
        return [m for m in self.masses if m.start > now]


def _entity_position(hass: HomeAssistant, entity_id: str) -> tuple[float, float] | None:
    state = hass.states.get(entity_id)
    if state is None:
        return None
    try:
        lat = float(state.attributes[ATTR_LATITUDE])
        lon = float(state.attributes[ATTR_LONGITUDE])
    except (KeyError, TypeError, ValueError):
        return None
    return lat, lon


class MessesInfoCoordinator(DataUpdateCoordinator[MessesInfoData]):
    """Récupère les horaires de messes."""

    config_entry: MessesInfoConfigEntry

    def __init__(self, hass: HomeAssistant, entry: MessesInfoConfigEntry) -> None:
        """Initialise le coordinateur."""
        self.mode: str = entry.data[CONF_MODE]
        opts = {**entry.data, **entry.options}
        self.days_ahead = int(opts.get(CONF_DAYS_AHEAD, DEFAULT_DAYS_AHEAD))
        self.all_celebrations = bool(opts.get(CONF_ALL_CELEBRATIONS, DEFAULT_ALL_CELEBRATIONS))
        self.radius = float(
            opts.get(CONF_RADIUS, DEFAULT_RADIUS if self.mode == MODE_AROUND else DEFAULT_PARISH_RADIUS)
        )
        self.move_threshold = float(opts.get(CONF_MOVE_THRESHOLD, DEFAULT_MOVE_THRESHOLD))
        self.numbered = max(0, min(MAX_NUMBERED, int(opts.get(CONF_NUMBERED, DEFAULT_NUMBERED))))
        try:
            self.watch_times = parse_watch_times(opts.get(CONF_WATCH_TIMES))
        except ValueError:
            self.watch_times = []
        self.tracked_entity: str | None = entry.data.get(CONF_TRACKED_ENTITY)
        self.community_id: str | None = entry.data.get(CONF_COMMUNITY_ID)
        self.community_name: str | None = entry.data.get(CONF_COMMUNITY_NAME)
        self.client = MessesInfoClient(async_get_clientsession(hass))
        self._last_fetch: float | None = None
        self._pending_refresh: CALLBACK_TYPE | None = None
        self._tick: CALLBACK_TYPE | None = None
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(
                hours=int(opts.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
            ),
        )

    # ------------------------------------------------------------------ position
    def _search_position(self) -> tuple[float, float] | None:
        if self.mode == MODE_PARISH:
            data = self.config_entry.data
            return float(data[CONF_LATITUDE]), float(data[CONF_LONGITUDE])
        if not self.tracked_entity:
            return None
        return _entity_position(self.hass, self.tracked_entity)

    @callback
    def async_start_tracking(self) -> CALLBACK_TYPE | None:
        """Relance une recherche lorsque la personne se déplace."""
        if self.mode != MODE_AROUND or not self.tracked_entity:
            return None

        @callback
        def _moved(event: Event[EventStateChangedData]) -> None:
            new = event.data["new_state"]
            if new is None or self.data is None:
                return
            try:
                lat = float(new.attributes[ATTR_LATITUDE])
                lon = float(new.attributes[ATTR_LONGITUDE])
            except (KeyError, TypeError, ValueError):
                return
            prev_lat, prev_lon = self.data.search_latitude, self.data.search_longitude
            if (
                prev_lat is not None
                and prev_lon is not None
                and haversine_km(prev_lat, prev_lon, lat, lon) < self.move_threshold
            ):
                return
            self._schedule_refresh_after_move()

        return async_track_state_change_event(self.hass, [self.tracked_entity], _moved)

    @callback
    def _schedule_refresh_after_move(self) -> None:
        if self._pending_refresh is not None:
            return
        wait = (
            0.0
            if self._last_fetch is None
            else MIN_REFRESH_COOLDOWN - (time.monotonic() - self._last_fetch)
        )

        @callback
        def _run(_now: Any = None) -> None:
            self._pending_refresh = None
            self.hass.async_create_task(self.async_request_refresh())

        if wait <= 0:
            _run()
        else:
            self._pending_refresh = async_call_later(self.hass, wait, _run)

    @callback
    def async_cancel_pending(self) -> None:
        """Annule les rafraîchissements et réveils programmés."""
        if self._pending_refresh is not None:
            self._pending_refresh()
            self._pending_refresh = None
        if self._tick is not None:
            self._tick()
            self._tick = None

    # ------------------------------------------------------------------ réveil
    @callback
    def async_update_listeners(self) -> None:
        """Met à jour les entités puis programme le prochain réveil.

        Les capteurs « prochaine messe » / « Messe N » doivent glisser dès qu'une
        messe commence, sans attendre la prochaine interrogation de messes.info.
        """
        super().async_update_listeners()
        self._schedule_tick()

    @callback
    def _schedule_tick(self) -> None:
        if self._tick is not None:
            self._tick()
            self._tick = None
        if self.data is None:
            return
        now = dt_util.now()
        moments = [m.start for m in self.data.masses if m.start > now]
        moments += [m.end for m in self.data.masses if m.start <= now < m.end]
        if not moments:
            return

        @callback
        def _wake(_now: datetime) -> None:
            self._tick = None
            self.async_update_listeners()

        self._tick = async_track_point_in_time(
            self.hass, _wake, min(moments) + timedelta(seconds=1)
        )

    # ------------------------------------------------------------------ update
    async def _async_update_data(self) -> MessesInfoData:
        position = self._search_position()
        if position is None:
            if self.data is not None:
                _LOGGER.debug("Position de %s indisponible, données conservées", self.tracked_entity)
                self.data.position_available = False
                return self.data
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="position_unavailable",
                translation_placeholders={"entity": str(self.tracked_entity)},
            )

        lat, lon = position
        today = dt_util.now().date()
        days = [today + timedelta(days=i) for i in range(self.days_ahead)]
        try:
            masses = await self.client.masses_for_days(
                geo_query(lat, lon), days, all_celebrations=self.all_celebrations
            )
        except MessesInfoError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="api_error",
                translation_placeholders={"error": str(err)},
            ) from err
        self._last_fetch = time.monotonic()

        kept: list[Mass] = []
        nearest: Church | None = None
        nearest_km: float | None = None
        for mass in masses:
            church = mass.church
            if church.latitude is not None and church.longitude is not None:
                mass.distance_km = haversine_km(lat, lon, church.latitude, church.longitude)
            if self.mode == MODE_PARISH:
                if not self._in_parish(church):
                    continue
            elif mass.distance_km is None or mass.distance_km > self.radius:
                continue
            kept.append(mass)
            if mass.distance_km is not None and (nearest_km is None or mass.distance_km < nearest_km):
                nearest, nearest_km = church, mass.distance_km

        return MessesInfoData(
            masses=kept,
            search_latitude=lat,
            search_longitude=lon,
            nearest_church=nearest,
            nearest_distance_km=nearest_km,
            position_available=True,
            last_update=dt_util.utcnow(),
        )

    def _in_parish(self, church: Church) -> bool:
        if self.community_id and church.community_id:
            return church.community_id == self.community_id
        return bool(self.community_name) and church.community.casefold() == str(
            self.community_name
        ).casefold()
