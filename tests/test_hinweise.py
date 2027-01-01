"""Hinweise abhaken (ab 1.14.0): Zustände wie „Zu tun“ im peBs Assistenten, später, Stand im Verbund, Details."""

import pytest

from custom_components.pebs_kk_leistungen import hinweise as H

HEUTE = "2026-12-06"
ZEIT = "2026-12-06T10:00:00+01:00"


def test_zustaende_wie_zu_tun_im_assistenten():
    # gleiche Schlüssel und Texte wie logik.AUFGABE_STATUS / AUFGABE_STATUS in der Karte des Assistenten
    assert H.STATUS == ("offen", "zu_pruefen", "zu_klaeren", "wartet", "erledigt", "hat_sich_erledigt", "abgelehnt",
                        "ignoriert", "falsch")
    assert H.ABSCHLUSS == ("erledigt", "hat_sich_erledigt", "abgelehnt", "ignoriert", "falsch")
    assert H.STATUS_TEXT["hat_sich_erledigt"] == "nichts zu tun"
    assert H.STATUS_TEXT["abgelehnt"] == "nein – mache ich nicht"
    assert H.STATUS_TEXT["wartet"] == "wartet auf Antwort"


def test_antwort_neu_und_stand():
    a = H.antwort_neu("erledigt", None, HEUTE, ZEIT)
    assert a == {"status": "erledigt", "zeit": ZEIT, "von": "hand"}
    st = H.stand(a, HEUTE)
    assert st["status"] == "erledigt" and st["zu"] and not st["offen"]
    assert H.antwort_neu("offen", None, HEUTE, ZEIT) is None  # wieder offen: Antwort fällt weg
    assert H.antwort_neu("nichts_zu_tun", None, HEUTE, ZEIT)["status"] == "hat_sich_erledigt"
    assert H.stand(H.antwort_neu("zu_klaeren", None, HEUTE, ZEIT), HEUTE)["offen"]  # noch zu tun
    with pytest.raises(ValueError):
        H.antwort_neu("vielleicht", None, HEUTE, ZEIT)
    with pytest.raises(ValueError):
        H.antwort_neu("spaeter", None, HEUTE, ZEIT)
    with pytest.raises(ValueError):
        H.antwort_neu("spaeter", HEUTE, HEUTE, ZEIT)  # erst ab morgen
    with pytest.raises(ValueError):
        H.antwort_neu("spaeter", "2029-01-01", HEUTE, ZEIT)  # höchstens zwei Jahre
    s = H.antwort_neu("spaeter", "2026-12-20", HEUTE, ZEIT)
    assert s["status"] == "offen" and s["spaeter"] == "2026-12-20"
    st = H.stand(s, HEUTE)
    assert st["status"] == "spaeter" and not st["offen"] and not st["zu"] and st["spaeter"] == "2026-12-20"
    st = H.stand(s, "2026-12-20")  # der Tag ist da: wieder offen, mit Marke
    assert st["status"] == "offen" and st["offen"] and st["wieder"] == "2026-12-20"
    assert H.stand(None, HEUTE) == {"status": "offen", "offen": True, "zu": False}


def test_stand_im_verbund():
    assert H.verbund_status(None, HEUTE) == "offen"
    for s, v in (("zu_pruefen", "offen"), ("wartet", "offen"), ("erledigt", "erledigt"),
                 ("hat_sich_erledigt", "erledigt"), ("abgelehnt", "ignoriert"), ("ignoriert", "ignoriert")):
        assert H.verbund_status(H.antwort_neu(s, None, HEUTE, ZEIT), HEUTE) == v, s
    spaeter = H.antwort_neu("spaeter", "2026-12-20", HEUTE, ZEIT)
    assert H.verbund_status(spaeter, HEUTE) == "spaeter"
    assert H.verbund_status(spaeter, "2026-12-21") == "offen"


def test_kennungen_ohne_inhalte():
    assert H.kennung("Mittel A", "2026-01-01") == H.kennung("Mittel A", "2026-01-01")
    z = H.zentrale_id("au:fall:2026-03-10:k1:ueber")
    assert z.startswith("kk") and len(z) == 16 and "2026" not in z and "fall" not in z


def _ergebnis():
    gemeinsam = {"id": "zz:2026:erreicht", "titel": "Belastungsgrenze 2026 erreicht"}
    return {
        "auswertung": {
            "alle": {"hinweise": [{"id": "datenstand:2026-04-01", "titel": "Datenstand"}, gemeinsam]},
            "k1": {"hinweise": [{"id": "datenstand:2026-04-01", "titel": "Datenstand"}]},
        },
        "zuzahlung": {"hinweise": [gemeinsam]},
    }


