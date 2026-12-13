"""Patientenquittung, Medikationsliste, Krankmeldungen, Kalender, Kommunikation, Wissen."""

from datetime import date

import beispiele
from conftest import HEUTE

from custom_components.pebs_kk_leistungen import (
    erkennen,
    kalender,
    kommunikation,
    krankmeldung,
    medikationsliste,
    patientenquittung as pq,
    wissen,
)


def test_patientenquittung():
    t = beispiele.PATIENTENQUITTUNG
    assert pq.ist_patientenquittung(t)
    k = pq.kopf_lesen(t)
    assert k["kvnr"] == "X123456789" and k["name"] == "Max Muster" and k["datenstand"] == "2024-11-04"
    assert k["summen"]["ambulant"] == 1234.56 and k["summen"]["krankenhaus"] == 2584.14
    zeilen, _stat = pq.aus_text(t)
    amb = [z for z in zeilen if z["bereich"] == "ambulant"]
    assert [(z["von"], z["bis"], z.get("betrag")) for z in amb] == [
        ("2023-10-10", "2023-12-20", 161.88), ("2024-04-14", "2024-04-14", 6.25), ("2024-03-03", "2024-03-03", 97.97)]
    assert amb[0]["erbringer"]["name"] == "Dr. med. Erika Beispiel"
    assert [d["icd"] for d in amb[0]["diagnosen"]] == ["I10.90", "E78.0"] and amb[1].get("diagnosen", []) == []
    zahn = next(z for z in zeilen if z["bereich"] == "zahn")
    assert zahn["erbringer"]["name"] == "Praxis Zahnfee" and zahn["betrag"] == 33.52 and zahn["eigenanteil"] == 0
    arznei = [z for z in zeilen if z["bereich"] == "arznei"]
    assert [m["name"] for m in arznei[0]["arzneimittel"]] == ["AMLODIPIN BEISPIEL 5MG", "AMOXICILLIN AL 1000MG"]
    assert arznei[0]["betrag"] == 31.38 and arznei[0]["zuzahlung"] == 15.0
    kh = next(z for z in zeilen if z["bereich"] == "krankenhaus")
    assert kh["erbringer"]["name"].startswith("Klinikum Muster") and kh["eigenanteil"] == 50.0
    himi = next(z for z in zeilen if z["bereich"] == "hilfsmittel")
    assert himi["leistungen"][0]["gruppe"] == "17" and himi["betrag"] == 247.30 and himi["eigenanteil"] == 27.47


def test_medikationsliste_text():
    t = beispiele.MEDIKATIONSLISTE
    assert medikationsliste.ist_medikationsliste(t)
    k = medikationsliste.kopf_lesen(t)
    assert k["kvnr"] == "X123456789" and k["datenstand"] == "2027-01-06"
    zeilen, _ = medikationsliste.aus_text(t)
    assert len(zeilen) == 2
    a, b = zeilen[0]["arzneimittel"][0], zeilen[1]["arzneimittel"][0]
    assert a["pzn"] == "07654322" and a["dosierung"] == "1-0-0-0" and a["name"].startswith("Ramipril")
    assert b["wirkstoff"] == "Ramipril" and b["staerke_text"] == "5 mg" and b["dosierung"] == "1-0-1-0"
    assert zeilen[0]["erbringer"]["name"] == "Linden-Apotheke"


