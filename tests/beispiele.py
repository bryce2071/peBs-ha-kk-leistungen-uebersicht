"""Erfundene Beispieldokumente im Aufbau der echten Unterlagen – Personen, Praxen, Diagnosen, Mittel und Nummern
sind ausgedacht und stammen aus keinem echten Dokument.

Die Leistungsauskunft wird als PDF erzeugt wie das Original: Querformat, Tabellen mit mehrzeiligen Zellen,
jede Zellzeile ein eigenes Textstück, Spalte für Spalte geschrieben, Fortsetzungsseiten ohne Spaltenkopf.
"""

from __future__ import annotations

from io import BytesIO

LANR_HAUSARZT = "123456603"  # Prüfziffer gültig, Fachgruppe 03
LANR_KARDIOLOGIE = "456789928"  # Fachgruppe 28
LANR_AUGEN = "234567705"  # Fachgruppe 05
LANR_ORTHOPAEDIE = "345678810"  # Fachgruppe 10
BSNR = "521234500"

KRANKENHAUS = (("zeitraum", 7.60, "Zeitraum"), ("erbringer", 18.85, "Einrichtung"),
               ("diagnose", 43.92, "Erläuterung und Diagnose"), ("behandlung", 68.99, "Erläuterung und Behandlung"))
ZAHN = (("zeitraum", 7.60, "Zeitraum"), ("erbringer", 18.08, "Leistungserbringer"),
        ("behandlung", 45.15, "Erläuterung und Behandlung"))
AMBULANT = (("zeitraum", 7.60, "Zeitraum"), ("erbringer", 18.08, "Leistungserbringer"),
            ("diagnose", 45.15, "Erläuterung und Diagnose"))
ARZNEI = (("verordnet", 7.60, "verordnet am"), ("verordner", 19.07, "verordnet von"), ("abgabe", 40.24, "Abgabedatum"),
          ("erbringer", 51.71, "Lieferant/Apotheke"), ("arzneimittel", 72.89, "Arzneimittelname"))
HILFSMITTEL = (("verordnet", 7.60, "verordnet am"), ("verordner", 19.07, "verordnet von"),
               ("zeitraum", 40.24, "Leistungsdatum"), ("erbringer", 51.71, "Leistungserbringer"),
               ("leistung", 72.89, "Erbrachte Leistung"))

ARZT_HAUSARZT = ["Dr. med. Erika Beispiel, Lindenweg 3,", f"12345 Musterstadt ({BSNR}, {LANR_HAUSARZT})"]
ARZT_KARDIO = ["Dr. med. Paul Probe, Klinikstr. 18, 12346", f"Beispielburg ({BSNR}, {LANR_KARDIOLOGIE})"]
ARZT_AUGEN = ["Anna Auge, Sehweg 1, 12347 Musterdorf", f"({BSNR}, {LANR_AUGEN})"]
ARZT_ORTHO = ["Bernd Knie, Ruheweg 7,", f"12345 Musterstadt ({BSNR}, {LANR_ORTHOPAEDIE})"]
VERORDNER_HAUSARZT = ["Dr. med. Erika Beispiel,", "Lindenweg 3, 12345 Muster-", f"Stadt, {LANR_HAUSARZT}, {BSNR}"]
VERORDNER_KARDIO = ["Dr. med. Paul Probe,", "Klinikstr. 18, 12346", f"Beispielburg, {LANR_KARDIOLOGIE}, {BSNR}"]
APOTHEKE = ["Linden-Apotheke,", "Hauptstraße 22, 12345 Musterstadt", "(301234567)"]
HYPERTONIE = ["Essentielle (primäre) Hypertonie: Ohne", "Angabe einer hypertensiven Krise (I10.", "90G)"]

