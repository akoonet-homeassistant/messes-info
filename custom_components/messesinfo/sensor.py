"""Capteurs Messes Info."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType

from .api import TZ_PARIS, Mass
from .const import ATTR_MASSES, DOMAIN, MAX_ATTR_MASSES, MAX_NUMBERED, MODE_AROUND
from .coordinator import MessesInfoConfigEntry, MessesInfoCoordinator, MessesInfoData
from .entity import MessesInfoEntity

PARALLEL_UPDATES = 0


def _next(data: MessesInfoData) -> Mass | None:
    upcoming = data.upcoming()
    return upcoming[0] if upcoming else None


def _is_sunday_mass(mass: Mass) -> bool:
    """Dimanche, ou samedi à partir de 17 h (messe anticipée), heure de Paris."""
    local = mass.start.astimezone(TZ_PARIS)
    return local.weekday() == 6 or (local.weekday() == 5 and local.hour >= 17)


def _next_sunday(data: MessesInfoData) -> Mass | None:
    return next((m for m in data.upcoming() if _is_sunday_mass(m)), None)


def _mass_attrs(mass: Mass | None) -> dict[str, Any]:
    return mass.as_dict() if mass else {}


@dataclass(frozen=True, kw_only=True)
class MessesInfoSensorDescription(SensorEntityDescription):
    """Description d'un capteur."""

    value_fn: Callable[[MessesInfoData], StateType | datetime]
    attrs_fn: Callable[[MessesInfoData, MessesInfoCoordinator], dict[str, Any]] = (
        lambda _d, _c: {}
    )
    around_only: bool = False


