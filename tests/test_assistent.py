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
