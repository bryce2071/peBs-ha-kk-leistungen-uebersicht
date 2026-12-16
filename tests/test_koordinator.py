"""Ablauf in der Attrappe: Ordner lesen, Personen, eigene Einträge, Zusammenführen, Diagnose ohne Inhalte."""

import asyncio
import json

import beispiele
import ha_attrappe
import pytest

ha_attrappe.installieren()

from custom_components.pebs_kk_leistungen import koordinator  # noqa: E402


@pytest.fixture
def kk(tmp_path, la_pdf):
    ha_attrappe.Store.ABLAGE.clear()
    hass = ha_attrappe.FalschesHass(str(tmp_path), {"person.max": "Max", "person.erika": "Erika"})
    k = koordinator.KKLeistungen(hass, ha_attrappe.ConfigEntry({"bundesland": "BW", "nur_admins": True}))
    ordner = tmp_path / "pebs_kk_leistungen"
    ordner.mkdir()
    (ordner / "leistungsauskunft.pdf").write_bytes(la_pdf)
    (ordner / "au.txt").write_text(beispiele.AU_TEXT, encoding="utf-8")
    asyncio.run(k.async_laden())
    erg = asyncio.run(k.async_aktualisieren("Test", holen=False, nur_ordner=True))
    assert erg["status"] == "ok", erg
    return k


def _person(k):
    aktiv = [p for p in k.ergebnis["personen"] if not p.get("ziel")]
    assert len(aktiv) == 1
    return aktiv[0]


def test_ordner_und_personen(kk):
    p = _person(kk)
    assert p["name"] == "Max Muster" and p["kvnr_maske"].startswith("X") and "123456" not in p["kvnr_maske"]
    assert p["person_entity_vorschlag"] == "person.max"
    a = kk.ergebnis["auswertung"][p["key"]]
    assert a["kpi"]["leistungen"] == 22
    assert a["krankmeldungen"]["gesamt"]["bescheinigungen"] == 1  # AU ohne Namen → einzige Person
    json.dumps(kk.ergebnis)  # alles für die Karte serialisierbar
    arten = {d["art"] for d in kk.ergebnis["dokumente"]}
    assert arten == {"leistungsauskunft", "krankmeldung"}
    assert kk.status["quellen"]["ordner"]["dateien"] == 2
    # Diagnose: Krankmeldungen nur als Zählwerte
    z = kk.diagnose()["krankmeldungen"]
    assert (z["dokumente"], z["bescheinigungen"], z["doppelte_belege"], z["ohne_person"]) == (1, 1, 0, 0)
    assert z["je_jahr"] == {"2025": {"bescheinigungen": 1, "tage": 5}}
    json.dumps(kk.diagnose())


def test_hochladen_und_zuordnen(kk):
    p = _person(kk)["key"]
    erg = asyncio.run(kk.async_hochladen(beispiele.MEDIKATIONSLISTE.encode(), "medikationsliste.txt", p))
    assert erg["ok"] and erg["art"] == "Medikationsliste" and erg["zeilen"] >= 2
    erg = asyncio.run(kk.async_hochladen(b"kein pdf", "x.doc", None))
    assert not erg["ok"]
    assert kk.datei_pfad("medikationsliste.txt").endswith("medikationsliste.txt")
    assert kk.datei_pfad("../../geheim.txt") is None


def test_eigene_person_krankmeldung_zusammenfuehren(kk):
    p = _person(kk)["key"]
    neu = asyncio.run(kk.async_person({"name": "Erika Muster"}))["person"]
    assert neu.startswith("m_")
    asyncio.run(kk.async_krankmeldung({"person": neu, "von": "2026-03-02", "bis": "2026-03-06", "diagnose": "J06.9"}))
    a = kk.ergebnis["auswertung"]
    assert a[neu]["krankmeldungen"]["gesamt"]["tage"] == 5
    assert a[neu]["krankmeldungen"]["liste"][0]["diagnosen"][0]["icd"] == "J06.9"
    namen = {x["key"]: x for x in kk.ergebnis["personen"]}
    assert namen[neu]["person_entity_vorschlag"] == "person.erika"
    # zusammenführen: die Krankmeldung zählt dann bei der ersten Person
    vorher = a[p]["krankmeldungen"]["gesamt"]["bescheinigungen"]
    asyncio.run(kk.async_person({"person": neu, "zusammenfuehren_in": p}))
    a = kk.ergebnis["auswertung"]
    assert neu not in a
    assert a[p]["krankmeldungen"]["gesamt"]["bescheinigungen"] == vorher + 1
    # wieder trennen
    asyncio.run(kk.async_person({"person": neu, "zusammenfuehren_in": ""}))
    assert neu in kk.ergebnis["auswertung"]


