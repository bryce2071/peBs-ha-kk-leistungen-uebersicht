"""Auswertung: Zusammenführen, Medikamente mit Dosisänderungen, Erkrankungen, Zahn-Bonus, Krankmeldungen."""

import beispiele
import pytest
from conftest import HEUTE

from custom_components.pebs_kk_leistungen import auswertung, erkennen, medikationsliste, patientenquittung, zellen

P = zellen.person_schluessel("X123456789", None)


@pytest.fixture(scope="module")
def ergebnis(la_pdf):
    la = erkennen.lesen(la_pdf, None, {"titel": "LA 2026"}, HEUTE)
    zeilen = []
    for dok, stand in (("la2025", "2025-04-01"), ("la2026", "2026-04-01")):  # zwei Jahres-Auskünfte, gleiche Daten
        for z in la["zeilen"]:
            zeilen.append({**z, "person": P, "dok": dok, "dok_stand": stand})
    pq, _ = patientenquittung.aus_text(beispiele.PATIENTENQUITTUNG)
    zeilen += [{**z, "person": P, "dok": "pq", "dok_stand": "2024-11-04"} for z in pq]
    ml, _ = medikationsliste.aus_text(beispiele.MEDIKATIONSLISTE)
    zeilen += [{**z, "person": P, "dok": "ml", "dok_stand": "2027-01-06"} for z in ml]
    km = [{**k, "person": P, "id": "au1"} for k in erkennen.lesen(None, beispiele.AU_TEXT, {}, HEUTE)["krankmeldungen"]]
    km += [{"id": "au2", "person": P, "von": "2025-11-03", "bis": "2025-11-07", "art": "folge"},
           {"id": "au3", "person": P, "von": "2024-02-02", "bis": "2024-02-09", "art": "erst"}]
    komm = [{"id": "m1", "datum": "2026-01-02", "grund": "postfach", "person": ""}]
    return auswertung.auswerten(zeilen, km, komm, {P: {"name": "Max Muster"}}, {P: "2026-04-01"},
                                [{"person": P, "summen": {"ambulant": 1.0}}], {}, HEUTE)


def test_zusammenfuehren(ergebnis):
    z = ergebnis["zeilen"]
    la = [x for x in z if x["quelle_art"] == "leistungsauskunft"]
    assert len(la) == 22  # keine Doppelten aus der zweiten Auskunft
    amb = next(x for x in la if x["bereich"] == "ambulant" and x["von"] == "2023-10-10")
    assert amb["betrag"] == 161.88  # aus der Patientenquittung
    arz = next(x for x in la if x["bereich"] == "arznei" and x["verordnet"] == "2024-09-02")
    assert arz["zuzahlung"] == 15.0 and arz["arzneimittel"][0]["betrag"] == 19.28
    kh = next(x for x in la if x["bereich"] == "krankenhaus")
    assert kh["betrag"] == 2584.14 and kh["eigenanteil"] == 50.0
    ml = [x for x in z if x["quelle_art"] == "medikationsliste"]
    assert len(ml) == 2  # jünger als die Auskunft → eigene Zeilen
    assert len({x["id"] for x in z}) == len(z)


def test_medikamente_und_dosis(ergebnis):
    p = ergebnis["personen"][P]
    meds = {m["name"]: m for m in p["medikamente"]}
    rami = meds["Ramipril"]
    assert rami["gruppe_name"] == "Blutdrucksenker" and rami["rezepte"] == 6
    art = [(a["art"], a["von"], a["nach"], a.get("prozent"), a["datum"]) for a in rami["aenderungen"]]
    assert ("staerke", 5, 10, 100, "2025-12-01") in art
    # 10 mg 1-0-0 → 5 mg 1-0-1: andere Tablettenstärke, Tagesdosis gleich – keine Dosisänderung
    assert ("packung", 10, 5, 0, "2026-06-10") in art
    assert not [a for a in rami["aenderungen"] if a["art"] == "tagesdosis"]  # 10 mg/Tag bleibt 10 mg/Tag
    simva = meds["Simvastatin"]
    assert [(a["von"], a["nach"], a["einheit"], a["prozent"]) for a in simva["aenderungen"]] == [(20, 40, "mg", 100)]
    aml = meds["Amlodipin"]
    assert aml["intervall"] in (90, 91, 92) and aml["packungen"] == 12 and aml["dauer"]
    assert aml["naechstes"] is None or aml["naechstes"] > aml["letztes"]
    assert any(a["medikament"] == "Ramipril" for a in p["dosis_aenderungen"])
    assert p["kpi"]["dosis_aenderungen"] == 2


