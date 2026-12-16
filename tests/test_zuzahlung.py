"""Zuzahlungen und Belastungsgrenze: Freibeträge, Zuzahlung je Leistung, Doppelte, Übernahme, Hinweise.

Alle Beträge und Personen sind frei erfunden.
"""

import json
from datetime import date

import pytest

from custom_components.pebs_kk_leistungen import zuzahlung as zz

HEUTE = "2026-12-16"


def _zeile(i, datum, bereich, person="p1", zuzahlung=None, eigenanteil=None):
    z = {"id": f"z{i}", "datum": datum, "bereich": bereich, "person": person}
    if zuzahlung is not None:
        z["zuzahlung"] = zuzahlung
    if eigenanteil is not None:
        z["eigenanteil"] = eigenanteil
    return z


def _jahr(erg, jahr):
    return next(j for j in erg["jahre"] if j["jahr"] == jahr)


# ---------------------------------------------------------------- Freibeträge und Grenze

def test_freibetraege_2026_beispiel_verbraucherzentrale():
    """Ehepaar mit zwei Kindern, 75.000 € brutto: 26.631 € Freibeträge, Grenze 967,38 € (1 %: 483,69 €)."""
    fb = zz.freibetraege(2026, True, 2, 0)
    assert fb["summe"] == 26631.0 and [p["betrag"] for p in fb["posten"]] == [7119.0, 9756.0, 9756.0]
    gespeichert = {"jahre": {"2026": {"einnahmen": [{"name": "Gehalt A", "betrag": 50000},
                                                    {"name": "Gehalt B", "betrag": "25.000,00"}],
                                      "partner": True, "kinder": 2}}}
    j = _jahr(zz.auswerten([], gespeichert, HEUTE), 2026)
    assert (j["brutto"], j["massgeblich"], j["prozent"], j["grenze"]) == (75000.0, 48369.0, 2, 967.38)
    gespeichert["jahre"]["2026"]["chronisch"] = True
    assert _jahr(zz.auswerten([], gespeichert, HEUTE), 2026)["grenze"] == 483.69


def test_freibetraege_2027_und_weitere_angehoerige():
    fb = zz.freibetraege(2027, True, 1, 1)
    assert [p["betrag"] for p in fb["posten"]] == [7434.0, 4956.0, 10056.0]
    assert fb["vorbehalt"] and fb["vorbehalt_quelle"] == "zz_kind_2027"
    # ohne Partner bekommt der erste weitere Angehörige die 15 %
    assert [p["betrag"] for p in zz.freibetraege(2026, False, 0, 2)["posten"]] == [7119.0, 4746.0]
    # Kinder nie mit 15 %
    assert [p["betrag"] for p in zz.freibetraege(2026, False, 1, 0)["posten"]] == [9756.0]


def test_unbekanntes_jahr_geschaetzt():
    fb = zz.freibetraege(2030, True, 0, 0)
    assert fb["geschaetzt"] and fb["jahr_werte"] == 2027 and fb["summe"] == 7434.0
    assert not zz.freibetraege(2024, True, 0, 0)["geschaetzt"]


def test_grenze_nie_negativ():
    gespeichert = {"jahre": {"2026": {"einnahmen": [{"betrag": 9000}], "partner": True, "kinder": 1}}}
    j = _jahr(zz.auswerten([_zeile(1, "2026-03-02", "arznei", zuzahlung=5.0)], gespeichert, HEUTE), 2026)
    assert j["massgeblich"] == 0.0 and j["grenze"] == 0.0 and j["status"] == "erreicht" and j["zu_viel"] == 5.0


# ---------------------------------------------------------------- Zuzahlung je Leistung

@pytest.mark.parametrize(("art", "jahr", "preis", "tage", "erwartet"), [
    ("arznei", 2026, 20, None, 5.0), ("arznei", 2026, 80, None, 8.0), ("arznei", 2026, 200, None, 10.0),
    ("arznei", 2026, 3.2, None, 3.2), ("arznei", 2027, 20, None, 7.5), ("arznei", 2027, 80, None, 8.0),
    ("arznei", 2027, 200, None, 15.0), ("heilmittel", 2026, 100, None, 20.0), ("heilmittel", 2027, 100, None, 25.0),
    ("krankenhaus", 2026, None, 5, 50.0), ("krankenhaus", 2027, None, 5, 75.0), ("reha", 2026, None, 3, 30.0),
    ("fahrkosten", 2026, 120, None, 10.0), ("sonstige", 2026, 100, None, None), ("arznei", 2026, None, None, None),
])
def test_zuzahlung_berechnen(art, jahr, preis, tage, erwartet):
    assert zz.zuzahlung_berechnen(art, jahr, preis, tage) == erwartet


def test_krankenhaus_hoechstens_28_tage():
    assert zz.zuzahlung_berechnen("krankenhaus", 2026, tage=5, bereits_tage=25) == 30.0
    assert zz.zuzahlung_berechnen("krankenhaus", 2026, tage=5, bereits_tage=30) == 0.0


# ---------------------------------------------------------------- Kassendaten und Belege

