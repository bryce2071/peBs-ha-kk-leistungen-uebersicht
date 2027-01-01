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