def test_krankmeldung():
    km = krankmeldung.lesen(beispiele.AU_TEXT, "AU", HEUTE)
    assert km == [{"quelle_art": "au", "art": "erst", "arbeitsunfall": False, "unsicher": False,
                   "von": "2025-10-27", "bis": "2025-10-31", "festgestellt": "2025-10-27",
                   "diagnosen": [{"icd": "J06.9", "s": "G", "seite": "", "t": ""}]}]
    # Nur Titel (Scan ohne Text): ein ausdrücklicher Zeitraum im Dateinamen gilt als sicher
    km = krankmeldung.lesen("", "AU Max Muster 2023-11-29 bis 30", HEUTE)
    assert (km[0]["von"], km[0]["bis"], km[0]["unsicher"], km[0]["zeitraum_aus"]) == (
        "2023-11-29", "2023-11-30", False, "dateiname")
    km = krankmeldung.lesen("", "AU 2023-11-29 bis 03", HEUTE)
    assert km[0]["bis"] == "2023-12-03"
    # nur ein Datum im Titel (ohne Text): bleibt „unsicher“
    km = krankmeldung.lesen("", "AU 2023-11-29", HEUTE)
    assert (km[0]["von"], km[0]["bis"], km[0]["unsicher"]) == ("2023-11-29", "2023-11-29", True)
    # Liste von AU-Zeiten
    liste = "Bescheinigung über Arbeitsunfähigkeitszeiten\n02.02.2024 - 09.02.2024\n10.10.2024 bis 11.10.2024"
    km = krankmeldung.lesen(liste, "", HEUTE)
    assert [(k["von"], k["bis"]) for k in km] == [("2024-02-02", "2024-02-09"), ("2024-10-10", "2024-10-11")]
    assert krankmeldung.ist_krankmeldung("", "Krankmeldung Max")
    erg = erkennen.lesen(None, beispiele.AU_TEXT, {"titel": "AU"}, HEUTE)
    assert erg["art"] == "krankmeldung" and erg["kopf"]["kvnr"] == "X123456789"


def test_zeitraum_aus_dem_dateinamen():
    z = krankmeldung.titel_zeitraum
    assert z("AU Max 2025-03-10 bis 2025-03-14.pdf") == ("2025-03-10", "2025-03-14")
    assert z("AU 2025-03-10 – 2025-03-14") == ("2025-03-10", "2025-03-14")
    assert z("AU 2025-03-10 bis 14.pdf") == ("2025-03-10", "2025-03-14")
    assert z("AU 2025-03-28 bis 04-02") == ("2025-03-28", "2025-04-02")
    assert z("AU 2025-12-29 bis 02") == ("2025-12-29", "2026-01-02")
    assert z("Krankmeldung 10.03.2025 - 14.03.2025") == ("2025-03-10", "2025-03-14")
    assert z("Krankmeldung 29.12. bis 02.01.2026") == ("2025-12-29", "2026-01-02")
    # Kein Zeitraum: einzelnes Datum, Zeitpunkt des Scans, Nummer einer Kopie, rückwärts, über ein Jahr
    for titel in ("AU 2025-03-10.pdf", "AU Max 2025-03-14 07-43.pdf", "Scan 2025-03-10-12-30.pdf",
                  "AU 2025-03-10 - 2.pdf", "AU 2025-03-14 bis 2025-03-10", "AU 2023-01-01 bis 2025-03-10", ""):
        assert z(titel) == (None, None), titel
    # Der Zeitraum im Dateinamen gilt vor dem Text; das Gelesene bleibt zum Vergleich
    km = krankmeldung.lesen(beispiele.AU_TEXT, "AU Max Muster 2025-10-27 bis 2025-11-02.pdf", HEUTE)[0]
    assert (km["von"], km["bis"], km["zeitraum_aus"], km["unsicher"]) == ("2025-10-27", "2025-11-02", "dateiname",
                                                                          False)
    assert km["zeitraum_text"] == {"von": "2025-10-27", "bis": "2025-10-31"} and km["art"] == "erst"
    # Stimmt der Text mit dem Dateinamen überein, gibt es nichts zu vergleichen
    km = krankmeldung.lesen(beispiele.AU_TEXT, "AU 2025-10-27 bis 31", HEUTE)[0]
    assert km["zeitraum_aus"] == "dateiname" and "zeitraum_text" not in km
    # Unsicher gelesener Scan: der Dateiname entscheidet
    scan = "Arbeitsunfähigkeitsbescheinigung\nX Folgebescheinigung\n10.03.25 | 10.03.2025\n"
    km = krankmeldung.lesen(scan, "AU 2025-03-10 bis 2025-03-21 2025-03-10 12-21.pdf", HEUTE)[0]
    assert (km["von"], km["bis"], km["unsicher"], km["art"]) == ("2025-03-10", "2025-03-21", False, "folge")
    assert "zeitraum_text" not in km
    # Nur der Scan-Zeitpunkt im Namen: das Gelesene bleibt
    km = krankmeldung.lesen(beispiele.AU_TEXT, "AU Max Muster 2025-10-31 07-43.pdf", HEUTE)[0]
    assert (km["von"], km["bis"]) == ("2025-10-27", "2025-10-31") and "zeitraum_aus" not in km


