"""Kalender „Gesundheit“: Krankmeldungen, Krankenhaus, Rezepte, Zahnarzt, Arztbesuche, Kommunikation mit der Kasse
und die geschätzten nächsten Rezepte.

Kalender sind für alle Benutzer sichtbar: Mit „nur Administratoren“ stehen nur allgemeine Titel darin (z. B. „Rezept“),
sonst auch Medikamente, Ärzte und Diagnosen.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_NUR_ADMINS, DOMAIN, SIGNAL_NEU
from .koordinator import KKLeistungen


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
                            ) -> None:
    async_add_entities([Gesundheit(entry.runtime_data)])


def _tag(wert: Any) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(wert)[:10]) if wert else None
    except ValueError:
        return None


class Gesundheit(CalendarEntity):
    _attr_has_entity_name = True
    _attr_name = "Gesundheit"
    _attr_icon = "mdi:calendar-heart"

    def __init__(self, k: KKLeistungen) -> None:
        self.k = k
        self._attr_unique_id = f"{DOMAIN}_kalender"
        self.entity_id = "calendar.pebs_kk_gesundheit"
        self._attr_device_info = k.geraet_info()
        self._cache: tuple[str, list[CalendarEvent]] | None = None

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_NEU, self._neu))

    @callback
    def _neu(self) -> None:
        self._cache = None
        self.async_write_ha_state()

    def _termine(self) -> list[CalendarEvent]:
        e = self.k.ergebnis or {}
        stand = str(e.get("stand") or "")
        if self._cache and self._cache[0] == stand:
            return self._cache[1]
        details = not self.k.opt.get(CONF_NUR_ADMINS)
        vornamen = {p["key"]: (p.get("name") or "").split(" ")[0] for p in e.get("personen") or []}
        mehrere = len([p for p in e.get("personen") or [] if not p.get("ziel")]) > 1
        erbringer = e.get("erbringer") or {}
        aus: list[CalendarEvent] = []

        def neu(von: Any, bis: Any, titel: str, text: str, uid: str, person: str = "") -> None:
            a, b = _tag(von), _tag(bis) or _tag(von)
            if not a:
                return
            if mehrere and vornamen.get(person):
                titel = f"{vornamen[person]}: {titel}"
            aus.append(CalendarEvent(start=a, end=max(a, b) + dt.timedelta(days=1), summary=titel, description=text,
                                     uid=uid))

        for z in e.get("zeilen") or []:
            b, p = z.get("b"), z.get("p") or ""
            erb = erbringer.get(z.get("e") or "") or {}
            if b == "arznei":
                mittel = [m.get("n") for m in z.get("am") or [] if m.get("n")]
                titel = "Rezept" + (": " + ", ".join(mittel[:3]) if details and mittel else "")
                text = (f"Verordnet {z.get('vo') or '–'}, abgegeben {z.get('ab') or '–'}" +
                        (f" – {erb.get('name')}" if details and erb.get("name") else ""))
                neu(z.get("ab") or z.get("d"), None, titel, text, f"r:{z['id']}", p)
            elif b == "krankenhaus":
                neu(z.get("von") or z.get("d"), z.get("bis"), "Krankenhaus" + (f": {erb.get('name')}" if details and
                                                                              erb.get("name") else ""),
                    "", f"k:{z['id']}", p)
            elif b == "zahn":
                neu(z.get("von") or z.get("d"), None, "Zahnarzt" + (f": {erb.get('name')}" if details and erb.get("name")
                                                                   else ""), "", f"z:{z['id']}", p)
            elif b == "ambulant":
                fach = erb.get("fach_name") or ""
                titel = "Arztbesuch" + (f": {fach}" if details and fach else "")
                text = "Beginn des Behandlungsfalls (erster Behandlungstag im Quartal)"
                if details and z.get("dg"):
                    text += " – " + ", ".join(d[0] for d in z["dg"][:6])
                neu(z.get("von") or z.get("d"), None, titel, text, f"a:{z['id']}", p)
            elif b in ("hilfsmittel", "heilmittel"):
                neu(z.get("d"), None, "Hilfsmittel" if b == "hilfsmittel" else "Heilmittel", "", f"h:{z['id']}", p)
        for pkey, pa in (e.get("auswertung") or {}).items():
            if pkey == "alle":
                continue
            for km in (pa.get("krankmeldungen") or {}).get("liste") or []:
                titel = f"Krankmeldung ({km.get('tage')} Tage)" + (" – Folge" if km.get("art") == "folge" else "")
                text = ""
                if details and km.get("diagnosen"):
                    text = ", ".join(d.get("icd", "") for d in km["diagnosen"])
                neu(km.get("von"), km.get("bis"), titel, text, f"au:{km.get('id')}", pkey)
            for m in pa.get("medikamente") or []:
                if m.get("naechstes") and not m.get("ausgeblendet"):
                    neu(m["naechstes"], None, "Rezept fällig (geschätzt)" + (f": {m['name']}" if details else ""),
                        f"Geschätzt aus dem üblichen Abstand von {m.get('intervall')} Tagen.", f"n:{pkey}:{m['key']}",
                        pkey)
        gruende = (e.get("wissen") or {}).get("gruende") or {}
        for c in e.get("kommunikation") or []:
            titel = ("Von der Kasse" if c.get("richtung") == "eingang" else "An die Kasse" if c.get("richtung") ==
                     "ausgang" else "Kasse") + f": {gruende.get(c.get('grund'), c.get('grund') or '')}"
            neu(c.get("datum"), None, titel, (c.get("betreff") or "") if details else "",
                f"c:{c.get('id') or c.get('datum')}", c.get("person") or "")
        aus.sort(key=lambda t: (t.start, t.summary))
        self._cache = (stand, aus)
        return aus

    @property
    def event(self) -> CalendarEvent | None:
        heute = dt.date.fromisoformat(self.k.heute())
        kommend = [t for t in self._termine() if t.end > heute]
        return kommend[0] if kommend else None

    async def async_get_events(self, hass: HomeAssistant, start_date: dt.datetime, end_date: dt.datetime
                               ) -> list[CalendarEvent]:
        von, bis = start_date.date(), end_date.date()
        return [t for t in self._termine() if t.end > von and t.start <= bis]
