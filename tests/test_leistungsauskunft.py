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


def test_zeilenweise_pdf_wird_getrennt(la_pdf_zeilen):
    """Schreibt eine PDF eine ganze Zeile in einen Textblock, werden die Zellen trotzdem getrennt gelesen."""
    erg = erkennen.lesen(la_pdf_zeilen, None, {"titel": "Erhaltene Leistungen"}, HEUTE)
    assert erg["art"] == "leistungsauskunft" and erg["statistik"]["weg"] == "positionen"
    assert _nach_bereich(erg["zeilen"]) == {"krankenhaus": 1, "zahn": 3, "ambulant": 8, "arznei": 8, "hilfsmittel": 2}
    assert not erg["statistik"]["unsicher"]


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


def test_formulare_und_versetzter_kopf_wie_original(la_pdf):
    """Andere PDF-Erzeuger: Text in Form-XObjects, jede Zelle ein eigener Textblock auf gemeinsamer Grundlinie,
    Beschriftung der ersten Spalte eine halbe Zeile versetzt."""
    original, _ = la.aus_seiten(pdf_lesen.seiten(la_pdf))
    for stil, kopf in (("formulare", "gleich"), ("spalten", "versetzt"), ("formulare", "versetzt"),
                       ("zellen", "gleich"), ("zellen", "versetzt"), ("spalten", "eingerueckt")):
        seiten = pdf_lesen.seiten(beispiele.leistungsauskunft_pdf(stil, kopf))
        zeilen, stat = la.aus_seiten(seiten)
        assert zeilen == original, (stat, kopf)
        assert stat["ohne_spalte"] == 0 and stat["koepfe"] == 5
        assert stat.get("kopf_ergaenzt", 0) == (5 if kopf == "versetzt" else 0)
        assert stat.get("kopf_ausgerichtet", 0) == (5 if kopf == "eingerueckt" else 0)
        if stil == "formulare":
            # Positionen aus dem Formular umgerechnet, doppelt gemeldeter Formulartext (bis pypdf 6) verworfen
            formulare = sum(s["formulare"] for s in seiten)
            assert formulare > 20 and sum(s["doppelt"] for s in seiten) in (0, formulare)
            texte = [t["t"] for s in seiten for t in s["teile"]]
            assert texte.count("Klinikum Musterstadt,") == 1


def test_lockerer_spaltenkopf_nur_nach_bereichstitel():
    def t(x, text):
        return {"x": x, "y": 100.0, "t": text, "h": 8.0}

    ohne_erste = [t(150, "Leistungserbringer"), t(380, "Erläuterung und Diagnose"), t(770, "Stand 2026")]
    assert la._spaltenkopf(ohne_erste) is None
    kopf = la._spaltenkopf(ohne_erste, "ambulant")
    assert kopf == [(0.0, "zeitraum"), (150, "erbringer"), (380, "diagnose")]
    arznei = [t(160, "verordnet von"), t(340, "Abgabedatum"), t(435, "Lieferant/Apotheke"), t(613, "Arzneimittelname")]
    assert [f for _x, f in la._spaltenkopf(arznei, "arznei")] == [
        "verordnet", "verordner", "abgabe", "erbringer", "arzneimittel"]
    # Deckblatt, Datenzeilen und Fremdes zwischen den Beschriftungen sind keine Kopfzeilen
    deckblatt = [t(57, "Leistungen im Zeitraum"), t(210, "Datum des Datenabzugs"), t(630, "Leistungsbereiche")]
    assert la._spaltenkopf(deckblatt, "ambulant") is None
    daten = [t(64, "01.02.2025 bis"), t(159, "Dr. med. Erika Beispiel,"), t(380, "Diagnose unklar")]
    assert la._spaltenkopf(daten, "ambulant") is None
    dazwischen = [t(150, "Leistungserbringer"), t(250, "Praxis am See"), t(380, "Erläuterung und Diagnose")]
    assert la._spaltenkopf(dazwischen, "ambulant") is None


def test_abgleich_verwirft_verschobene_positionen():
    txt = [{"bereich": "ambulant", "datum": f"2025-0{m}-01", "diagnosen": [{"icd": "I10.90"}]} for m in range(1, 9)]
    gut = [dict(z) for z in txt]
    assert la.abgleich(gut, txt)["passt"] and la.abgleich(gut, txt)["codes_gleich"] == 8
    zusammengelegt = gut[:3]  # Datensätze verschluckt
    assert not la.abgleich(zusammengelegt, txt)["passt"]
    verschoben = [{**z, "datum": f"2024-0{i + 1}-15"} for i, z in enumerate(gut)]
    assert not la.abgleich(verschoben, txt)["passt"]


