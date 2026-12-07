"""Kalender „Gesundheit“: Einträge aus dem Ergebnis und der Kalender in der Attrappe (Einträge im Hintergrund)."""

import asyncio
import copy
import logging
from datetime import date, datetime

import ha_attrappe

ha_attrappe.installieren()

from custom_components.pebs_kk_leistungen import calendar as kalender_ha  # noqa: E402
from custom_components.pebs_kk_leistungen import kalender  # noqa: E402
from custom_components.pebs_kk_leistungen.const import CONF_NUR_ADMINS, SIGNAL_NEU  # noqa: E402

ERGEBNIS = {
    "personen": [{"key": "p1", "name": "Max Muster"}, {"key": "p2", "name": "Erika Muster"},
                 {"key": "p3", "name": "Max M.", "ziel": "p1"}],
    "erbringer": {"e1": {"name": "Praxis Musterstadt", "fach_name": "Allgemeinmedizin"},
                  "e2": {"name": "Klinikum Musterstadt"}, "e3": {"name": "Praxis Zahnfee"}},
    "zeilen": [
        {"id": 1, "p": "p1", "b": "arznei", "vo": "2026-11-01", "ab": "2026-11-02", "e": "e1",
         "am": [{"n": "Beispielin 10 mg"}]},
        {"id": 2, "p": "p2", "b": "krankenhaus", "von": "2026-12-05", "bis": "2026-12-09", "e": "e2"},
        {"id": 3, "p": "p1", "b": "ambulant", "von": "2026-10-01", "e": "e1", "dg": [["J06.9", "G", "", ""]]},
        {"id": 4, "p": "p1", "b": "hilfsmittel", "d": "unbekannt"},
        {"id": 5, "p": "p2", "b": "zahn", "d": "2026-12-06", "e": "e3"},
    ],
    "auswertung": {
        "alle": {"krankmeldungen": {"liste": [{"id": "x", "von": "2026-01-01", "tage": 1}]}},
        "p1": {"krankmeldungen": {"liste": [{"id": "k1", "von": "2026-12-01", "bis": "2026-12-03", "tage": 3,
                                             "art": "folge", "diagnosen": [{"icd": "J06.9"}]}]},
               "medikamente": [{"key": "m1", "name": "Beispielin", "naechstes": "2026-12-20", "intervall": 30},
                               {"key": "m2", "name": "Musterpräparat", "naechstes": "2026-12-10", "ausgeblendet": True}]},
    },
    "kommunikation": [
        {"id": "c1", "datum": "2026-12-07", "richtung": "eingang", "grund": "bonus", "betreff": "Ihr Bonusheft",
         "person": "p2"},
        {"datum": "2026-12-08", "richtung": "ausgang", "grund": "frage", "person": ""},
    ],
    "wissen": {"gruende": {"bonus": "Bonusprogramm"}},
}
BEHANDLUNG = "Beginn des Behandlungsfalls (erster Behandlungstag im Quartal)"


def test_eintraege_mit_details():
    t = kalender.eintraege(ERGEBNIS, True)
    assert t == [
        (date(2026, 10, 1), date(2026, 10, 2), "Max: Arztbesuch: Allgemeinmedizin", f"{BEHANDLUNG} – J06.9", "a:3"),
        (date(2026, 11, 2), date(2026, 11, 3), "Max: Rezept: Beispielin 10 mg",
         "Verordnet 2026-11-01, abgegeben 2026-11-02 – Praxis Musterstadt", "r:1"),
        (date(2026, 12, 1), date(2026, 12, 4), "Max: Krankmeldung (3 Tage) – Folge", "J06.9", "au:k1"),
        (date(2026, 12, 5), date(2026, 12, 10), "Erika: Krankenhaus: Klinikum Musterstadt", "", "k:2"),
        (date(2026, 12, 6), date(2026, 12, 7), "Erika: Zahnarzt: Praxis Zahnfee", "", "z:5"),
        (date(2026, 12, 7), date(2026, 12, 8), "Erika: Von der Kasse: Bonusprogramm", "Ihr Bonusheft", "c:c1"),
        (date(2026, 12, 8), date(2026, 12, 9), "An die Kasse: frage", "", "c:2026-12-08"),
        (date(2026, 12, 20), date(2026, 12, 21), "Max: Rezept fällig (geschätzt): Beispielin",
         "Geschätzt aus dem üblichen Abstand von 30 Tagen.", "n:p1:m1"),
    ]