def test_kommunikation_und_medikament(kk):
    asyncio.run(kk.async_kommunikation({"datum": "2026-11-02", "betreff": "Rückruf wegen Hilfsmittel"}))
    eigen = [c for c in kk.ergebnis["kommunikation"] if c.get("eigen")]
    assert eigen and eigen[0]["grund"] == "hilfsmittel" and eigen[0]["kanal"] == "telefon"
    asyncio.run(kk.async_kommunikation({}, loeschen=eigen[0]["id"]))
    assert not [c for c in kk.ergebnis["kommunikation"] if c.get("eigen")]
    p = _person(kk)["key"]
    m = kk.ergebnis["auswertung"][p]["medikamente"][0]
    asyncio.run(kk.async_medikament(m["key"], {"anwendung": "Eigene Anwendung", "notiz": "n"}))
    m2 = next(x for x in kk.ergebnis["auswertung"][p]["medikamente"] if x["key"] == m["key"])
    assert m2["anwendung"] == "Eigene Anwendung" and m2["anwendung_quelle"] == "eigen" and m2["notiz"] == "n"
    asyncio.run(kk.async_medikament(m["key"], {"anwendung": "", "notiz": ""}))
    assert m["key"] not in kk.daten["eingaben"]["medikamente"]


def test_dokument_ausblenden(kk):
    p = _person(kk)["key"]
    asyncio.run(kk.async_dokument_aus("datei:leistungsauskunft.pdf", True))
    assert kk.ergebnis["auswertung"].get(p, {}).get("kpi", {}).get("leistungen", 0) == 0
    asyncio.run(kk.async_dokument_aus("datei:leistungsauskunft.pdf", False))
    assert kk.ergebnis["auswertung"][p]["kpi"]["leistungen"] == 22


def test_diagnose_ohne_inhalte(kk):
    text = json.dumps(kk.diagnose(), ensure_ascii=False)
    for verboten in ("Muster", "X123456789", "Beispiel", "RAMIPRIL", "Ramipril", "I10", "leistungsauskunft.pdf"):
        assert verboten not in text, verboten
    assert '"art": "leistungsauskunft"' in text


def test_gespeichert_und_wieder_geladen(kk, tmp_path):
    asyncio.run(kk.async_krankmeldung({"von": "2026-01-05", "bis": "2026-01-07"}))
    k2 = koordinator.KKLeistungen(kk.hass, kk.entry)
    asyncio.run(k2.async_laden())
    assert len(k2.daten["krankmeldungen"]) == 1
    erg = asyncio.run(k2.async_aktualisieren("Neu", holen=False))
    assert erg["status"] == "ok"
    p = _person(k2)["key"]
    assert k2.ergebnis["auswertung"][p]["krankmeldungen"]["gesamt"]["bescheinigungen"] == 2


def test_recherche_schalter_und_wikipedia(kk, monkeypatch):
    gefragt = []

    async def abrufen(url):
        gefragt.append(url)
        return 200, {"type": "standard", "title": "Ibuprofen", "description": "chemische Verbindung",
                     "extract": "Ibuprofen ist ein Arzneistoff gegen Schmerzen. Mehr nicht.",
                     "content_urls": {"desktop": {"page": "https://de.wikipedia.org/wiki/Ibuprofen"}}}

    monkeypatch.setattr(kk, "_abrufen", abrufen)
    kk.ergebnis["auswertung"] = {"alle": {"medikamente": [
        {"key": "n:beispielfen", "gruppe_name": "nicht zugeordnet", "produkte": [{"name": "BEISPIELFEN 400MG"}]}]}}
    assert kk._recherche_art() == "" and not asyncio.run(kk._ki_recherche([]))  # aus: nichts geht hinaus
    assert gefragt == []
    kk.opt["recherche"] = True
    assert kk._recherche_art() == "wikipedia"
    assert asyncio.run(kk._ki_recherche([])) is True
    eintrag = kk.daten["ki"]["n:beispielfen"]
    assert eintrag["quelle"] == "wikipedia" and eintrag["wirkstoff"] == "Ibuprofen" and eintrag["gefunden"]
    assert len(gefragt) == 1 and not asyncio.run(kk._ki_recherche([]))  # schon nachgeschlagen
    kk.opt.update({"recherche": None, "ki_aufgabe": "ai_task.gibt_es_nicht"})  # alte Einstellung: KI gewählt = an
    assert kk._recherche_art() == "wikipedia"  # die gewählte KI-Aufgabe gibt es nicht


