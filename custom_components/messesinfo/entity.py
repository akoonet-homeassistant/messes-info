"""Entité de base Messes Info."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MODE_AROUND, VERSION, WEBSITE_URL
from .coordinator import MessesInfoCoordinator


class MessesInfoEntity(CoordinatorEntity[MessesInfoCoordinator]):
    """Base commune : un appareil « service » par entrée."""

    _attr_has_entity_name = True
    _attr_attribution = "Données : messes.info (Église catholique en France)"

    def __init__(self, coordinator: MessesInfoCoordinator, key: str) -> None:
        """Initialise l'entité."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Messes Info (non officiel)",
            model="Autour d'une personne" if coordinator.mode == MODE_AROUND else "Paroisse",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=WEBSITE_URL,
        )