def test_erkrankungen(ergebnis):
    p = ergebnis["personen"][P]
    e = {x["icd"]: x for x in p["erkrankungen"]}
    assert e["I10"]["status"] == "dauerhaft" and e["I10"]["erstmals"] == "2019-03-10" and e["I10"]["krankenhaus"]
    assert e["I10"]["name"] == "Essentielle (primäre) Hypertonie"
    assert {m["name"] for m in e["I10"]["medikamente"]} >= {"Ramipril", "Amlodipin"}
    assert {m["name"] for m in e["E78"]["medikamente"]} == {"Simvastatin"}
    assert e["M54"]["status"] == "einmalig"
    assert e["G47"]["status"] == "verdacht" and e["M23"]["status"] == "verdacht"
    assert [a["icd"] for a in p["ausgeschlossen"]] == ["H35"]
    assert e["I10"]["link"] == "https://gesund.bund.de/icd-code-suche/i10"
    abgeleitet = {a["name"] for a in p["abgeleitet"]}
    assert "Amoxicillin" in abgeleitet  # Antibiotikum ohne passende Diagnose im Zeitraum


def test_aerzte_zahn_hilfsmittel(ergebnis):
    p = ergebnis["personen"][P]
    fach = {f["name"]: f for f in p["fachrichtungen"]}
    assert fach["Innere Medizin (Hausarzt)"]["faelle"] == 5 and "Augenheilkunde" in fach
    kardio = fach["Kardiologie"]
    assert kardio["faelle"] == 2  # Quittungszeile „Dr. med. Paul Probe“ gehört zum Arzt mit Arztnummer
    zahn = p["zahn"]
    assert zahn["kontrollen"] == {"2024": "2024-04-10", "2025": "2025-10-02"}
    kette = {k["jahr"]: k["zustand"] for k in zahn["kette"]}
    assert kette[2025] == "ja" and kette[2023] == "nein" and kette[2016] == "unbekannt" and kette[2026] == "offen"
    assert zahn["stufe"] == "ohne" and zahn["lueckenlos_seit"] == 2024
    assert {g["name"] for g in p["hilfsmittel"]["gruppen"]} == {"Messgeräte für Körperzustände/-funktionen",
                                                             "Hilfsmittel zur Kompressionstherapie"}
    assert p["krankenhaus"][0]["tage"] == 5


def test_krankmeldungen(ergebnis):
    au = ergebnis["personen"][P]["krankmeldungen"]
    assert au["gesamt"]["bescheinigungen"] == 3 and au["gesamt"]["faelle"] == 2
    fall = au["faelle"][0]
    assert (fall["von"], fall["bis"], fall["tage"], fall["arbeitstage"]) == ("2025-10-27", "2025-11-07", 12, 10)
    j = {x["jahr"]: x for x in au["jahre"]}
    assert j["2025"]["tage"] == 10 and j["2025"]["faelle"] == 1 and j["2024"]["tage"] == 8
    assert au["gesamt"]["letztes_jahr"] == 10 and au["gesamt"]["laengster_fall"] == 12


