"""Hinweise für „Zu entscheiden“ im peBs Assistenten (ab 1.21.0) – erfundene Hinweise."""

from __future__ import annotations

import pytest

from custom_components.pebs_kk_leistungen import assistent as assi

HEUTE = "2027-01-01"


def _hinweise() -> list[dict]:
    a = {"id": "h-a", "titel": "Muster-Hinweis A", "text": "Text A.", "art": "pruefen",
         "antwort": {"status": "offen", "offen": True, "zu": False}}
    b = {"id": "h-b", "titel": "Muster-Hinweis B", "text": "Text B.", "art": "info",
         "antwort": {"status": "erledigt", "offen": False, "zu": True}}
    return [a, b, dict(a)]  # derselbe Hinweis bei „Alle“ und bei einer Person


def test_jede_kennung_nur_einmal():
    g = assi.gruppen(_hinweise(), HEUTE, True)[0]
    assert [e["id"] for e in g["eintraege"]] == ["h-a"] and [e["id"] for e in g["verworfen"]] == ["h-b"]
    e = g["eintraege"][0]
    assert "Prüfen" in e["unter"] and e["hinweis"] == "Text A."
    assert [a["key"] for a in e["aktionen"]] == ["erledigt", "hat_sich_erledigt", "anders"]
    assert assi.gruppen(_hinweise(), HEUTE)[0]["verworfen"] == []


def test_antworten():
    assert assi.hinweis_antwort("erledigt", None)["antwort"] == "erledigt"
    assert assi.hinweis_antwort("anders", {"zustand": "spaeter", "wieder_am": "2027-02-01"})["spaeter"] == "2027-02-01"
    with pytest.raises(ValueError):
        assi.hinweis_antwort("anders", {"zustand": "x"})


def test_fuer_wen_ist_das_dokument():
    doks = [{"key": "datei:Muster.pdf", "titel": "Muster", "art_name": "Krankmeldung", "person": "", "krankmeldungen": 1},
            {"key": "paperless:2", "titel": "klar", "person": "p1"},
            {"key": "paperless:3", "titel": "aus", "person": "", "ausgeblendet": True}]
    personen = [{"key": "p1", "name": "Erika Muster"}, {"key": "p2", "name": "alt", "ziel": "p1"}]
    g = assi.person_gruppe(doks, personen, HEUTE)
    assert g["key"] == "person" and len(g["eintraege"]) == 1
    e = g["eintraege"][0]
    assert e["id"] == assi.kennung("datei:Muster.pdf") and "Muster" in e["titel"]
    assert [a["key"] for a in e["aktionen"]] == ["zuordnen", "nicht_auswerten"]
    assert e["felder"][0]["optionen"] == [{"wert": "p1", "name": "Erika Muster"}]
    assert assi.dokument_zu_kennung(doks, e["id"])["key"] == "datei:Muster.pdf"
    assert assi.kennung("") == "d811c9dc5" and assi.kennung("a") == "de40c292c"  # FNV-1a, wie in der Karte
    # ab 1.22.1: ein Schreiben ohne Leistungen und Krankmeldungen ist keine Frage
    assert assi.ohne_person([{"key": "x", "titel": "PIN-Brief", "person": ""}]) == []


def test_belege_in_der_frage():
    """Ab 1.26.0: Dokumente und Buchungen stehen in der Frage, Einnahmen werden gleich dort eingetragen."""
    from custom_components.pebs_kk_leistungen import kommunikation

    doks = [{"key": "paperless:7", "titel": "Auskunft", "art": "leistungsauskunft", "datenstand": "2026-12-01"},
            {"key": "drive:/a.pdf", "ansicht": "abc", "titel": "Krankmeldung", "krankmeldungen": 1}]
    hs = [{"id": "zahn:x", "titel": "Zahn", "text": "", "quellen": [{"titel": "Q", "url": "https://example.org"}]},
          {"id": "zz:2024:einnahmen", "titel": "Grenze", "text": ""}]
    b = {"zahn:x": [{"id": "1", "datum": "2026-01-01", "gegenpartei": "Kasse", "betrag": 5.0}]}
    g = {e["id"]: e for e in assi.gruppen(hs, "2027-01-01", False, doks, b)[0]["eintraege"]}
    assert g["zahn:x"]["details"][0]["paperless_id"] == 7 and g["zahn:x"]["details"][1]["betrag"] == 5.0
    assert g["zahn:x"]["quellen"][0]["url"] and g["zz:2024:einnahmen"]["paperless_id"] == 7
    assert g["zz:2024:einnahmen"]["aktionen"][0]["key"] == "einnahmen"
    p = assi.person_gruppe(doks, [{"key": "mia", "name": "Mia"}], "2027-01-01")["eintraege"][0]
    assert p["datei"].endswith("/abc") and "in der Karte" not in p["hinweis"]
    assert kommunikation.person_erkennen("Dr. med. Paul Muster, Patient: Mia Muster", {"Paul": "p", "Mia": "m"}) == "m"