def test_schreiben_ist_keine_krankmeldung():
    brief = ("Musterkasse – Postfach 12 34 – 12345 Musterstadt\nHerrn Max Muster\n\nIhre Arbeitsunfähigkeit\n\n"
             "Sehr geehrter Herr Muster,\nSie sind seit dem 03.03.2025 arbeitsunfähig. Nach sechs Wochen zahlen wir "
             "Krankengeld. Achten Sie bitte darauf, dass jede Folgebescheinigung lückenlos anschließt; die "
             "Arbeitsunfähigkeitsbescheinigung schickt die Praxis elektronisch.\n\nMit freundlichen Grüßen\n"
             "Ihre Musterkasse\n")
    assert krankmeldung.ist_schreiben(brief) and not krankmeldung.ist_krankmeldung(brief, "Brief der Kasse")
    erg = erkennen.lesen(None, brief, {"titel": "2025-03-20 Musterkasse Krankengeld Informationen.pdf"}, HEUTE)
    assert erg["art"] == "sonstiges" and erg["krankmeldungen"] == []
    # ohne Anrede (schlecht erkannter Text), aber eindeutiger Titel
    ocr = "Informationen zum Krankengeld\nArbeitsunfähigkeitsbescheinigung\n20.03.2025\n"
    assert not krankmeldung.ist_krankmeldung(ocr, "2025-03-20 Kasse Krankengeld Informationen.pdf")
    assert krankmeldung.ist_krankmeldung(ocr, "AU Krankengeld 2025-03-20.pdf")  # „AU“ im Titel: Bescheinigung
    # Liste von AU-Zeiten als Brief der Kasse bleibt eine Krankmeldung
    liste = ("Sehr geehrter Herr Muster,\nBescheinigung über Arbeitsunfähigkeitszeiten\n02.02.2024 - 09.02.2024\n"
             "Mit freundlichen Grüßen\nIhre Musterkasse")
    assert krankmeldung.ist_krankmeldung(liste, "")
    assert [(k["von"], k["bis"]) for k in krankmeldung.lesen(liste, "", HEUTE)] == [("2024-02-02", "2024-02-09")]
    # Bescheinigung mit Anschreiben: die Felder des Vordrucks entscheiden
    mit_brief = "Sehr geehrter Herr Muster,\nanbei die Bescheinigung.\nMit freundlichen Grüßen\n\n" + beispiele.AU_TEXT
    assert krankmeldung.ist_krankmeldung(mit_brief, "")
    assert krankmeldung.lesen(mit_brief, "", HEUTE)[0]["von"] == "2025-10-27"


def test_kalender():
    assert kalender.ostersonntag(2026) == date(2026, 4, 5)
    assert kalender.ostersonntag(2027) == date(2027, 3, 28)
    f = kalender.feiertage(2026, "BW")
    assert date(2026, 1, 6) in f and date(2026, 6, 4) in f and date(2026, 11, 1) in f  # Fronleichnam 4.6.
    assert date(2026, 10, 31) not in f and date(2026, 10, 31) in kalender.feiertage(2026, "NI")
    # 27.10.–31.10.2025 (Mo–Fr): 5 Kalender-, 5 Arbeitstage; über Weihnachten weniger Arbeitstage
    assert kalender.tage(date(2025, 10, 27), date(2025, 10, 31)) == {2025: (5, 5)}
    assert kalender.tage(date(2025, 12, 22), date(2026, 1, 7)) == {2025: (10, 6), 2026: (7, 3)}
    assert kalender.nur_freie_tage_dazwischen(date(2025, 10, 31), date(2025, 11, 3))  # Fr → Mo


