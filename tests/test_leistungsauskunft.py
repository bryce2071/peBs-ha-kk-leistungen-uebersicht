"""Leistungsauskunft: Kopf, Lesen über Positionen (wie das Original) und über den vermischten Text."""

from collections import Counter

import beispiele
from conftest import HEUTE

from custom_components.pebs_kk_leistungen import erkennen, leistungsauskunft as la, pdf_lesen


def _nach_bereich(zeilen):
    return Counter(z["bereich"] for z in zeilen)


def test_kopf(la_pdf):
    text = "\n".join(z["text"] for s in pdf_lesen.seiten(la_pdf) for z in pdf_lesen.zeilen(s["teile"]))
    assert la.ist_leistungsauskunft(text)
    k = la.kopf_lesen(text)
    assert k["name"] == "Max Muster" and k["kvnr"] == "X123456789" and k["datenstand"] == "2026-04-01"
    assert k["zeitraum"] == {"von": "2016-01-01", "bis": "2026-04-01"}
    assert "Arzneimittel" in k["bereiche"] and "Hilfsmittel" in k["bereiche"]


def test_positionen(la_pdf):
    zeilen, stat = la.aus_seiten(pdf_lesen.seiten(la_pdf))
    assert stat["weg"] == "positionen" and stat["ohne_spalte"] == 0
    assert _nach_bereich(zeilen) == {"krankenhaus": 1, "zahn": 3, "ambulant": 8, "arznei": 8, "hilfsmittel": 2}
    kh = next(z for z in zeilen if z["bereich"] == "krankenhaus")
    assert (kh["von"], kh["bis"]) == ("2019-03-10", "2019-03-14")
    assert kh["erbringer"]["name"] == "Klinikum Musterstadt" and kh["erbringer"]["nr"] == "261234567"
    assert [d["icd"] for d in kh["diagnosen"]] == ["K35.8", "I10.90"]
    assert kh["diagnosen"][0]["t"] == "Akute Appendizitis, nicht näher bezeichnet"
    assert any(lst["code"] == "5-470.11" for lst in kh["leistungen"])
    amb = [z for z in zeilen if z["bereich"] == "ambulant"]
    erste = amb[0]
    assert (erste["von"], erste["bis"]) == ("2025-07-01", "2025-09-15")
    assert erste["erbringer"]["lanr"] == beispiele.LANR_HAUSARZT and erste["erbringer"]["fach"] == "03"
    assert [(d["icd"], d["s"]) for d in erste["diagnosen"]] == [("I10.90", "G"), ("J30.1", "G"), ("E78.0", "G")]
    augen = next(z for z in amb if z["erbringer"]["lanr"] == beispiele.LANR_AUGEN)
    assert augen["erbringer"]["name"] == "Anna Auge" and augen["erbringer"]["ort"] == "Musterdorf"
    assert [(d["icd"], d["s"], d["seite"]) for d in augen["diagnosen"]] == [("H35.4", "A", "B"), ("H52.1", "G", "B")]
    kardio = next(z for z in amb if z["erbringer"]["lanr"] == beispiele.LANR_KARDIOLOGIE)
    assert kardio["diagnosen"][0]["icd"] == "I10.91" and kardio["erbringer"]["ort"] == "Beispielburg"
    ortho = next(z for z in amb if z["erbringer"]["lanr"] == beispiele.LANR_ORTHOPAEDIE)
    assert [(d["icd"], d["s"], d["seite"]) for d in ortho["diagnosen"]] == [("M54.5", "G", ""), ("M23.39", "V", "L")]
    arznei = [z for z in zeilen if z["bereich"] == "arznei"]
    a = arznei[0]
    assert (a["verordnet"], a["abgabe"]) == ("2026-02-24", "2026-02-26")
    assert a["verordner"]["lanr"] == beispiele.LANR_HAUSARZT and a["erbringer"]["name"] == "Linden-Apotheke"
    assert [(m["name"], m["pzn"], m["n"]) for m in a["arzneimittel"]] == [
        ("IBUPROFEN AL 600MG", "01234567", 1), ("RAMIPRIL BEISPIEL 10MG", "07654322", 1)]
    zahn = [z for z in zeilen if z["bereich"] == "zahn"]
    assert [lst["code"] for lst in zahn[0]["leistungen"]] == ["107", "01"]
    himi = [z for z in zeilen if z["bereich"] == "hilfsmittel"]
    assert himi[0]["erbringer"]["name"] == "Sanitätshaus Beispiel GmbH" and himi[0]["leistungen"][0]["gruppe"] == "21"
    assert himi[1]["leistungen"][0]["n"] == 6 and (himi[1]["von"], himi[1]["verordnet"]) == ("2025-08-01",
                                                                                             "2025-08-05")


