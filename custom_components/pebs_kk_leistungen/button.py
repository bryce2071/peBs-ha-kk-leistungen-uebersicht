"""Knöpfe: Quellen jetzt neu durchsuchen und alles neu einlesen."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .koordinator import KKLeistungen


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
                            ) -> None:
    async_add_entities([Aktualisieren(entry.runtime_data), NeuEinlesen(entry.runtime_data)])


class Aktualisieren(ButtonEntity):
    _attr_has_entity_name = True
    _attr_name = "Jetzt aktualisieren"
    _attr_icon = "mdi:file-refresh-outline"

    def __init__(self, k: KKLeistungen) -> None:
        self.k = k
        self._attr_unique_id = f"{DOMAIN}_aktualisieren"
        self.entity_id = "button.pebs_kk_aktualisieren"
        self._attr_device_info = k.geraet_info()

    async def async_press(self) -> None:
        await self.k.async_aktualisieren("Knopf", holen=True)


class NeuEinlesen(ButtonEntity):
    _attr_has_entity_name = True
    _attr_name = "Alles neu einlesen"
    _attr_icon = "mdi:database-refresh-outline"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, k: KKLeistungen) -> None:
        self.k = k
        self._attr_unique_id = f"{DOMAIN}_neu_einlesen"
        self.entity_id = "button.pebs_kk_neu_einlesen"
        self._attr_device_info = k.geraet_info()

    async def async_press(self) -> None:
        await self.k.async_neu_einlesen()