def test_nur_gesetzliche_zuzahlungen_zaehlen():
    zeilen = [_zeile(1, "2026-02-10", "arznei", zuzahlung=10.0), _zeile(2, "2026-03-01", "zahn", eigenanteil=400.0),
              _zeile(3, "2026-04-01", "krankenhaus", eigenanteil=50.0), _zeile(4, "2026-05-01", "ambulant",
                                                                               eigenanteil=12.0)]
    j = _jahr(zz.auswerten(zeilen, {}, HEUTE), 2026)
    assert j["summe"] == 60.0 and j["status"] == "einnahmen_fehlen"
    assert j["nicht_angerechnet"]["keine_zuzahlung"] == {"summe": 412.0, "anzahl": 2}
    zahn = next(e for e in j["eintraege"] if e["zeile"] == "z2")
    assert not zahn["zaehlt"] and "Zahnersatz" in zahn["grund"]
    assert {a["art"]: a["summe"] for a in j["je_art"]} == {"krankenhaus": 50.0, "arznei": 10.0}


def test_doppelte_beleg_und_kasse_zaehlen_einmal():
    zeilen = [_zeile(1, "2026-02-10", "arznei", zuzahlung=10.0), _zeile(2, "2026-02-12", "arznei", zuzahlung=5.0)]
    belege = {"b1": {"datum": "2026-02-11", "person": "p1", "art": "arznei", "betrag": 10.0},  # = z1
              "b2": {"datum": "2026-02-11", "person": "p2", "art": "arznei", "betrag": 5.0},  # andere Person
              "b3": {"datum": "2026-03-20", "person": "", "art": "arznei", "betrag": 5.0},  # zu weit weg
              "b4": {"datum": "2026-06-01", "person": "p1", "art": "heilmittel", "betrag": 20.0}}
    j = _jahr(zz.auswerten(zeilen, {"belege": belege}, HEUTE), 2026)
    doppelt = {e["id"]: e["doppelt"] for e in j["eintraege"] if e.get("doppelt")}
    assert doppelt == {"b1": "k:z1:zuzahlung"}
    assert j["summe"] == 10.0 + 5.0 + 5.0 + 5.0 + 20.0 and j["nicht_angerechnet"]["doppelt"]["anzahl"] == 1
    assert (j["summe_kasse"], j["summe_belege"]) == (15.0, 30.0)
    # nur Kassendaten bzw. nur Belege
    nur_kasse = {"belege": belege, "jahre": {"2026": {"quelle": "kasse"}}}
    assert _jahr(zz.auswerten(zeilen, nur_kasse, HEUTE), 2026)["summe"] == 15.0
    nur_belege = {"belege": belege, "jahre": {"2026": {"quelle": "belege"}}}
    j = _jahr(zz.auswerten(zeilen, nur_belege, HEUTE), 2026)
    assert j["summe"] == 40.0 and j["nicht_angerechnet"]["ausgelassen"]["anzahl"] == 2


def test_erreicht_am_und_zu_viel():
    zeilen = [_zeile(i, f"2026-{m:02d}-05", "arznei", zuzahlung=10.0) for i, m in enumerate(range(1, 13), 1)]
    gespeichert = {"jahre": {"2026": {"einnahmen": [{"betrag": 7119 + 2500}], "partner": True}}}  # Grenze 50 €
    j = _jahr(zz.auswerten(zeilen, gespeichert, HEUTE), 2026)
    assert j["grenze"] == 50.0 and j["status"] == "erreicht" and j["erreicht_am"] == "2026-05-05"
    assert j["zu_viel"] == 70.0 and j["anteil"] == 2.4
    assert j["prognose"] and j["prognose"] > j["summe"]


# ---------------------------------------------------------------- Übernahme, Verjährung, Hinweise

def test_eingaben_werden_uebernommen():
    gespeichert = {"jahre": {"2025": {"einnahmen": [{"betrag": 60000}], "partner": True, "kinder": 2,
                                      "chronisch": True}}}
    erg = zz.auswerten([], gespeichert, HEUTE)
    j26, j24 = _jahr(erg, 2026), None
    assert j26["uebernommen_aus"] == 2025 and j26["einnahmen_aus"] == 2025 and j26["prozent"] == 1
    assert j26["grenze"] == round((60000 - 7119 - 2 * 9756) / 100, 2)
    assert _jahr(erg, 2027)["einnahmen_aus"] == 2025  # ab September steht das kommende Jahr mit da
    # nach hinten nur der Haushalt, nicht die Einnahmen
    erg = zz.auswerten([_zeile(1, "2024-05-01", "arznei", zuzahlung=5.0)], gespeichert, HEUTE)
    j24 = _jahr(erg, 2024)
    assert j24["uebernommen_aus"] == 2025 and j24["einnahmen_aus"] is None and j24["status"] == "einnahmen_fehlen"
    assert j24["einstellungen"]["kinder"] == 2


