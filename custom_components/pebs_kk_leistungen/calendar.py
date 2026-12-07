"""Kalender „Gesundheit“: Krankmeldungen, Krankenhaus, Rezepte, Zahnarzt, Arztbesuche, Kommunikation mit der Kasse
und die geschätzten nächsten Rezepte.

Kalender sind für alle Benutzer sichtbar: Mit „nur Administratoren“ stehen nur allgemeine Titel darin (z. B. „Rezept“),
sonst auch Medikamente, Ärzte und Diagnosen.

Die Einträge (schnell einige tausend) entstehen bei jedem neuen Ergebnis einmal im Hintergrund (`kalender.eintraege`);
Termine für Home Assistant werden nur aus den gerade gebrauchten gemacht – sonst stockt Home Assistant kurz.
"""

from __future__ import annotations

import datetime as dt
import logging
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import kalender
from .const import CONF_NUR_ADMINS, DOMAIN, SIGNAL_NEU
from .koordinator import KKLeistungen

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
                            ) -> None:
    async_add_entities([Gesundheit(entry.runtime_data)])


def _termin(t: kalender.Eintrag) -> CalendarEvent:
    return CalendarEvent(start=t[0], end=t[1], summary=t[2], description=t[3], uid=t[4])


class Gesundheit(CalendarEntity):
    _attr_has_entity_name = True
    _attr_name = "Gesundheit"
    _attr_icon = "mdi:calendar-heart"

    def __init__(self, k: KKLeistungen) -> None:
        self.k = k
        self._attr_unique_id = f"{DOMAIN}_kalender"
        self.entity_id = "calendar.pebs_kk_gesundheit"
        self._attr_device_info = k.geraet_info()
        self._eintraege: list[kalender.Eintrag] = []
        self._quelle: Any = None  # Ergebnis, aus dem die Einträge stammen
        self._in_arbeit: Any = None  # Ergebnis, aus dem gerade Einträge entstehen
        self._auftrag = 0  # zählt hoch; ein älterer Auftrag übernimmt nichts mehr

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_NEU, self._neu))
        self.async_on_remove(self._verwerfen)
        await self._einlesen()

    @callback
    def _verwerfen(self) -> None:
        self._auftrag += 1

    async def _neu(self) -> None:
        await self._einlesen(schreiben=True)

    async def _einlesen(self, schreiben: bool = False) -> None:
        """Einträge aus dem aktuellen Ergebnis bilden – im Hintergrund und nur, wenn das Ergebnis neu ist.

        Meldet der Koordinator nur einen neuen Zustand („holt“, Fehler), ist es noch dasselbe Ergebnis-Objekt.
        """
        e = self.k.ergebnis
        if e is self._quelle or e is self._in_arbeit:
            return
        self._auftrag += 1
        nr, self._in_arbeit = self._auftrag, e
        details = not self.k.opt.get(CONF_NUR_ADMINS)
        eintraege: list[kalender.Eintrag] | None = None
        try:
            eintraege = await self.hass.async_add_executor_job(kalender.eintraege, e, details)
        except Exception:  # noqa: BLE001 – ein unerwarteter Datensatz soll den Kalender nicht lahmlegen
            _LOGGER.exception("Kalender „Gesundheit“: Einträge konnten nicht gebildet werden")
        finally:
            if self._in_arbeit is e:
                self._in_arbeit = None
        if eintraege is None or nr != self._auftrag:
            return  # Fehler, inzwischen ein neueres Ergebnis oder der Kalender wurde entfernt
        self._eintraege, self._quelle = eintraege, e
        if schreiben:
            self.async_write_ha_state()

    @property
    def event(self) -> CalendarEvent | None:
        """Laufender oder nächster Termin (die Einträge sind nach Beginn sortiert)."""
        heute = dt.date.fromisoformat(self.k.heute())
        t = next((t for t in self._eintraege if t[1] > heute), None)
        return _termin(t) if t else None

    async def async_get_events(self, hass: HomeAssistant, start_date: dt.datetime, end_date: dt.datetime
                               ) -> list[CalendarEvent]:
        von, bis = start_date.date(), end_date.date()
        return [_termin(t) for t in self._eintraege if t[1] > von and t[0] <= bis]
