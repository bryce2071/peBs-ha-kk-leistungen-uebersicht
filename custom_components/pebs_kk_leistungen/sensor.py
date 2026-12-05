"""Sensoren: Status, Datenstand, Kommunikation und je Person Rezepte, Arztbesuche, Erkrankungen, Krankheitstage,
Bonusheft und Dosisänderungen.

Gesundheitsdaten: Zustände von Entitäten sind für alle Benutzer sichtbar. Darum zeigen die Sensoren nur Daten und
Zahlen; Namen von Medikamenten, Ärzten und Erkrankungen erscheinen nur, wenn „nur Administratoren“ ausgeschaltet ist.
Attribute werden nicht aufgezeichnet.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import MATCH_ALL, PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import slugify

from .const import CONF_NUR_ADMINS, DOMAIN, NAME, SIGNAL_NEU
from .koordinator import KKLeistungen


def _datum(wert: Any) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(wert)[:10]) if wert else None
    except ValueError:
        return None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
                            ) -> None:
    k: KKLeistungen = entry.runtime_data
    async_add_entities([Status(k), Datenstand(k), Kommunikation(k)])
    angelegt: set[str] = set()

    @callback
    def personen_pruefen() -> None:
        aktiv = {p["key"]: p for p in (k.ergebnis.get("personen") or []) if not p.get("ziel")}
        neu = []
        for key, p in aktiv.items():
            if key in angelegt:
                continue
            angelegt.add(key)
            neu += [cls(k, key, p.get("name") or key) for cls in PERSONEN_SENSOREN]
        if neu:
            async_add_entities(neu)
        _aufraeumen(hass, entry, k, set(aktiv), angelegt)

    personen_pruefen()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_NEU, personen_pruefen))


@callback
def _aufraeumen(hass: HomeAssistant, entry: ConfigEntry, k: KKLeistungen, aktiv: set[str], angelegt: set[str]) -> None:
    """Entitäten und Geräte zusammengeführter oder gelöschter Personen entfernen; Gerätenamen nachziehen."""
    if not k.ergebnis.get("personen"):
        return
    ereg, dreg = er.async_get(hass), dr.async_get(hass)
    praefix = f"{DOMAIN}_p_"
    for e in er.async_entries_for_config_entry(ereg, entry.entry_id):
        if not e.unique_id.startswith(praefix):
            continue
        key = e.unique_id[len(praefix):].split("__", 1)[0]
        if key not in aktiv:
            ereg.async_remove(e.entity_id)
            angelegt.discard(key)
    namen = {p["key"]: p.get("name") for p in k.ergebnis.get("personen") or []}
    for g in dr.async_entries_for_config_entry(dreg, entry.entry_id):
        for dom, ident in g.identifiers:
            if dom != DOMAIN or "__" not in ident:
                continue
            key = ident.split("__", 1)[1]
            if key not in aktiv:
                dreg.async_update_device(g.id, remove_config_entry_id=entry.entry_id)
            elif namen.get(key) and g.name != f"{NAME} – {namen[key]}" and not g.name_by_user:
                dreg.async_update_device(g.id, name=f"{NAME} – {namen[key]}")


class Basis(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _unrecorded_attributes = frozenset({MATCH_ALL})

    def __init__(self, k: KKLeistungen, key: str, name: str, icon: str) -> None:
        self.k = k
        self._attr_unique_id = f"{DOMAIN}_{key}"
        self.entity_id = f"sensor.pebs_kk_{key}"
        self._attr_name = name
        self._attr_icon = icon
        self._attr_device_info = k.geraet_info()

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_NEU, self._neu))

    @callback
    def _neu(self) -> None:
        self.async_write_ha_state()

    @property
    def e(self) -> dict[str, Any]:
        return self.k.ergebnis or {}

    @property
    def details(self) -> bool:
        """Namen (Medikamente, Ärzte, Erkrankungen) nur, wenn die Daten nicht auf Administratoren beschränkt sind."""
        return not self.k.opt.get(CONF_NUR_ADMINS)

    @property
    def available(self) -> bool:
        return bool(self.k.ergebnis)


class Status(Basis):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, k: KKLeistungen) -> None:
        super().__init__(k, "status", "Status", "mdi:clipboard-pulse-outline")

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> str:
        return str(self.k.status.get("zustand") or "startet")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        st = self.k.status
        dok = [d for d in self.e.get("dokumente") or [] if not d.get("ausgeblendet")]
        return {"letzter_lauf": st.get("letzter_lauf"), "letzter_abruf": st.get("letzter_abruf"),
                "meldungen": st.get("meldungen") or [], "quellen": st.get("quellen") or {},
                "dokumente": len(dok), "leistungsauskuenfte": sum(1 for d in dok if d.get("art") == "leistungsauskunft"),
                "personen": sum(1 for p in self.e.get("personen") or [] if not p.get("ziel")),
                "version": self.e.get("version")}


class Datenstand(Basis):
    _attr_device_class = SensorDeviceClass.DATE

    def __init__(self, k: KKLeistungen) -> None:
        super().__init__(k, "datenstand", "Datenstand der Leistungsauskunft", "mdi:calendar-sync")

    @property
    def native_value(self) -> dt.date | None:
        return _datum((((self.e.get("auswertung") or {}).get("alle") or {}).get("kpi") or {}).get("datenstand"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"je_person": {p.get("name"): p.get("datenstand") for p in self.e.get("personen") or []
                              if not p.get("ziel") and p.get("datenstand")}}


class Kommunikation(Basis):
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, k: KKLeistungen) -> None:
        super().__init__(k, "kommunikation", "Kommunikation mit der Kasse", "mdi:email-multiple-outline")
        self._attr_native_unit_of_measurement = "Einträge"

    @property
    def native_value(self) -> int:
        return len(self.e.get("kommunikation") or [])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        liste = self.e.get("kommunikation") or []
        gruende = (self.e.get("wissen") or {}).get("gruende") or {}
        letzte = liste[0] if liste else {}
        jahre: dict[str, int] = {}
        for c in liste:
            if c.get("datum"):
                jahre[c["datum"][:4]] = jahre.get(c["datum"][:4], 0) + 1
        return {"letzte_datum": letzte.get("datum"), "letzte_grund": gruende.get(letzte.get("grund"), letzte.get("grund")),
                "letzte_richtung": letzte.get("richtung"), "je_jahr": dict(sorted(jahre.items()))}


# ---------------------------------------------------------------- je Person

class PersonBasis(Basis):
    _feld = ""
    _name = ""
    _icon = "mdi:account-heart-outline"

    def __init__(self, k: KKLeistungen, person: str, anzeige: str) -> None:
        super().__init__(k, f"p_{person}__{self._feld}", self._name, self._icon)
        self.person = person
        self.entity_id = f"sensor.pebs_kk_{slugify(anzeige) or person}_{self._feld}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{k.entry.entry_id}__{person}")}, name=f"{NAME} – {anzeige}",
            manufacturer="peBs", model="Person", via_device=(DOMAIN, k.entry.entry_id))

    @property
    def p(self) -> dict[str, Any]:
        return ((self.e.get("auswertung") or {}).get(self.person)) or {}

    @property
    def kpi(self) -> dict[str, Any]:
        return self.p.get("kpi") or {}

    @property
    def available(self) -> bool:
        return bool(self.p)


class LetztesRezept(PersonBasis):
    _feld, _name, _icon = "letztes_rezept", "Letztes Rezept", "mdi:pill"
    _attr_device_class = SensorDeviceClass.DATE

    @property
    def native_value(self) -> dt.date | None:
        return _datum(self.kpi.get("letztes_rezept"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        a: dict[str, Any] = {"rezepte": self.kpi.get("rezepte"), "packungen": self.kpi.get("packungen"),
                             "mittel_im_letzten_rezept": len(self.kpi.get("letztes_rezept_mittel") or [])}
        if self.details:
            a["mittel"] = self.kpi.get("letztes_rezept_mittel") or []
        return a


class NaechstesRezept(PersonBasis):
    _feld, _name, _icon = "naechstes_rezept", "Nächstes Rezept (geschätzt)", "mdi:calendar-clock"
    _attr_device_class = SensorDeviceClass.DATE

    @property
    def native_value(self) -> dt.date | None:
        return _datum(self.kpi.get("naechstes_rezept"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        meds = [m for m in self.p.get("medikamente") or [] if m.get("naechstes") and not m.get("ausgeblendet")]
        meds.sort(key=lambda m: m["naechstes"])
        a: dict[str, Any] = {"dauermedikamente": self.kpi.get("dauermedikamente"),
                             "hinweis": "Geschätzt aus den bisherigen Abständen der Rezepte."}
        if self.details:
            a["termine"] = [{"mittel": m["name"], "etwa": m["naechstes"], "abstand_tage": m.get("intervall")}
                            for m in meds[:8]]
        return a


class LetzterArztbesuch(PersonBasis):
    _feld, _name, _icon = "letzter_arztbesuch", "Letzter Arztbesuch", "mdi:stethoscope"
    _attr_device_class = SensorDeviceClass.DATE

    @property
    def native_value(self) -> dt.date | None:
        return _datum(self.kpi.get("letzter_besuch"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        a: dict[str, Any] = {"behandlungsfaelle": self.kpi.get("faelle"), "praxen": self.kpi.get("aerzte")}
        if self.details and self.kpi.get("letzter_besuch_bei"):
            erb = (self.e.get("erbringer") or {}).get(self.kpi["letzter_besuch_bei"]) or {}
            a["bei"] = erb.get("name")
            a["fachrichtung"] = erb.get("fach_name")
        return a


class ErkrankungenAktuell(PersonBasis):
    _feld, _name, _icon = "erkrankungen_aktuell", "Aktuelle Erkrankungen", "mdi:clipboard-text-outline"
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int | None:
        return self.kpi.get("erkrankungen_aktuell")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        a: dict[str, Any] = {"dauerhaft": self.kpi.get("erkrankungen_dauerhaft"),
                             "gesamt": self.kpi.get("erkrankungen")}
        if self.details:
            a["erkrankungen"] = [f"{e['name']} ({e['icd']})" for e in self.p.get("erkrankungen") or []
                                 if e.get("aktuell") and e.get("status") != "verdacht" and not e.get("ausgeblendet")][:12]
        return a


class Krankheitstage(PersonBasis):
    _feld, _name, _icon = "krankheitstage_jahr", "Krankheitstage dieses Jahr", "mdi:bed-outline"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.DAYS
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int | None:
        g = (self.p.get("krankmeldungen") or {}).get("gesamt") or {}
        return g.get("dieses_jahr", 0) if self.p else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        au = self.p.get("krankmeldungen") or {}
        g = au.get("gesamt") or {}
        return {"arbeitstage": g.get("dieses_jahr_arbeitstage"), "letztes_jahr": g.get("letztes_jahr"),
                "letztes_jahr_arbeitstage": g.get("letztes_jahr_arbeitstage"), "gesamt_tage": g.get("tage"),
                "krankheitsfaelle": g.get("faelle"), "bescheinigungen": g.get("bescheinigungen"),
                "laengster_fall": g.get("laengster_fall"), "letzte_krankmeldung": g.get("letzte"),
                "je_jahr": {j["jahr"]: j["tage"] for j in au.get("jahre") or []}}


class Bonusheft(PersonBasis):
    _feld, _name, _icon = "zahnersatz_zuschuss", "Zuschuss Zahnersatz (Bonusheft)", "mdi:tooth-outline"
    _attr_native_unit_of_measurement = PERCENTAGE

    @property
    def native_value(self) -> int | None:
        z = self.p.get("zahn") or {}
        return z.get("prozent_2026") if z.get("termine") else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        z = self.p.get("zahn") or {}
        return {"ab_2027": z.get("prozent_2027"), "lueckenlos_seit": z.get("lueckenlos_seit"),
                "letzte_kontrolle": z.get("letzte_kontrolle"), "dieses_jahr_offen": z.get("dieses_jahr_offen"),
                "zahnarzttermine": z.get("termine")}


class Dosisaenderungen(PersonBasis):
    _feld, _name, _icon = "dosisaenderungen", "Dosisänderungen (12 Monate)", "mdi:swap-vertical"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def _liste(self) -> list[dict[str, Any]]:
        stand = _datum(self.kpi.get("datenstand")) or dt.date.today()
        grenze = (stand - dt.timedelta(days=365)).isoformat()
        return [a for a in self.p.get("dosis_aenderungen") or [] if a.get("art") in ("staerke", "tagesdosis")
                and (a.get("datum") or "") >= grenze]

    @property
    def native_value(self) -> int | None:
        return len(self._liste()) if self.p else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        liste = self._liste()
        a: dict[str, Any] = {"letzte": liste[0]["datum"] if liste else None,
                             "gesamt": self.kpi.get("dosis_aenderungen")}
        if self.details:
            a["aenderungen"] = [{"datum": x["datum"], "mittel": x.get("medikament"), "aenderung": x.get("text")}
                                for x in liste[:8]]
        return a


class Leistungen(PersonBasis):
    _feld, _name, _icon = "leistungen", "Leistungen gesamt", "mdi:format-list-bulleted"
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int | None:
        return self.kpi.get("leistungen")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        jahre = self.p.get("jahre") or []
        letztes = jahre[-1] if jahre else {}
        return {"zeitraum_von": self.kpi.get("beginn"), "zeitraum_bis": self.kpi.get("ende"),
                "datenstand": self.kpi.get("datenstand"), "behandlungsfaelle": self.kpi.get("faelle"),
                "rezepte": self.kpi.get("rezepte"), "krankenhaus": self.kpi.get("krankenhaus"),
                "krankenhaustage": self.kpi.get("kh_tage"), "zahnarzt": self.kpi.get("zahn"),
                "hilfsmittel": self.kpi.get("hilfsmittel"), "letztes_jahr": letztes.get("jahr"),
                "letztes_jahr_leistungen": sum(letztes.get(b, 0) for b in ("ambulant", "zahn", "krankenhaus", "arznei",
                                                                          "hilfsmittel", "heilmittel", "sonstige"))}


PERSONEN_SENSOREN = (Leistungen, LetztesRezept, NaechstesRezept, LetzterArztbesuch, ErkrankungenAktuell,
                     Krankheitstage, Bonusheft, Dosisaenderungen)