def test_verjaehrung_und_hinweise():
    zeilen = [_zeile(i, f"2022-0{m}-01", "arznei", zuzahlung=10.0) for i, m in enumerate(range(1, 9), 1)]
    zeilen += [_zeile(20 + i, f"2021-0{m}-01", "arznei", zuzahlung=10.0) for i, m in enumerate(range(1, 9), 1)]
    zeilen += [_zeile(40 + i, f"2025-0{m}-01", "arznei", zuzahlung=20.0) for i, m in enumerate(range(1, 8), 1)]
    gespeichert = {"jahre": {"2022": {"einnahmen": [{"betrag": 5922 + 2000}], "partner": True}}}  # Grenze 40 €
    erg = zz.auswerten(zeilen, gespeichert, HEUTE)
    j22 = _jahr(erg, 2022)
    assert j22["frist"] == "2026-12-31" and j22["tage_bis_frist"] == 15 and not j22["verjaehrt"]
    assert _jahr(erg, 2021)["verjaehrt"]
    h = {x["id"]: x for x in erg["hinweise"]}
    assert h["zz:2022:zurueck"]["art"] == "warnung" and "31.12.2026" in h["zz:2022:zurueck"]["text"]
    assert h["zz:2022:zurueck"]["tab"] == "zuzahlung" and "40,00 €" in h["zz:2022:zurueck"]["titel"]
    assert not any(k.startswith("zz:2021") for k in h)  # verjährt
    # 2025: 140 € ohne Einnahmen → Hinweis zum Ausrechnen (Einnahmen von 2022 gelten nach vorn als Schätzung)
    assert _jahr(erg, 2025)["einnahmen_aus"] == 2022
    # beantragt → kein Hinweis mehr
    gespeichert["jahre"]["2022"]["antrag"] = "beantragt"
    assert "zz:2022:zurueck" not in {x["id"] for x in zz.auswerten(zeilen, gespeichert, HEUTE)["hinweise"]}


def test_hinweis_einnahmen_fehlen():
    zeilen = [_zeile(i, f"2023-0{m}-01", "arznei", zuzahlung=20.0) for i, m in enumerate(range(1, 7), 1)]
    h = zz.auswerten(zeilen, {}, HEUTE)["hinweise"]
    assert [x["id"] for x in h] == ["zz:2023:einnahmen"] and "31.12.2027" in h[0]["text"] and h[0]["art"] == "info"


def test_vorauszahlung_fuer_2027():
    zeilen = [_zeile(i, f"2026-{m:02d}-03", "arznei", zuzahlung=10.0) for i, m in enumerate(range(1, 13), 1)]
    gespeichert = {"jahre": {"2026": {"einnahmen": [{"betrag": 7119 + 6000}], "partner": True}}}  # Grenze 2026: 120 €
    erg = zz.auswerten(zeilen, gespeichert, HEUTE)
    j27 = _jahr(erg, 2027)
    assert j27["schaetzung_faktor"] == 1.5 and j27["schaetzung"] > 120 * 1.5 - 1
    assert j27["grenze"] == round((7119 + 6000 - 7434) * 0.02, 2) and j27["vorauszahlung_lohnt"]
    ids = [x["id"] for x in erg["hinweise"]]
    assert "zz:2027:voraus" in ids and "zz:2026:erreicht" in ids
    # vor September steht das kommende Jahr noch nicht da
    assert not any(j["jahr"] == 2027 for j in zz.auswerten(zeilen, gespeichert, "2026-06-01")["jahre"])


def test_ergebnis_serialisierbar_und_vollstaendig():
    erg = zz.auswerten([_zeile(1, "2026-02-10", "arznei", zuzahlung=10.0)],
                       {"belege": {"b": {"datum": "2026-01-02", "art": "unbekannt", "betrag": "7,50"}},
                        "jahre": {"2026": {"einnahmen": [{"name": "", "betrag": 0}], "quelle": "falsch"}}}, HEUTE)
    json.dumps(erg)
    j = _jahr(erg, 2026)
    assert j["einstellungen"]["quelle"] == "beides" and j["einstellungen"]["einnahmen"] == []
    beleg = next(e for e in j["eintraege"] if e["quelle"] == "beleg")
    assert beleg["art"] == "sonstige" and beleg["betrag"] == 7.5
    assert set(erg["werte"]) == {str(x) for x in range(2021, 2028)}
    assert zz.eur(1234.5) == "1.234,50 €" and zz.eur(None) == "–"
    assert date.fromisoformat(erg["heute"]) == date(2026, 12, 16)


def test_hinweis_mit_uebernommenen_einnahmen_ist_schaetzung():
    zeilen = [_zeile(i, f"2024-0{m}-01", "arznei", zuzahlung=10.0) for i, m in enumerate(range(1, 9), 1)]
    gespeichert = {"jahre": {"2022": {"einnahmen": [{"betrag": 5922 + 1000}], "partner": True}}}
    h = {x["id"]: x for x in zz.auswerten(zeilen, gespeichert, HEUTE)["hinweise"]}
    assert h["zz:2024:zurueck"]["titel"].endswith("(Schätzung)")
    assert "Einnahmen von 2022" in h["zz:2024:zurueck"]["text"]