SECTIONEN = [
    ("Krankenhaus- und Reha-Leistungen", KRANKENHAUS, [
        {"zeitraum": ["10.03.2019 bis", "14.03.2019"],
         "erbringer": ["Klinikum Musterstadt,", "Spitalweg 1, 12345 Musterstadt", "(261234567)"],
         "diagnose": ["Akute Appendizitis, nicht näher", "bezeichnet (K35.8)", "Essentielle (primäre) Hypertonie:",
                      "Ohne Angabe einer hypertensiven", "Krise (I10.90)"],
         "behandlung": ["Kein Leistungstext vorhanden", "Appendektomie: Laparoskopisch (5-470.", "11)"]},
    ]),
    ("Zahnmedizinische Leistungen", ZAHN, [
        {"zeitraum": ["02.10.2025 bis", "02.10.2025"],
         "erbringer": ["Praxis Zahnfee, Zahnweg 5, 12345", "Musterstadt (001234567)"],
         "behandlung": ["Entfernen harter Zahnbelege, je Sitzung (107), BKC, (1)",
                        "Eingehende Untersuchung zur Feststellung von Zahn-, Mund- und Kieferkrankheiten",
                        "einschließlich Beratung (01), BKC, (1)"]},
        {"zeitraum": ["10.04.2024 bis", "10.04.2024"],
         "erbringer": ["Praxis Zahnfee, Zahnweg 5, 12345", "Musterstadt (001234567)"],
         "behandlung": ["Eingehende Untersuchung zur Feststellung von Zahn-, Mund- und Kieferkrankheiten",
                        "einschließlich Beratung (01), BKC, (1)"]},
        {"zeitraum": ["05.05.2022 bis", "05.05.2022"],
         "erbringer": ["Praxis Zahnfee, Zahnweg 5, 12345", "Musterstadt (001234567)"],
         "behandlung": ["Behandlung überempfindlicher Zähne, für jede Sitzung, BKC, (1.0)"]},
    ]),
    ("Ambulante ärztliche Leistungen", AMBULANT, [
        {"zeitraum": ["01.07.2025 bis", "15.09.2025"], "erbringer": ARZT_HAUSARZT,
         "diagnose": HYPERTONIE + ["Allergische Rhinopathie durch Pollen (J30.", "1G)", "Reine Hypercholesterinämie (E78.0G)"]},
        {"zeitraum": ["12.05.2025 bis", "12.05.2025"], "erbringer": ARZT_KARDIO,
         "diagnose": ["Essentielle (primäre) Hypertonie: Mit Angabe einer hypertensiven Krise (I10.", "91G)"]},
        {"zeitraum": ["02.04.2025 bis", "02.04.2025"], "erbringer": ARZT_AUGEN,
         "diagnose": ["Periphere Netzhautdegeneration (H35.4AB)", "Myopie (H52.1GB)"]},
        {"zeitraum": ["10.01.2024 bis", "20.03.2024"], "erbringer": ARZT_ORTHO,
         "diagnose": ["Kreuzschmerz (M54.5G)", "Sonstige Meniskusschädigungen (M23.39VL)"]},
        {"zeitraum": ["10.10.2023 bis", "20.12.2023"], "erbringer": ARZT_HAUSARZT,
         "diagnose": HYPERTONIE + ["Reine Hypercholesterinämie (E78.0G)"]},
        {"zeitraum": ["10.04.2022 bis", "20.06.2022"], "erbringer": ARZT_HAUSARZT,
         "diagnose": HYPERTONIE + ["Akute Bronchitis, nicht näher bezeichnet (J20.9G)"]},
        {"zeitraum": ["10.01.2021 bis", "20.03.2021"], "erbringer": ARZT_HAUSARZT, "diagnose": HYPERTONIE},
        {"zeitraum": ["10.07.2020 bis", "20.09.2020"], "erbringer": ARZT_HAUSARZT,
         "diagnose": HYPERTONIE + ["Verdacht auf Schlafapnoe (G47.31V)"]},
    ]),
    ("Arzneimittel", ARZNEI, [
        {"verordnet": ["24.02.2026"], "verordner": VERORDNER_HAUSARZT, "abgabe": ["26.02.2026"],
         "erbringer": APOTHEKE, "arzneimittel": ["IBUPROFEN AL 600MG", "(01234567, 1)",
                                                 "RAMIPRIL BEISPIEL 10MG (07654322,", "1)"]},
        {"verordnet": ["01.12.2025"], "verordner": VERORDNER_HAUSARZT, "abgabe": ["02.12.2025"],
         "erbringer": APOTHEKE, "arzneimittel": ["RAMIPRIL BEISPIEL 10MG (07654322,", "1)", "SIMVASTATIN MUSTER 40MG",
                                                 "(11111140, 1)"]},
        {"verordnet": ["01.09.2025"], "verordner": VERORDNER_HAUSARZT, "abgabe": ["01.09.2025"],
         "erbringer": APOTHEKE, "arzneimittel": ["RAMIPRIL BEISPIEL 5MG (07654321,", "2)", "SIMVASTATIN MUSTER 20MG",
                                                 "(11111120, 1)"]},
        {"verordnet": ["01.06.2025"], "verordner": VERORDNER_HAUSARZT, "abgabe": ["03.06.2025"],
         "erbringer": APOTHEKE, "arzneimittel": ["RAMIPRIL BEISPIEL 5MG (07654321,", "2)", "SIMVASTATIN MUSTER 20MG",
                                                 "(11111120, 1)"]},
        {"verordnet": ["03.03.2025"], "verordner": VERORDNER_KARDIO, "abgabe": ["04.03.2025"],
         "erbringer": APOTHEKE, "arzneimittel": ["AMLODIPIN BEISPIEL 5MG (05550005,", "3)", "PANTOPRAZOL MUSTER 20MG",
                                                 "(05550020, 2)"]},
        {"verordnet": ["02.12.2024"], "verordner": VERORDNER_KARDIO, "abgabe": ["02.12.2024"],
         "erbringer": APOTHEKE, "arzneimittel": ["AMLODIPIN BEISPIEL 5MG (05550005,", "3)"]},
        {"verordnet": ["02.09.2024"], "verordner": VERORDNER_KARDIO, "abgabe": ["03.09.2024"],
         "erbringer": APOTHEKE, "arzneimittel": ["AMLODIPIN BEISPIEL 5MG (05550005,", "3)", "AMOXICILLIN AL 1000MG",
                                                 "(02222222, 1)"]},
        {"verordnet": ["03.06.2024"], "verordner": VERORDNER_KARDIO, "abgabe": ["03.06.2024"],
         "erbringer": APOTHEKE, "arzneimittel": ["AMLODIPIN BEISPIEL 5MG (05550005,", "3)"]},
    ]),
    ("Hilfsmittel", HILFSMITTEL, [
        {"verordnet": ["15.08.2025"], "verordner": VERORDNER_KARDIO, "zeitraum": ["27.10.2025 bis", "27.10.2025"],
         "erbringer": ["Sanitätshaus Beispiel GmbH,", "sonstiger Hilfsmittellieferant, Haupt-",
                       "straße 5, 12345 Musterstadt (591234567)"],
         "leistung": ["Kein Leistungstext vorhanden", "(2199990000)"]},
        {"verordnet": ["05.08.2025"], "verordner": VERORDNER_KARDIO, "zeitraum": ["01.08.2025 bis", "01.08.2025"],
         "erbringer": ["Strumpf Versand GmbH", "Medizintechnik, sonstiger", "Hilfsmittellieferant, Weg 1,",
                       "12346 Beispielburg (591234568)"],
         "leistung": ["AB1234567", "00000000000000000001", "(1799991000), 6"]},
    ]),
]