SENSORS: tuple[MessesInfoSensorDescription, ...] = (
    MessesInfoSensorDescription(
        key="prochaine_messe",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda d: m.start if (m := _next(d)) else None,
        attrs_fn=lambda d, _c: _mass_attrs(_next(d)),
    ),
    MessesInfoSensorDescription(
        key="prochaine_messe_eglise",
        value_fn=lambda d: m.church.name if (m := _next(d)) else None,
        attrs_fn=lambda d, _c: _mass_attrs(_next(d)),
    ),
    MessesInfoSensorDescription(
        key="prochaine_messe_dominicale",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda d: m.start if (m := _next_sunday(d)) else None,
        attrs_fn=lambda d, _c: _mass_attrs(_next_sunday(d)),
    ),
    MessesInfoSensorDescription(
        key="messes_a_venir",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: len(d.upcoming()),
        attrs_fn=lambda d, c: {
            ATTR_MASSES: [m.as_dict() for m in d.upcoming()[:MAX_ATTR_MASSES]],
            "jours": c.days_ahead,
            **({"rayon_km": c.radius} if c.mode == MODE_AROUND else {}),
            "position_disponible": d.position_available,
            "derniere_mise_a_jour": d.last_update.isoformat() if d.last_update else None,
        },
    ),
    MessesInfoSensorDescription(
        key="eglise_la_plus_proche",
        around_only=True,
        value_fn=lambda d: d.nearest_church.name if d.nearest_church else None,
        attrs_fn=lambda d, _c: (
            {
                "adresse": d.nearest_church.full_address,
                "ville": d.nearest_church.city.title(),
                "code_postal": d.nearest_church.zipcode,
                "paroisse": d.nearest_church.community,
                "latitude": d.nearest_church.latitude,
                "longitude": d.nearest_church.longitude,
            }
            if d.nearest_church
            else {}
        ),
    ),
    MessesInfoSensorDescription(
        key="distance_eglise_la_plus_proche",
        around_only=True,
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        suggested_display_precision=1,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: round(d.nearest_distance_km, 2)
        if d.nearest_distance_km is not None
        else None,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MessesInfoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Ajoute les capteurs."""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        MessesInfoSensor(coordinator, desc)
        for desc in SENSORS
        if not desc.around_only or coordinator.mode == MODE_AROUND
    ]
    entities.extend(
        MessesInfoNumberedSensor(coordinator, i) for i in range(1, coordinator.numbered + 1)
    )
    entities.extend(MessesInfoTimeSensor(coordinator, t) for t in coordinator.watch_times)
    async_add_entities(entities)

    # Supprime les capteurs numérotés devenus inutiles (nombre réduit dans les options).
    registry = er.async_get(hass)
    for index in range(coordinator.numbered + 1, MAX_NUMBERED + 1):
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_{MessesInfoNumberedSensor.key(index)}"
        )
        if entity_id:
            registry.async_remove(entity_id)

    # Supprime les capteurs « Messe de HHhMM » des heures retirées des options.
    keep = {f"{entry.entry_id}_{MessesInfoTimeSensor.key(t)}" for t in coordinator.watch_times}
    prefix = f"{entry.entry_id}_{MessesInfoTimeSensor.PREFIX}"
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if reg_entry.unique_id.startswith(prefix) and reg_entry.unique_id not in keep:
            registry.async_remove(reg_entry.entity_id)


class MessesInfoSensor(MessesInfoEntity, SensorEntity):
    """Capteur Messes Info."""

    entity_description: MessesInfoSensorDescription

    def __init__(
        self, coordinator: MessesInfoCoordinator, description: MessesInfoSensorDescription
    ) -> None:
        """Initialise le capteur."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> StateType | datetime:
        """Valeur."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Attributs."""
        return self.entity_description.attrs_fn(self.coordinator.data, self.coordinator)


class MessesInfoNumberedSensor(MessesInfoEntity, SensorEntity):
    """« Messe N » : la N-ième messe à venir (identifiant fixe, contenu glissant)."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @staticmethod
    def key(index: int) -> str:
        """Clé (et suffixe d'identifiant unique) du capteur."""
        return f"messe_{index}"

    def __init__(self, coordinator: MessesInfoCoordinator, index: int) -> None:
        """Initialise le capteur."""
        super().__init__(coordinator, self.key(index))
        self._index = index
        self._attr_translation_key = "messe_n"
        self._attr_translation_placeholders = {"numero": str(index)}

    def _mass(self) -> Mass | None:
        upcoming = self.coordinator.data.upcoming()
        return upcoming[self._index - 1] if len(upcoming) >= self._index else None

    @property
    def native_value(self) -> datetime | None:
        """Début de la messe."""
        mass = self._mass()
        return mass.start if mass else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Église, adresse, titre…"""
        return _mass_attrs(self._mass())


class MessesInfoTimeSensor(MessesInfoEntity, SensorEntity):
    """« Messe de 18h30 » : prochaine messe à une heure donnée (option « Heure à suivre »)."""

    PREFIX = "messe_heure_"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @classmethod
    def key(cls, hhmm: str) -> str:
        """Clé (et suffixe d'identifiant unique) du capteur."""
        return cls.PREFIX + hhmm.replace(":", "")

    def __init__(self, coordinator: MessesInfoCoordinator, hhmm: str) -> None:
        """Initialise le capteur."""
        super().__init__(coordinator, self.key(hhmm))
        self._hour, self._minute = (int(x) for x in hhmm.split(":"))
        self._attr_translation_key = "messe_heure"
        self._attr_translation_placeholders = {"heure": f"{self._hour}h{self._minute:02d}"}

    def _mass(self) -> Mass | None:
        for mass in self.coordinator.data.upcoming():
            local = mass.start.astimezone(TZ_PARIS)  # horaires messes.info = heure de Paris
            if (local.hour, local.minute) == (self._hour, self._minute):
                return mass
        return None

    @property
    def native_value(self) -> datetime | None:
        """Début de la prochaine messe à cette heure."""
        mass = self._mass()
        return mass.start if mass else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Église, ville, adresse…"""
        return _mass_attrs(self._mass())