def test_kommunikation():
    dom = kommunikation.domains("dak.de, bitmarck.de")
    m = kommunikation.aus_mail({"uid": "1", "betreff": "DAK-Gesundheit - Meine DAK - Sie haben Post",
                                "von": "service@info.dak.de", "an": "ich@example.org", "datum": "2026-01-02T10:00"},
                               dom, {"Max": "p1"})
    assert (m["richtung"], m["kanal"], m["grund"]) == ("eingang", "app", "postfach")
    m = kommunikation.aus_mail({"uid": "2", "betreff": "Frage zu meinem Antrag", "von": "ich@example.org",
                                "an": "service@dak.de", "datum": "2026-01-03"}, dom, {})
    assert (m["richtung"], m["grund"]) == ("ausgang", "antrag")
    assert kommunikation.grund("Ihr DAK-Newsletter November") == "newsletter"
    assert kommunikation.grund("DAK-Gesundheit - Neues Gerät mit App verknüpft") == "epa"
    assert kommunikation.grund("Information zum digitalen Prozess bei der Verordnung von Hilfsmitteln") == "hilfsmittel"
    assert kommunikation.grund("Bescheinigung 2017") == "bescheinigung"
    d = kommunikation.aus_dokument({"id": 5, "titel": "Bewilligung Hörgerät", "quelle": "paperless",
                                    "datum": "2024-01-02"}, "DAK-Gesundheit Postzentrum\nDatum 03.01.2024\n",
                                   ["DAK"], {})
    assert (d["richtung"], d["grund"], d["datum"]) == ("eingang", "hilfsmittel", "2024-01-03")
    assert kommunikation.person_erkennen("AU Erika Muster", {"Erika": "p2", "Max": "p1"}) == "p2"


def test_wissen():
    w = wissen.wirkstoff_finden("IBUFLAM 600MG LICHTENSTEIN")
    assert w["wirkstoff"] == "Ibuprofen" and w["gruppe"] == "nsar" and w["atc_gruppe"] == "M"
    assert wissen.wirkstoff_finden("NOVAMINSULFON LICHTEN500MG")["wirkstoff"] == "Metamizol"
    assert wissen.wirkstoff_finden("RAMIPRIL BEISPIEL 5MG")["gruppe_name"] == "Blutdrucksenker"
    assert wissen.wirkstoff_finden("SIMVASTATIN MUSTER 40MG")["wirkstoff"] == "Simvastatin"
    assert wissen.wirkstoff_finden("PANTOPRAZOL MUSTER 20MG")["wirkstoff"] == "Pantoprazol"
    assert wissen.wirkstoff_finden("EFEROX 25 TAB")["einheit"] == "µg"
    assert wissen.wirkstoff_finden("ASS 100 HEXAL")["gruppe"] == "thrombozyten"
    assert wissen.wirkstoff_finden("ASPIRIN 500")["gruppe"] == "analgetikum"
    assert wissen.wirkstoff_finden("NASONEX 50µG NASENSPRAY")["gruppe"] == "nasenspray_kortison"
    assert wissen.wirkstoff_finden("MOMETASON NASENSPRAY 50µG")["gruppe"] == "nasenspray_kortison"
    assert wissen.wirkstoff_finden("ECURAL FETTCREME")["gruppe"] == "haut_kortison"
    assert wissen.wirkstoff_finden("DEXAMETHASON 4MG GALEN")["gruppe"] == "kortison"
    assert wissen.wirkstoff_finden("ORTOTON FORTE 1500MG FTA")["wirkstoff"] == "Methocarbamol"
    assert wissen.wirkstoff_finden("UNBEKANNTES MITTEL") is None
    assert wissen.kapitel("E78.0") == ("IV", "Endokrine, Ernährungs- und Stoffwechselkrankheiten")
    assert wissen.kapitel("I10.90")[0] == "IX"
    assert wissen.kapitel("T78.4")[0] == "XIX" and wissen.kapitel("Z00.0")[0] == "XXI"
    assert wissen.icd_link("I10.90") == "https://gesund.bund.de/icd-code-suche/i10-9"
    assert wissen.icd_link("I10") == "https://gesund.bund.de/icd-code-suche/i10"
    assert wissen.hmv_gruppe("2199990000") == ("21", "Messgeräte für Körperzustände/-funktionen")


def test_schreiben_der_kasse_erkennen():
    assert kommunikation.von_kasse("DAK-Gesundheit\nPostzentrum\n12345 Musterstadt\nSehr geehrter Herr Muster", ["DAK"])
    assert kommunikation.von_kasse("Sehr geehrter Herr Muster,\n...\nFreundliche Grüße\nIhre DAK-Gesundheit", ["DAK"])
    # Arztbrief, der die Kasse nur nennt
    brief = "Praxis Dr. med. Erika Beispiel · Lindenweg 3 · 12345 Musterstadt\nPatient: Max Muster, DAK\nBefund"
    assert not kommunikation.von_kasse(brief, ["DAK"])
    # Vordruck aus der Praxis
    assert not kommunikation.von_kasse(beispiele.AU_TEXT, ["DAK"])