def test_positionen_info_mit_formularen_ohne_inhalte():
    info = la.positionen_info(pdf_lesen.seiten(beispiele.leistungsauskunft_pdf("formulare", "versetzt")))
    assert info["formulare"] > 20 and info["doppelt_verworfen"] in (0, info["formulare"])
    assert info["kopf_ergaenzt"] == 5 and info["kopf_erkannt"] == 0 and info["pypdf"]
    umgebung = info["umgebung"][0]["zeilen"]
    assert any(st[1] == "zeitraum" for z in umgebung for st in z["stuecke"])
    text = str(info)
    for verboten in ("Muster", "I10", "Klinikum", "Appendizitis", "X123", "Zahnfee", "Stand"):
        assert verboten not in text


def test_position_bei_zellen_auf_gleicher_grundlinie():
    """pypdf (bis Version 6) merkt sich bei Textblöcken auf derselben Grundlinie die falsche Position – sie wird
    beim ersten Textbefehl jedes Stücks genommen (auch beim getrennten Lesen)."""
    pdf = beispiele.leistungsauskunft_pdf("zellen")
    assert sum(s["getrennt"] for s in pdf_lesen.seiten(pdf, trennen=True)) > 100
    seiten = pdf_lesen.seiten(pdf)
    assert sum(s["getrennt"] for s in seiten) == 0
    kopf = next(z for s in seiten for z in pdf_lesen.zeilen(s["teile"]) if z["text"].startswith("Zeitraum"))
    assert [round(t["x"]) for t in kopf["teile"]] == [64, 159, 370, 581]
    assert all(t["x"] > 1 for s in seiten for t in s["teile"])


def test_aufbau_ohne_inhalte(la_pdf):
    _zeilen, stat = la.aus_seiten(pdf_lesen.seiten(la_pdf))
    amb = stat["aufbau"]["ambulant"]
    assert [f for f, _x in amb["kopf"]] == ["zeitraum", "erbringer", "diagnose"]
    erster = amb["beispiele"][0]
    assert erster["zeitraum"] == ["14d1b", "10d1"] and any("n" in g for g in erster["erbringer"])
    assert any("i" in g for g in erster["diagnose"])
    text = str(stat["aufbau"])
    for verboten in ("Muster", "I10", "Beispiel", "Hypertonie", "Linden"):
        assert verboten not in text


def test_einzeln_gesetzte_zeichen_bleiben_zusammen():
    """Setzt ein Erzeuger jedes Zeichen einzeln, wird nicht getrennt – pypdf fügt die Wörter selbst zusammen."""
    from io import BytesIO

    from reportlab.pdfgen import canvas

    puffer = BytesIO()
    c = canvas.Canvas(puffer, pagesize=(842, 595))
    to = c.beginText(100, 400)
    to.setFont("Helvetica", 10)
    x = 100.0
    for zeichen in "Beispielwort und mehr":
        to.setTextOrigin(x, 400)
        to.textOut(zeichen)
        x += c.stringWidth(zeichen, "Helvetica", 10)
    c.drawText(to)
    c.showPage()
    c.save()
    seite = pdf_lesen.seiten(puffer.getvalue())[0]
    # ein Stück; wie pypdf die Leerzeichen setzt, hängt von seiner Version ab
    assert seite["getrennt"] == 0 and [t["t"].replace(" ", "") for t in seite["teile"]] == ["Beispielwortundmehr"]


def test_gesperrte_ueberschrift_wird_erkannt():
    """Einzeln gesetzte Buchstaben der Überschrift: das Dokument wird trotzdem als Leistungsauskunft erkannt."""
    pdf = beispiele.leistungsauskunft_pdf(titel_einzeln=True)
    erg = erkennen.lesen(pdf, None, {"titel": "Erhaltene Leistungen"}, HEUTE)
    assert erg["art"] == "leistungsauskunft" and erg["statistik"]["weg"] == "positionen"
    assert _nach_bereich(erg["zeilen"]) == {"krankenhaus": 1, "zahn": 3, "ambulant": 8, "arznei": 8, "hilfsmittel": 2}
    assert la.ist_leistungsauskunft("L E I S T U N G S A U S K U N F T\nVersichertennummer: X123456789")