def test_anwenden_und_aufraeumen():
    erg = _ergebnis()
    antworten = {"datenstand:2026-04-01": {"status": "erledigt", "zeit": ZEIT},
                 "alt": {"status": "ignoriert", "zeit": "2024-01-01T00:00:00", "gesehen": "2024-01-01"}}
    offen = H.anwenden(erg, antworten, HEUTE)
    assert offen == 1  # bei „alle“ ist nur die Belastungsgrenze offen
    assert all(h["antwort"]["zu"] for p in ("alle", "k1") for h in erg["auswertung"][p]["hinweise"]
               if h["id"].startswith("datenstand"))
    assert erg["zuzahlung"]["hinweise"][0]["antwort"]["offen"]
    assert len(H.alle_hinweise(erg)) == 3  # der gemeinsame Hinweis zählt einmal
    assert H.finden(erg, "zz:2026:erreicht")["titel"].startswith("Belastungsgrenze")
    assert antworten["datenstand:2026-04-01"]["gesehen"] == HEUTE
    assert H.aufraeumen(antworten, HEUTE) == 1 and "alt" not in antworten


def test_details_dokumente_buchungen_zahlungen():
    doks = [
        {"key": "datei:la.pdf", "art": "leistungsauskunft", "datenstand": "2026-04-01", "person": "k1",
         "titel": "LA", "art_name": "Leistungsauskunft", "quelle": "datei", "ansicht": "abc"},
        {"key": "paperless:7", "art": "leistungsauskunft", "datenstand": "2026-04-01", "person": "k2", "titel": "LA 2",
         "quelle": "paperless", "ansicht": "def"},
        {"key": "paperless:8", "art": "patientenquittung", "zeitraum": {"von": "2026-01-01", "bis": "2026-06-30"},
         "person": "k1", "titel": "PQ", "quelle": "paperless"},
        {"key": "drive:/au.pdf", "art": "krankmeldung", "person": "k1", "titel": "AU", "quelle": "drive"},
        {"key": "paperless:9", "art": "patientenquittung", "datum": "2025-03-01", "person": "k1", "ausgeblendet": True},
    ]
    hw = [
        {"id": "datenstand:2026-04-01"},
        {"id": "au:fall:2026-10-01:k1:ueber", "von": "2026-10-01", "belege": ["drive:/au.pdf", "fehlt"]},
        {"id": "zz:2026:erreicht", "jahr": 2026},
        {"id": "zz:2027:voraus", "jahr": 2027},
        {"id": "zz:2026:einnahmen", "jahr": 2026},
        {"id": "zz:2024:zurueck", "jahr": 2024},
        {"id": "zahn:bonus:60:50:2024"},
    ]
    H.ergaenzen(hw, "k1", doks, "DAK", HEUTE)
    d, fall, erreicht, voraus, einnahmen, alt, bonus = hw
    assert [x["key"] for x in d["dokumente"]] == ["datei:la.pdf"]  # nur die eigene Auskunft
    assert d["dokumente"][0]["ansicht"] == "abc" and "buchungen" not in d
    assert [x["key"] for x in fall["dokumente"]] == ["drive:/au.pdf"]
    assert fall["buchungen"]["filter"] == {"suche": "DAK", "richtung": "ein", "von": "2026-10-01"}
    assert [x["key"] for x in erreicht["dokumente"]] == ["paperless:8"] and erreicht["zahlungen"]
    assert erreicht["buchungen"]["filter"] == {"suche": "DAK", "richtung": "ein", "von": "2026-01-01"}
    assert voraus["buchungen"]["filter"] == {"suche": "DAK", "richtung": "aus", "von": "2026-09-01",
                                             "bis": "2027-01-31"}
    assert einnahmen["buchungen"]["filter"]["suche"] == "apotheke"
    assert "zahlungen" not in alt and alt["buchungen"]["filter"]["von"] == "2024-01-01"
    assert set(bonus) == {"id"}  # ohne Dokumente, Buchungen oder Zahlungen nichts dazu
    alle = [{"id": "datenstand:2026-04-01"}]
    H.ergaenzen(alle, "alle", doks, "", HEUTE)
    assert [x["key"] for x in alle[0]["dokumente"]] == ["datei:la.pdf", "paperless:7"]
    ohne_kasse = [{"id": "zz:2026:erreicht"}]
    H.ergaenzen(ohne_kasse, "alle", doks, "", HEUTE)
    assert "buchungen" not in ohne_kasse[0]