def leistungsauskunft_pdf(stil: str = "spalten", kopf: str = "gleich", titel_einzeln: bool = False) -> bytes:
    """PDF im Aufbau der DAK-Leistungsauskunft.

    stil: „spalten“ (wie das Original, Spalte für Spalte geschrieben), „zeilen“ (Zeile für Zeile in einem
    Textblock), „zellen“ (jede Zelle ein eigener Textblock in Lesereihenfolge, Schrift vor der Position gesetzt –
    so verliert pypdf bei Zellen auf derselben Grundlinie die Position) oder „formulare“ (Spaltenköpfe und jeder
    Datensatz in einem eigenen Form-XObject, wie es manche PDF-Erzeuger tun).
    kopf: „gleich“ (alle Spaltenköpfe auf einer Höhe), „versetzt“ (Beschriftung der ersten Spalte eine halbe
    Zeile tiefer, die übrigen mit einer zweiten Zeile darunter und einem Zusatz rechts daneben) oder „eingerueckt“
    (Beschriftungen acht Punkt rechts vom Anfang der Daten).
    titel_einzeln: die Überschrift „LEISTUNGSAUSKUNFT“ Buchstabe für Buchstabe gesetzt (gesperrt).
    """
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.pdfgen import canvas

    breite, hoehe = landscape(A4)
    puffer = BytesIO()
    c = canvas.Canvas(puffer, pagesize=landscape(A4))
    seiten: list[list[tuple[float, float, str, str | None]]] = []

    def neue_seite() -> list[tuple[float, float, str, str | None]]:
        s = [(17.46, 7.39, "LEISTUNGSAUSKUNFT", None)]
        seiten.append(s)
        return s

    s = neue_seite()
    s += [(x, y, t, None) for x, y, t in (
        (6.77, 15.0, "Name, Vorname: Muster, Max"), (6.77, 18.0, "Geburtsdatum: 01.01.1980"),
        (6.77, 21.0, "Versichertennummer: X123456789"), (6.77, 26.0, "Leistungen im Zeitraum"),
        (25.0, 26.0, "Leistungsbereiche"), (75.0, 26.0, "Datum des Datenabzugs"),
        (6.77, 29.0, "01.01.2016 bis 01.04.2026"), (25.0, 29.0, "Krankenhaus- und Reha-Leistungen, Zahnmedizinische"),
        (75.0, 29.0, "01.04.2026"), (25.0, 31.0, "Leistungen, Ambulante ärztliche Leistungen, Arzneimittel,"),
        (25.0, 33.0, "Hilfsmittel"))]
    s = neue_seite()
    s += [(6.77, 18.54, "Leistungsauskunft der DAK-Gesundheit", None),
          (6.77, 20.93, "In dieser Übersicht finden Sie Daten, die über Ihre Gesundheitskarte abgerechnet wurden.", None)]
    zusatz = {"erbringer": "(Name, Anschrift)", "verordner": "(Name, Nummern)", "diagnose": "(ICD-10-GM)",
              "arzneimittel": "(PZN, Anzahl)", "leistung": "(Hilfsmittelnummer)"}
    gruppe = 0
    for titel, spalten, saetze in SECTIONEN:
        s = neue_seite()
        s.append((6.77, 18.70, titel, None))
        gruppe += 1
        for i, (feld, x, beschriftung) in enumerate(spalten):
            if kopf == "versetzt" and i == 0:
                s.append((x + 0.03, 24.58 + 0.965, beschriftung, f"k{gruppe}"))
                continue
            s.append((x + (1.0 if kopf == "eingerueckt" and i > 0 else 0.03), 24.58, beschriftung, f"k{gruppe}"))
            if kopf == "versetzt" and feld in zusatz:
                s.append((x + 0.03, 24.58 + 1.93, zusatz[feld], f"k{gruppe}"))
        if kopf == "versetzt":
            s.append((92.0, 24.58, "Stand 2026", f"k{gruppe}"))
        y = 28.98 + (0.6 if kopf == "versetzt" else 0.0)
        for satz in saetze:
            n = max(len(satz.get(f, [])) for f, _x, _k in spalten)
            if y + n * 1.93 > 88:
                s = neue_seite()
                y = 18.0
            gruppe += 1
            for feld, x, _k in spalten:
                for i, zeile in enumerate(satz.get(feld, [])):
                    s.append((x, y + i * 1.93, zeile, f"s{gruppe}"))
            y += n * 1.93 + 2.3
    for nr, s in enumerate(seiten, 1):
        s.append((6.77, 92.26, "Leistungsauskunft für Muster, Max; Versichertennummer: X123456789 Datum: 01.04.2026",
                  None))
        s.append((88.93, 92.23, f"Seite {nr}/{len(seiten)}", None))
        if stil == "formulare":
            direkt = [e for e in s if e[3] is None]
            gruppen: dict[str, list[tuple[float, float, str, str | None]]] = {}
            for e in s:
                if e[3] is not None:
                    gruppen.setdefault(e[3], []).append(e)
            _text_schreiben(c, direkt, breite, hoehe, "spalten")
            for name, eintraege in gruppen.items():
                # Formular mit eigenem Ursprung oben links am Datensatz – Inhalte relativ dazu
                ox = min(e[0] for e in eintraege) / 100 * breite
                oy = hoehe - min(e[1] for e in eintraege) / 100 * hoehe
                formname = f"F{nr}_{name}"
                c.beginForm(formname)
                for xp, yp, t, _g in sorted(eintraege, key=lambda e: (e[1], e[0])):
                    to = c.beginText(xp / 100 * breite - ox, hoehe - yp / 100 * hoehe - oy)  # je Zelle ein Textblock
                    to.setFont("Helvetica", 8)
                    to.textOut(t)
                    c.drawText(to)
                c.endForm()
                c.saveState()
                c.translate(ox, oy)
                c.doForm(formname)
                c.restoreState()
        elif stil == "zellen":
            c.setFont("Helvetica", 8)
            for xp, yp, t, _g in sorted(s, key=lambda e: (e[1], e[0])):
                to = c.beginText()
                to.setFont("Helvetica", 8)
                to.setTextOrigin(xp / 100 * breite, hoehe - yp / 100 * hoehe)
                to.textOut(t)
                # „BT /F1 8 Tf … x y Tm (…) Tj ET“ – ohne den Sprung zum Ursprung, den reportlab sonst voranstellt
                c._code.append(to.getCode().replace("BT 1 0 0 1 0 0 Tm ", "BT ", 1))
        else:
            _text_schreiben(c, s, breite, hoehe, stil, titel_einzeln)
        c.showPage()
    c.save()
    return puffer.getvalue()


