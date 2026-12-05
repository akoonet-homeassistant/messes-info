"""Bouton d'actualisation."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import MessesInfoConfigEntry
from .entity import MessesInfoEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MessesInfoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Ajoute le bouton."""
    async_add_entities([MessesInfoRefreshButton(entry.runtime_data, "actualiser")])


class MessesInfoRefreshButton(MessesInfoEntity, ButtonEntity):
    """Force une nouvelle recherche."""

    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self) -> None:
        """Actualise maintenant."""
        await self.coordinator.async_request_refresh()
