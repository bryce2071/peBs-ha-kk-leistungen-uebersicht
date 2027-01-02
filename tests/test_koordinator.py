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


# ---------------------------------------------------------------- ab 1.14.0: Hinweise abhaken

def _hinweis(k, anfang):
    from custom_components.pebs_kk_leistungen import hinweise  # noqa: PLC0415

    return next(h for h in hinweise.alle_hinweise(k.ergebnis) if h["id"].startswith(anfang))


def test_hinweise_haben_feste_kennungen(kk):
    from custom_components.pebs_kk_leistungen import hinweise  # noqa: PLC0415

    for a in kk.ergebnis["auswertung"].values():
        ids = [h["id"] for h in a["hinweise"]]
        assert all(ids) and len(ids) == len(set(ids))
        assert all(i.isascii() for i in ids)  # gleicher Schlüssel in Karte (UTF-16) und Python
    assert all(h["antwort"] == {"status": "offen", "offen": True, "zu": False}
               for h in hinweise.alle_hinweise(kk.ergebnis))
    d = _hinweis(kk, "datenstand:")
    assert [x["key"] for x in d["dokumente"]] == ["datei:leistungsauskunft.pdf"]
    json.dumps(kk.ergebnis)


def test_hinweis_beantworten_wie_zu_tun(kk):
    zentrale = ("pebs_assistent", "verbund_status")
    kk.hass.services.da[zentrale] = {"ok": True}
    hid = _hinweis(kk, "zahn:kontrolle:")["id"]

    async def ablauf():
        r = await kk.async_hinweis_antwort(hid, "erledigt")
        await kk.hass.aufgaben_abwarten()
        return r

    r = asyncio.run(ablauf())
    assert r["ok"] and r["status"] == "erledigt" and r["vorher"] == {"status": "offen", "spaeter": ""}
    assert all(h["antwort"]["zu"] for a in kk.ergebnis["auswertung"].values() for h in a["hinweise"]
               if h["id"] == hid)
    assert kk.ergebnis["hinweise_offen"] == 3 and kk.aenderung == 1
    # an die Zentrale nur Prüfsumme, neutraler Titel, Schlüssel aus „Weitergeben“ – keine Bezüge
    (domain, dienst, daten), = [a for a in kk.hass.services.aufrufe if a[:2] == zentrale]
    assert daten["herkunft"] == "pebs_kk_leistungen" and daten["status"] == "erledigt"
    assert daten["id"].startswith("kk") and "zahn" not in daten["id"] and daten["bezuege"] == []
    assert daten["titel"] == "Hinweis in peBs Krankenkassenleistungen"
    assert daten["schluessel"] == koordinator.wg_schluessel("peBs Krankenkassenleistungen", f"hinweis:{hid}")
    # „nichts zu tun“ ist im Verbund auch erledigt – kein zweiter Aufruf; „offen“ meldet wieder
    asyncio.run(kk.async_hinweis_antwort(hid, "hat_sich_erledigt"))
    assert len(kk.hass.services.aufrufe) == 1
    r = asyncio.run(kk.async_hinweis_antwort(hid, "spaeter", "2026-12-24"))
    assert r["ok"] and r["status"] == "spaeter" and r["spaeter"] == "2026-12-24"
    assert r["vorher"]["status"] == "hat_sich_erledigt"
    st = _hinweis(kk, hid)["antwort"]
    assert st["status"] == "spaeter" and not st["offen"]

    async def zurueck():
        r = await kk.async_hinweis_antwort(hid, "offen")
        await kk.hass.aufgaben_abwarten()
        return r

    assert asyncio.run(zurueck())["status"] == "offen"
    assert hid not in kk.daten["antworten"]
    assert [a[2]["status"] for a in kk.hass.services.aufrufe] == ["erledigt", "spaeter", "offen"]
    # gespeichert und nach dem Laden wieder da
    asyncio.run(kk.async_hinweis_antwort(hid, "zu_klaeren"))
    k2 = koordinator.KKLeistungen(kk.hass, kk.entry)
    asyncio.run(k2.async_laden())
    assert k2.daten["antworten"][hid]["status"] == "zu_klaeren"
    # Fehler: unbekannter Hinweis, „später“ ohne gültigen Tag
    assert not asyncio.run(kk.async_hinweis_antwort("gibt:es:nicht", "erledigt"))["ok"]
    assert "morgen" in asyncio.run(kk.async_hinweis_antwort(hid, "spaeter", "2026-12-06"))["fehler"]
    assert kk.diagnose()["antworten"] == {"zu_klaeren": 1}