def test_text_ersatzweg_wie_paperless(la_pdf):
    """Spalten zeilenweise vermischt (so liefert Paperless den Text): Daten, Codes und Namen trotzdem."""
    text = "\n".join(z["text"] for s in pdf_lesen.seiten(la_pdf) for z in pdf_lesen.zeilen(s["teile"]))
    zeilen, stat = la.aus_text(text)
    assert stat["weg"] == "text"
    assert _nach_bereich(zeilen) == {"krankenhaus": 1, "zahn": 3, "ambulant": 8, "arznei": 8, "hilfsmittel": 2}
    assert all(z.get("unsicher") for z in zeilen)
    amb = [z for z in zeilen if z["bereich"] == "ambulant"]
    assert [d["icd"] for d in amb[0]["diagnosen"]] == ["I10.90", "J30.1", "E78.0"]
    assert amb[0]["diagnosen"][0]["t"].startswith("Essentielle (primäre) Hypertonie")
    assert amb[0]["erbringer"]["name"] == "Dr. med. Erika Beispiel" and amb[0]["erbringer"]["lanr"] == \
        beispiele.LANR_HAUSARZT
    arznei = [z for z in zeilen if z["bereich"] == "arznei"]
    assert [(m["name"], m["pzn"], m["n"]) for m in arznei[0]["arzneimittel"]] == [
        ("IBUPROFEN AL 600MG", "01234567", 1), ("RAMIPRIL BEISPIEL 10MG", "07654322", 1)]
    assert arznei[0]["erbringer"]["name"] == "Linden-Apotheke"
    kh = next(z for z in zeilen if z["bereich"] == "krankenhaus")
    assert {d["icd"] for d in kh["diagnosen"]} == {"K35.8", "I10.90"}


def test_zeilenweise_pdf_faellt_auf_text_zurueck(la_pdf_zeilen):
    """Schreibt eine PDF die Spalten zeilenweise in ein Textstück, hilft der Textweg."""
    erg = erkennen.lesen(la_pdf_zeilen, None, {"titel": "Erhaltene Leistungen"}, HEUTE)
    assert erg["art"] == "leistungsauskunft"
    assert _nach_bereich(erg["zeilen"]) == {"krankenhaus": 1, "zahn": 3, "ambulant": 8, "arznei": 8, "hilfsmittel": 2}


def test_erkennen_mit_pdf(la_pdf):
    erg = erkennen.lesen(la_pdf, None, {"titel": "Erhaltene_Leistungen"}, HEUTE)
    assert erg["art"] == "leistungsauskunft" and erg["statistik"]["weg"] == "positionen"
    assert erg["kopf"]["person"].startswith("k") and erg["kopf"]["kvnr_maske"] == "X1…789"
    stat = erkennen.statistik_ohne_inhalt(erg)
    assert stat["bereiche"]["ambulant"] == 8 and stat["felder"]["ambulant:mit_lanr"] == 8
    assert "Muster" not in str(stat) and "I10" not in str(stat)


def test_spaltenkopf_aus_mehreren_stuecken():
    def t(x, text):
        return {"x": x, "y": 100.0, "t": text, "h": 8.0}

    teile = [t(50, "verordnet"), t(90, "am"), t(150, "verordnet"), t(190, "von"), t(300, "Abgabedatum"),
             t(400, "Lieferant/Apotheke"), t(560, "Arzneimittelname")]
    kopf = la._spaltenkopf(teile)
    assert [f for _x, f in kopf] == ["verordnet", "verordner", "abgabe", "erbringer", "arzneimittel"]
    assert [x for x, _f in kopf] == [50, 150, 300, 400, 560]
    # eine Datenzeile ist kein Spaltenkopf
    assert la._spaltenkopf([t(50, "01.02.2025"), t(150, "Dr. med. Erika Beispiel,")]) is None


def test_positionen_info_ohne_inhalte(la_pdf):
    info = la.positionen_info(pdf_lesen.seiten(la_pdf))
    assert info["seiten"] == 9 and info["kopf_erkannt"] >= 5 and info["titel_einzeln"] >= 5
    assert "Muster" not in str(info) and "I10" not in str(info)