def test_eintraege_nur_admins_ohne_namen():
    t = kalender.eintraege(ERGEBNIS, False)
    assert [e[2] for e in t] == ["Max: Arztbesuch", "Max: Rezept", "Max: Krankmeldung (3 Tage) – Folge",
                                 "Erika: Krankenhaus", "Erika: Zahnarzt", "Erika: Von der Kasse: Bonusprogramm",
                                 "An die Kasse: frage", "Max: Rezept fällig (geschätzt)"]
    text = repr(t)
    for geheim in ("Beispielin 10", "Praxis", "Klinikum", "J06.9", "Bonusheft", "Allgemeinmedizin", "Musterpräparat"):
        assert geheim not in text
    # nur eine Person (die zusammengeführte zählt nicht): ohne Vornamen davor
    allein = {**ERGEBNIS, "personen": ERGEBNIS["personen"][:1] + ERGEBNIS["personen"][2:]}
    assert kalender.eintraege(allein, False)[0][2] == "Arztbesuch"
    assert kalender.eintraege({}, True) == []


class _Koordinator:
    def __init__(self, ergebnis):
        self.ergebnis = ergebnis
        self.opt = {CONF_NUR_ADMINS: False}

    def heute(self):
        return "2026-12-06"

    def geraet_info(self):
        return {}


class _Hass(ha_attrappe.FalschesHass):
    """Zählt die Aufträge im Hintergrund; mit `tor` warten sie, bis es geöffnet wird."""

    def __init__(self, pfad):
        super().__init__(pfad)
        self.auftraege = 0
        self.tor: asyncio.Event | None = None

    async def async_add_executor_job(self, funktion, *args):
        self.auftraege += 1
        if self.tor:
            await self.tor.wait()
        return funktion(*args)


def test_kalender_bildet_eintraege_im_hintergrund(tmp_path):
    async def ablauf():
        k = _Koordinator(copy.deepcopy(ERGEBNIS))
        hass = _Hass(str(tmp_path))
        g = kalender_ha.Gesundheit(k)
        g.hass = hass
        await g.async_added_to_hass()
        assert hass.auftraege == 1 and g.geschrieben == 0
        assert g._neu in ha_attrappe.VERBUNDEN[SIGNAL_NEU]
        assert g.event.summary == "Erika: Krankenhaus: Klinikum Musterstadt"  # läuft noch bis 9.12.
        termine = await g.async_get_events(hass, datetime(2026, 12, 6), datetime(2026, 12, 8))
        assert [t.uid for t in termine] == ["k:2", "z:5", "c:c1", "c:2026-12-08"]

        # nur der Zustand des Koordinators ändert sich: dasselbe Ergebnis, nichts zu tun
        k.ergebnis["status"] = {"zustand": "holt"}
        await g._neu()
        assert hass.auftraege == 1 and g.geschrieben == 0

        # neues Ergebnis: Einträge neu, Zustand geschrieben
        k.ergebnis = {**copy.deepcopy(ERGEBNIS), "zeilen": []}
        await g._neu()
        assert hass.auftraege == 2 and g.geschrieben == 1
        assert g.event.summary == "Erika: Von der Kasse: Bonusprogramm"

        # zwei Ergebnisse kurz nacheinander, das ältere wird zuletzt fertig: nur das neuere zählt
        hass.tor = asyncio.Event()
        k.ergebnis = {"kommunikation": [{"datum": "2026-12-24", "grund": "a"}]}
        erster = asyncio.ensure_future(g._neu())
        await asyncio.sleep(0)
        await g._neu()  # dasselbe Ergebnis ist schon in Arbeit
        k.ergebnis = {"kommunikation": [{"datum": "2026-12-25", "grund": "b"}]}
        zweiter = asyncio.ensure_future(g._neu())
        await asyncio.sleep(0)
        assert hass.auftraege == 4
        hass.tor.set()
        await asyncio.gather(erster, zweiter)
        assert g.event.summary == "Kasse: b" and g.geschrieben == 2

        # entfernt, während noch Einträge entstehen: nichts mehr übernehmen
        hass.tor = asyncio.Event()
        k.ergebnis = {"kommunikation": [{"datum": "2026-12-31", "grund": "c"}]}
        letzter = asyncio.ensure_future(g._neu())
        await asyncio.sleep(0)
        g.entfernen()
        hass.tor.set()
        await letzter
        assert g.event.summary == "Kasse: b" and g.geschrieben == 2
        assert g._neu not in ha_attrappe.VERBUNDEN[SIGNAL_NEU]

    asyncio.run(ablauf())


def test_kalender_bleibt_bei_fehlerhaftem_eintrag(tmp_path, caplog):
    async def ablauf():
        k = _Koordinator(copy.deepcopy(ERGEBNIS))
        g = kalender_ha.Gesundheit(k)
        g.hass = _Hass(str(tmp_path))
        await g.async_added_to_hass()
        k.ergebnis = {"zeilen": [{"b": "zahn", "d": "2026-12-30"}]}  # ohne id
        with caplog.at_level(logging.ERROR):
            await g._neu()
        assert "Einträge konnten nicht gebildet werden" in caplog.text
        assert g.event.summary == "Erika: Krankenhaus: Klinikum Musterstadt" and g.geschrieben == 0
        g.entfernen()

    asyncio.run(ablauf())