def test_claude_hakt_hinweis_ab(kk):
    hid = _hinweis(kk, "datenstand:")["id"]
    ziel = f"hinweis:{hid}"
    r = asyncio.run(kk.async_eintrag_erledigt(ziel, "a1", "Hab ich gesehen, passt so"))
    assert r["ok"] and r["ziele"] == [ziel] and "erledigt" in r["text"]
    a = kk.daten["antworten"][hid]
    assert a["von"] == "claude" and a["auftrag"] == "a1" and "passt so" in a["notiz"]
    assert _hinweis(kk, hid)["antwort"]["von"] == "claude"
    assert "war schon" in asyncio.run(kk.async_eintrag_erledigt(ziel, "a2"))["text"]
    # zurücknehmen nur mit demselben Auftrag – und nur, solange es so steht
    assert not asyncio.run(kk.async_eintrag_erledigt(ziel, "a2", rueckgaengig=True, ziele=[ziel]))["ok"]
    r = asyncio.run(kk.async_eintrag_erledigt(ziel, "a1", rueckgaengig=True, ziele=[ziel]))
    assert r["ok"] and hid not in kk.daten["antworten"]
    asyncio.run(kk.async_eintrag_erledigt(ziel, "a3"))
    asyncio.run(kk.async_hinweis_antwort(hid, "erledigt"))  # von Hand geändert
    assert not asyncio.run(kk.async_eintrag_erledigt(ziel, "a3", rueckgaengig=True, ziele=[ziel]))["ok"]
    assert not asyncio.run(kk.async_eintrag_erledigt("dok:x", "a4"))["ok"]
    assert not asyncio.run(kk.async_eintrag_erledigt("hinweis:weg", "a4"))["ok"]


def test_dokument_ansehen(kk):
    doks = {d["key"]: d for d in kk.ergebnis["dokumente"]}
    kennung = doks["datei:leistungsauskunft.pdf"]["ansicht"]
    assert kennung.isalnum() and "leistungsauskunft" not in kennung
    daten, typ, name = asyncio.run(kk.async_dokument(kennung))
    assert typ == "application/pdf" and daten[:5] == b"%PDF-" and name == "leistungsauskunft.pdf"
    daten, typ, _name = asyncio.run(kk.async_dokument(doks["datei:au.txt"]["ansicht"]))
    assert typ.startswith("text/plain")
    assert asyncio.run(kk.async_dokument("unbekannt")) is None


def test_verbund_dokumente_ohne_gesundheitsdaten(kk):
    kk.daten["dokumente"].update({
        "paperless:5": {"key": "paperless:5", "art": "leistungsauskunft", "titel": "Geheimer Titel"},
        "paperless:6": {"key": "paperless:6", "art": "krankmeldung", "titel": "Geheimer Titel"},
        "paperless:7": {"key": "paperless:7", "art": "irrelevant"}})
    kk.daten["eingaben"]["dokumente_aus"] = ["paperless:5"]
    r = kk.verbund_dokumente(["paperless:5", "paperless:6", "paperless:7", "paperless:8", "dokument:d1"])
    assert [(t["bezug"], t["titel"]) for t in r["treffer"]] == [
        ("paperless:5", "Dokumente · Leistungsauskunft"), ("paperless:6", "Krankmeldungen")]
    assert "ausgeblendet" in r["treffer"][0]["text"] and "Geheim" not in str(r)