def _text_schreiben(c, eintraege, breite: float, hoehe: float, stil: str, titel_einzeln: bool = False) -> None:
    reihe = sorted(eintraege, key=(lambda e: (e[1], e[0])) if stil == "zeilen" else (lambda e: (round(e[0]), e[1])))
    to = c.beginText(0, 0)
    to.setFont("Helvetica", 8)
    lx = ly = 0.0
    for xp, yp, t, _g in reihe:
        nx, ny = xp / 100 * breite, hoehe - yp / 100 * hoehe
        if titel_einzeln and t == "LEISTUNGSAUSKUNFT":
            for zeichen in t:  # gesperrt: jeder Buchstabe mit eigener Position
                to.moveCursor(nx - lx, ly - ny)
                to.textOut(zeichen)
                lx, ly = nx, ny
                nx += c.stringWidth(zeichen, "Helvetica", 8) + 0.4
            continue
        to.moveCursor(nx - lx, ly - ny)
        to.textOut(t)
        lx, ly = nx, ny
    c.drawText(to)


PATIENTENQUITTUNG = """Gesetzliche Krankenversicherung
Herrn
Max Muster Versicherten-Nr. X 123 456 789
Musterweg 1 unser Zeichen X 123 456 789-001000
12345 Musterstadt Datum 04.11.2024
Ihre Patientenquittung
für den Leistungszeitraum von 01.01.2019 bis 29.10.2024
Ärztliche ambulante Leistungen Gesamtkosten 1.234,56 Euro
Behandlung Leistungserbringer Leistung Diagnose Betrag
von Dr. med. Erika Beispiel Behandlung und Betreuung eines Patienten mit chronischer Er­ I10.90 G 161,88 €
10.10.2023 hausärztliche Innere Medizin krankung (3-mal) E78.0 G
Lindenweg 3 Zuschlag zur GOP 03220 für die intensive Behandlung
bis 12345 Musterstadt
20.12.2023
am Ärztliche Laborgemeinschaft Muster- Kalium, Natrium UUU 6,25 €
14.04.2024 stadt GOT
Patientenquittung | Muster, Max | X123456789
Seite 3/9
Ärztliche ambulante Leistungen Muster, Max geb. 01.01.1980
Behandlung Leistungserbringer Leistung Diagnose Betrag
von Dr. med. Paul Probe Inanspruchnahme an Samstagen (2-mal) I10.91 G 97,97 €
03.03.2024 Kardiologie
bis
03.03.2024
Zahnärztliche Leistungen Gesamtkosten 210,00 Euro
Behandlung Leistungserbringer Leistung Betrag Eigenanteil
von bis
10.04.2024 10.04.2024 Praxis Zahnfee Praxis Zahnfee Zahnärztliche Leistungen 33,52 € 0,00 €
Arznei- und Verbandmittel Gesamtkosten 999,99 Euro
Datum Verordnet von Abgabestelle Leistung Betrag Zuzahlung
02.09.2024 Dr. med. Paul Probe Linden-Apotheke Max AMLODIPIN BEISPIEL 5MG 19,28 € 10,00 €
Kardiologie AMOXICILLIN AL 1000MG 12,10 € 5,00 €
03.06.2024 Dr. med. Paul Probe nicht bekannt AMLODIPIN BEISPIEL 5MG 31,36 € 0,00 €
Krankenhaus / Stationäre Maßnahmen Gesamtkosten 2.584,14 Euro
Aufnahme Entlassung Leistung (Leistungsart) Leistungserbringer Betrag Eigenanteil
10.03.2019 14.03.2019 Vollstationär Klinikum Muster- 2.584,14 € 50,00 €
stadt
Hilfsmittel
Datum Verordnet von Abgabeda­ Leistungserbringer Leistung Betrag Eigenanteil
tum
30.10.2021 Dr. med. Probe 03.11.2021 Strumpf Versand GmbH Hilfsmittel zur Kompressionstherapie 247,30 € 27,47 €
"""