def test_drive_ordner_aus_ordnerstruktur(kk, monkeypatch):
    """Drive-Ordner kommen aus peBs Ordnerstruktur (dazu die eingetragenen); fehlende werden übersprungen."""
    from custom_components.pebs_kk_leistungen import ablageorte, quellen  # noqa: PLC0415

    gelesen = {}

    async def ordner_fuer(hass, themen, gemeinsam_zuerst=False):
        assert themen == ["gesundheit", "versicherungen/kranken"]
        return ["/home/Drive/07 Gesundheit", "/Familie/07 Gesundheit"]

    async def liste(hass, zugang, ordner, fehlend=None):
        gelesen["ordner"] = list(ordner)
        fehlend.append("/Alt/Gesundheit")
        return []

    async def suchen(*_a, **_k):
        raise AssertionError("ohne Bedarf nicht selbst suchen")

    monkeypatch.setattr(ablageorte, "ordner_fuer", ordner_fuer)
    monkeypatch.setattr(quellen, "webdav_zugang", lambda hass, wahl: {"titel": "nas", "url": "https://nas.example"})
    monkeypatch.setattr(quellen, "webdav_liste", liste)
    monkeypatch.setattr(quellen, "webdav_ordner_finden", suchen)
    kk.opt["drive_ordner"] = "/Alt/Gesundheit"
    meldungen = []
    asyncio.run(kk._drive(meldungen))
    assert gelesen["ordner"] == ["/Alt/Gesundheit", "/home/Drive/07 Gesundheit", "/Familie/07 Gesundheit"]
    st = kk.status["quellen"]["drive"]
    assert st["zustand"] == "ok" and st["ordnerstruktur"] and not st["automatisch"]
    assert st["zentral"] == ["/home/Drive/07 Gesundheit", "/Familie/07 Gesundheit"] and st["fehlend"] == ["/Alt/Gesundheit"]
    assert any("austragen" in m for m in meldungen)

    # ohne peBs Ordnerstruktur und ohne Eintrag: wie bisher selbst suchen
    async def ohne(hass, themen, gemeinsam_zuerst=False):
        return None

    async def gefunden(hass, zugang):
        return ["/home/Drive/Gesundheit"]

    monkeypatch.setattr(ablageorte, "ordner_fuer", ohne)
    monkeypatch.setattr(quellen, "webdav_ordner_finden", gefunden)
    kk.opt["drive_ordner"] = ""
    kk.daten.pop("drive_gefunden", None)
    asyncio.run(kk._drive([]))
    assert gelesen["ordner"] == ["/home/Drive/Gesundheit"] and kk.status["quellen"]["drive"]["automatisch"]


def test_zuzahlungen(kk):
    p = _person(kk)["key"]
    jahr = int(kk.heute()[:4])
    erg = asyncio.run(kk.async_zuzahlung_beleg({"datum": f"{jahr}-03-02", "person": p, "art": "arznei",
                                                "preis": 80.0}))
    assert erg["betrag"] == 8.0 and erg["berechnet"]  # 10 % von 80 € (bis 2026 und ab 2027 gleich)
    with pytest.raises(ValueError):
        asyncio.run(kk.async_zuzahlung_beleg({"datum": f"{jahr}-03-02", "art": "sonstige"}))
    regel = "ab_2027" if jahr >= 2027 else "bis_2026"
    asyncio.run(kk.async_zuzahlung_jahr({"jahr": jahr, "einnahmen": [{"name": "Gehalt", "betrag": 300.0}],
                                         "kinder": 0, "partner": False}))
    j = next(x for x in kk.ergebnis["zuzahlung"]["jahre"] if x["jahr"] == jahr)
    assert j["grenze"] == 6.0 and j["status"] == "erreicht" and j["zu_viel"] == 2.0 and j["regel"] == regel
    hinweise = kk.ergebnis["auswertung"]["alle"]["hinweise"]
    assert any(h.get("id") == f"zz:{jahr}:erreicht" and h.get("tab") == "zuzahlung" for h in hinweise)
    d = kk.diagnose()["zuzahlung"]
    assert (d["belege"], d["jahre_eingestellt"], d["je_jahr"][str(jahr)]["zaehlen"]) == (1, 1, 1)
    assert "Gehalt" not in json.dumps(kk.diagnose(), ensure_ascii=False)  # Diagnose nur mit Zählwerten
    json.dumps(kk.ergebnis)
    # Antrag gestellt → kein Hinweis mehr; dann alles wieder löschen
    asyncio.run(kk.async_zuzahlung_jahr({"jahr": jahr, "antrag": "beantragt", "antrag_datum": f"{jahr}-12-01"}))
    assert not any(str(h.get("id", "")).startswith(f"zz:{jahr}") for h in kk.ergebnis["auswertung"]["alle"]["hinweise"])
    assert kk.daten["zuzahlung"]["jahre"][str(jahr)]["einnahmen"][0]["betrag"] == 300.0  # Teil-Speichern behält den Rest
    asyncio.run(kk.async_zuzahlung_beleg({}, loeschen=erg["beleg"]))
    asyncio.run(kk.async_zuzahlung_jahr({"jahr": jahr, "loeschen": True}))
    assert kk.daten["zuzahlung"] == {"jahre": {}, "belege": {}}