def test_verbund_korrektur(kk):
    """Ab 1.16.0: im peBs Assistenten zurücknehmen und wieder zählen."""
    kk.daten["dokumente"]["paperless:5"] = {"key": "paperless:5", "art": "leistungsauskunft", "titel": "Geheimer Titel"}

    def los(**d):
        return asyncio.run(kk.async_verbund_korrektur(d))

    assert los(paperless_id=5)["posten"][0]["weg"] is False and los(paperless_id=6)["posten"] == []
    assert "Geheim" not in str(los(paperless_id=5))
    assert los(paperless_id=5, aktion="weg")["ok"] and "paperless:5" in kk.daten["eingaben"]["dokumente_aus"]
    kk.daten["dokumente"].setdefault("paperless:5", {"key": "paperless:5", "art": "leistungsauskunft"})
    assert los(paperless_id=5)["posten"][0]["weg"]
    assert los(paperless_id=5, aktion="zurueck")["ok"] and not kk.daten["eingaben"]["dokumente_aus"]
    assert not los(paperless_id=6, aktion="weg")["ok"]


def test_nach_verbindungsabbruch_wird_nachgeholt(kk, monkeypatch):
    """Ab 1.18.1: War eine Quelle nicht erreichbar, zehn Minuten später noch einmal, höchstens NACHHOLEN_MAX-mal."""
    from custom_components.pebs_kk_leistungen import verbindung

    geplant, laeufe, weg = [], [], []

    def spaeter(_hass, sekunden, aktion):
        geplant.append((sekunden, aktion))
        return lambda: weg.append(1)

    kaputt = {"an": True}

    async def lauf(grund, holen=True):
        laeufe.append(grund)
        if kaputt["an"]:
            verbindung._stand["ausfaelle"] += 1

    monkeypatch.setattr(koordinator, "async_call_later", spaeter)
    monkeypatch.setattr(kk, "async_aktualisieren", lauf)
    kk._abmelden = [lambda: None]
    asyncio.run(kk._zeitplan())
    for _ in range(10):  # dauerhaft kaputt: nicht endlos
        if len(geplant) == len(laeufe):
            asyncio.run(geplant[-1][1]())
    assert len(geplant) == verbindung.NACHHOLEN_MAX and len(laeufe) == verbindung.NACHHOLEN_MAX + 1
    assert geplant[0][0] == verbindung.NACHHOLEN_S
    # Neuer Zeitplan zählt von vorn; klappt das Nachholen, ist Schluss
    asyncio.run(kk._zeitplan())
    kaputt["an"] = False
    asyncio.run(geplant[-1][1]())
    assert len(geplant) == verbindung.NACHHOLEN_MAX + 1 and kk._nachholen_ab is None
    # Beendet: nichts mehr planen
    kaputt["an"], kk._abmelden = True, []
    asyncio.run(kk._zeitplan())
    assert len(geplant) == verbindung.NACHHOLEN_MAX + 1


def test_lernt_aus_antworten_und_fragt_nach(kk):
    """Ab 1.25.0: Antworten bleiben als Wissen gespeichert; unklare eigene Antworten fragt der peBs Assistent."""
    hid = _hinweis(kk, "zahn:kontrolle:")["id"]
    r = asyncio.run(kk.async_hinweis_antwort(hid, "eigen:Blaue Mappe"))
    assert r["status"] == "zu_klaeren" and "kenne ich noch nicht" in r["text"]
    g = asyncio.run(kk.assistent_offen())["gruppen"][-1]
    assert g["key"] == "antworten" and len(g["eintraege"]) == 1
    r = asyncio.run(kk.async_assistent_entscheiden("antworten", g["eintraege"][0]["id"], "erledigt", None))
    assert r["ok"] and kk.daten["antworten"][hid]["status"] == "erledigt"
    assert asyncio.run(kk.assistent_offen())["gruppen"][-1]["key"] != "antworten"
    kk.daten["antworten"].clear()  # die Antwort ist vergessen, das Wissen bleibt
    asyncio.run(kk._antworten_uebernehmen())
    assert "Blaue Mappe" in _hinweis(kk, hid)["wissen"]["satz"]
    koordinator.hinweise.GELERNT.clear()