def test_kpi_und_hinweise(ergebnis):
    p = ergebnis["personen"][P]
    k = p["kpi"]
    assert k["datenstand"] == "2026-04-01" and k["krankenhaus"] == 1 and k["kh_tage"] == 5
    assert k["letztes_rezept"] == "2026-06-10" and k["faelle"] == 10
    titel = [h["titel"] for h in p["hinweise"]]
    assert any(t.startswith("Datenstand") for t in titel) and any(t.startswith("Bonusheft") for t in titel)
    assert "alle" in ergebnis["personen"] and ergebnis["icd"]["I10.90"].startswith("Essentielle (primäre) Hypertonie")
    jahre = {j["jahr"]: j for j in p["jahre"]}
    assert jahre["2025"]["au_tage"] == 10 and jahre["2019"]["kh_tage"] == 5


def test_krankheitsfaelle_nur_je_person():
    km = [{"id": "a", "person": "p1", "von": "2026-03-02", "bis": "2026-03-06"},
          {"id": "b", "person": "p2", "von": "2026-03-09", "bis": "2026-03-13"},  # andere Person, schließt an
          {"id": "c", "person": "p1", "von": "2026-03-09", "bis": "2026-03-10"}]  # gleiche Person über das Wochenende
    erg = auswertung.krankmeldungen_bilden(km, "BW", HEUTE)
    faelle = {(f["person"], f["von"], f["bis"]) for f in erg["faelle"]}
    assert faelle == {("p1", "2026-03-02", "2026-03-10"), ("p2", "2026-03-09", "2026-03-13")}
    assert erg["gesamt"]["faelle"] == 2 and erg["gesamt"]["tage"] == 5 + 5 + 2


def test_doppelte_krankmeldungen_zaehlen_einmal():
    km = [
        {"id": "drive#0", "person": "p1", "von": "2026-03-02", "bis": "2026-03-06", "unsicher": True,
         "dok": "drive:a", "titel": "AU a.pdf", "quelle": "drive"},
        {"id": "paperless#0", "person": "p1", "von": "2026-03-02", "bis": "2026-03-06", "art": "erst",
         "diagnosen": [{"icd": "J06.9"}], "dok": "paperless:1", "titel": "AU a", "quelle": "paperless", "url": "u"},
        {"id": "ohne#0", "person": "", "von": "2026-03-02", "bis": "2026-03-06", "diagnosen": [{"icd": "R51"}],
         "dok": "paperless:2", "quelle": "paperless"},  # Kopie ohne Person → zählt zu p1
        # Ausfertigungen für Arbeitgeber und Versicherte
        {"id": "ag#0", "person": "p1", "von": "2026-03-16", "bis": "2026-03-20", "dok": "drive:ag", "quelle": "drive"},
        {"id": "an#0", "person": "p1", "von": "2026-03-16", "bis": "2026-03-20", "dok": "drive:an", "quelle": "drive"},
        # überlappende Folgebescheinigung: der 20.03. zählt nur einmal
        {"id": "folge#0", "person": "p1", "von": "2026-03-20", "bis": "2026-03-24", "art": "folge"},
    ]
    erg = auswertung.krankmeldungen_bilden(km, "BW", HEUTE)
    g = erg["gesamt"]
    assert g["bescheinigungen"] == 3 and g["doppelte_belege"] == 3 and g["ohne_person"] == 0
    assert g["tage"] == 5 + 9 and g["arbeitstage"] == 5 + 7 and g["ueberlappende_tage"] == 1 and g["faelle"] == 2
    erste = next(k for k in erg["liste"] if k["von"] == "2026-03-02")
    assert erste["id"] == "paperless#0" and erste["person"] == "p1" and erste["art"] == "erst"
    assert [b["dok"] for b in erste["belege"]] == ["paperless:1", "paperless:2", "drive:a"]
    assert erste["belege"][0] == {"id": "paperless#0", "dok": "paperless:1", "titel": "AU a", "url": "u",
                                  "quelle": "paperless"}
    assert [d["icd"] for d in erste["diagnosen"]] == ["J06.9", "R51"] and erste["doppelt"] == 2
    j = {x["jahr"]: x for x in erg["jahre"]}
    assert j["2026"]["tage"] == 14 and j["2026"]["bescheinigungen"] == 3 and erg["monate"]["3"] == 14
    # mehrfach zusammenfassen ändert nichts
    einmal = auswertung.krankmeldungen_zusammenfassen(km)
    assert auswertung.krankmeldungen_zusammenfassen(einmal) == einmal