MEDIKATIONSLISTE = """Medikationsliste Seite 1 von 1
von X123456789 der letzten 12 Monate (Januar 2026 - Januar 2027) Heruntergeladen am 06.01.2027 00:07:48
Verordnungsdatum Dispensierdatum Wirkstoffname Wirkstärke Arzneimittel- Form Dosierangabe/ PZN Verordner Abgebende
bezeichnung Gebrauchsanweisung Apotheke
05.03.2026 06.03.2026 Ramipril Beispiel TAB 1-0-0-0 07654322 AC Dr. med. Erika Linden-Apotheke
10mg Beispiel
10.06.2026 (S) 11.06.2026 Ramipril; 5 mg Ramipril Beispiel 5mg TAB 1-0-1-0 07654321 AC Dr. med. Erika Linden-Apotheke
Beispiel
"""

AU_TEXT = """Arbeitsunfähigkeitsbescheinigung
Krankenkasse bzw. Kostenträger DAK-Gesundheit
Name, Vorname des Versicherten Muster, Max geb. am 01.01.80
Versicherten-Nr. X123456789
X Erstbescheinigung Folgebescheinigung
Arbeitsunfall, Arbeitsunfallfolgen, Berufskrankheit
arbeitsunfähig seit 27.10.2025
voraussichtlich arbeitsunfähig bis einschließlich oder letzter Tag der Arbeitsunfähigkeit 31.10.2025
festgestellt am 27.10.2025
J06.9 G
"""
