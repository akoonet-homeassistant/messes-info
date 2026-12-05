"""Calendrier des messes."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import Mass
from .coordinator import MessesInfoConfigEntry
from .entity import MessesInfoEntity

PARALLEL_UPDATES = 0


def _event(mass: Mass) -> CalendarEvent:
    lines = [f"Paroisse : {mass.church.community}"] if mass.church.community else []
    if mass.comment:
        lines.append(mass.comment)
    if mass.distance_km is not None:
        lines.append(f"Distance : {mass.distance_km:.1f} km")
    return CalendarEvent(
        start=mass.start,
        end=mass.end,
        summary=mass.summary,
        location=mass.church.full_address or mass.church.name,
        description="\n".join(lines) or None,
        uid=mass.uid,
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MessesInfoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Ajoute le calendrier."""
    async_add_entities([MessesInfoCalendar(entry.runtime_data, "calendrier")])


class MessesInfoCalendar(MessesInfoEntity, CalendarEntity):
    """Toutes les messes de la période configurée."""

    @property
    def event(self) -> CalendarEvent | None:
        """Célébration en cours ou prochaine."""
        now = dt_util.now()
        for mass in self.coordinator.data.masses:
            if mass.end > now:
                return _event(mass)
        return None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Événements de l'intervalle demandé."""
        return [
            _event(m)
            for m in self.coordinator.data.masses
            if m.end > start_date and m.start < end_date
        ]