def test_kopie_ohne_person_nur_bei_eindeutigem_original():
    km = [{"id": "a", "person": "p1", "von": "2026-03-02", "bis": "2026-03-03"},
          {"id": "b", "person": "p2", "von": "2026-03-02", "bis": "2026-03-03"},
          {"id": "c", "person": "", "von": "2026-03-02", "bis": "2026-03-03"}]
    aus = auswertung.krankmeldungen_zusammenfassen(km)
    assert sorted((k["id"], k["person"]) for k in aus) == [("a", "p1"), ("b", "p2"), ("c", "")]
    g = auswertung.krankmeldungen_bilden(km, "BW", HEUTE)["gesamt"]
    assert g["tage"] == 6 and g["ohne_person"] == 1 and g["doppelte_belege"] == 0  # Tage je Person


def test_kopie_ohne_person_zaehlt_bei_der_person():
    km = [{"id": "a", "person": P, "von": "2026-03-02", "bis": "2026-03-04", "dok": "drive:a"},
          {"id": "b", "person": "", "von": "2026-03-02", "bis": "2026-03-04", "dok": "paperless:b"}]
    erg = auswertung.auswerten([], km, [], {P: {"name": "Max Muster"}}, {}, [], {}, HEUTE)
    for p in (P, "alle"):
        g = erg["personen"][p]["krankmeldungen"]["gesamt"]
        assert (g["bescheinigungen"], g["tage"], g["doppelte_belege"], g["ohne_person"]) == (1, 3, 1, 0)


def test_kategorie_ohne_diagnosetext():
    assert auswertung._kategorie_name(["", " "], "I10") == "I10"
    assert auswertung._kategorie_name(["Essentielle Hypertonie: Ohne Angabe", ""], "I10") == "Essentielle Hypertonie"


def test_zeilen_nach_abdeckung_der_auskuenfte():
    def zeile(dok, stand, von, bis, datum, unsicher=False):
        z = {"bereich": "ambulant", "quelle_art": "leistungsauskunft", "person": P, "dok": dok, "dok_stand": stand,
             "dok_von": von, "dok_bis": bis, "datum": datum, "von": datum}
        return {**z, "unsicher": True} if unsicher else z

    neu = [zeile("la26", "2026-04-01", "2016-01-01", "2026-04-01", d) for d in ("2016-05-01", "2025-12-01")]
    kopie = [zeile("la26b", "2026-04-01", "2016-01-01", "2026-04-01", "2016-05-02")]  # anders gelesenes Doppel
    alt = [zeile("la25", "2025-04-01", "2015-01-01", "2025-04-01", d) for d in ("2015-03-01", "2020-01-01")]
    behalten = auswertung._nach_abdeckung(neu + kopie + alt)
    assert sorted((z["dok"], z["datum"]) for z in behalten) == [
        ("la25", "2015-03-01"), ("la26", "2016-05-01"), ("la26", "2025-12-01")]
    # ist die neueste nur über den Text gelesen, gilt für ihren Zeitraum zuerst die sicher gelesene ältere
    unsicher = [zeile("la26", "2026-04-01", "2016-01-01", "2026-04-01", d, True) for d in ("2016-05-01", "2025-12-01")]
    behalten = auswertung._nach_abdeckung(unsicher + alt)
    assert sorted((z["dok"], z["datum"]) for z in behalten) == [
        ("la25", "2015-03-01"), ("la25", "2020-01-01"), ("la26", "2025-12-01")]


def test_nachgeschlagener_handelsname_wird_wirkstoff():
    mittel = {"name": "BEISPIELFEN 400MG", "pzn": "01234567"}
    assert auswertung._mittel_info(mittel, {})["key"] == "n:beispielfen"
    mi = auswertung._mittel_info(mittel, {"zuordnung": {"n:beispielfen": "Ibuprofen"}})
    assert mi["key"] == "w:ibuprofen" and mi["info"]["wirkstoff"] == "Ibuprofen"
