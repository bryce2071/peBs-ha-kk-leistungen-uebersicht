"""Nachschlagewissen: Fachrichtungen, ICD-Kapitel, Wirkstoffe, Hilfsmittelgruppen, Regeln mit Quelle und Stand.

Alle Angaben sind allgemein (typisches Anwendungsgebiet eines Wirkstoffs, Bedeutung einer Codenummer). Sie sagen
nichts darüber, warum ein Mittel einer bestimmten Person verordnet wurde.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any
from urllib.parse import quote

STAND_WISSEN = "2026-12-05"

# ---------------------------------------------------------------- Quellen

Q: dict[str, dict[str, str]] = {
    "dak_la": {"titel": "DAK-Gesundheit: Welche Daten stellt die DAK in meine ePA ein? (Leistungsauskunft, 10 Jahre, "
                        "jährliche Aktualisierung)",
               "url": "https://www.dak.de/dak/ihr-anliegen/epa/epa-leistungsauskunft-krankenkasse_93928",
               "stand": "2026-12"},
    "vz_abrechnung": {"titel": "Verbraucherzentrale: Abrechnungsdaten der gesetzlichen Krankenversicherung",
                      "url": "https://www.verbraucherzentrale.de/wissen/gesundheit-pflege/krankenversicherung/"
                             "abrechnungsdaten-der-gesetzlichen-krankenversicherung-was-ist-das-und-was-steht-darin-125509",
                      "stand": "2026"},
    "icd": {"titel": "gesund.bund.de: ICD-Code-Suche (ICD-10-GM, Zusatzkennzeichen G/V/A/Z, Seite R/L/B)",
            "url": "https://gesund.bund.de/icd-code-suche/e", "stand": "2026"},
    "lanr": {"titel": "KBV-Schlüsseltabelle S_BAR2_ARZTNRFACHGRUPPE (Stellen 8–9 der Arztnummer) und "
                      "DKG-Fachgruppencodes",
             "url": "https://applications.kbv.de/pdf/S_BAR2_ARZTNRFACHGRUPPE_V1.03.pdf", "stand": "2022-03"},
    "hmv": {"titel": "GKV-Spitzenverband: Hilfsmittelverzeichnis, Produktgruppen",
            "url": "https://www.gkv-spitzenverband.de/krankenversicherung/hilfsmittel/hilfsmittelverzeichnis/"
                   "fortschreibungen_der_produktgruppen/fortschreibungen_der_produktgruppen.jsp",
            "stand": "2025-01"},
    "bonus": {"titel": "Verbraucherzentrale: Mehr Zuschuss beim Zahnersatz (60 %, mit Bonusheft 70 % / 75 %)",
              "url": "https://www.verbraucherzentrale.de/wissen/gesundheit-pflege/krankenversicherung/"
                     "mehr-zuschuss-beim-zahnersatz-50645",
              "stand": "2026-01-26"},
    "bstabg": {"titel": "Bundesregierung: Finanzreform der GKV beschlossen (ab 2027 Festzuschüsse Zahnersatz "
                        "10 Prozentpunkte niedriger, Zuzahlungen +50 %)",
               "url": "https://www.bundesregierung.de/breg-de/aktuelles/gesundheitsreform-kabinett-2425916",
               "stand": "2026-07-10"},
    "zuzahlung": {"titel": "§ 61 und § 62 SGB V (Zuzahlungen, Belastungsgrenze 2 %, chronisch Kranke 1 %)",
                  "url": "https://www.gesetze-im-internet.de/sgb_5/__62.html", "stand": "2026"},
    "zz_freibetraege": {"titel": "Finanztip: Zuzahlungsbefreiung – Freibeträge für Ehepartner und Kinder 2021 bis "
                                 "2026 (15 % der Bezugsgröße, Kinderfreibetrag nach § 32 Abs. 6 EStG)",
                        "url": "https://www.finanztip.de/gkv/zuzahlungsbefreiung/", "stand": "2026-04-22"},
    "zz_2027": {"titel": "Zuzahlungen 2027: Bezugsgröße 49.560 €, Freibetrag Ehepartner 7.434 €, weitere Angehörige "
                         "4.956 €, Zuzahlungen +50 %",
                "url": "https://www.buerger-geld.org/finanzen/zuzahlungen/", "stand": "2026-12-08"},
    "zz_kind_2027": {"titel": "Deutscher Bundestag: Jahressteuergesetz 2026 – Kinderfreibetrag 2027 7.128 € "
                              "(mit Betreuungsfreibetrag 2.928 € = 10.056 € je Kind; Bundesrat ausstehend)",
                     "url": "https://www.bundestag.de/dokumente/textarchiv/2026/kw46-de-jahressteuergesetz-1232588",
                     "stand": "2026-11-12"},
    "zz_regeln_2027": {"titel": "Techniker Krankenkasse: Gesundheitsreform – Zuzahlungsbeträge ab 2027 (+50 %)",
                       "url": "https://www.tk.de/techniker/versicherung/tk-leistungen/"
                              "gesundheitsreform-2026-2027-zusammenfassung-2221204",
                       "stand": "2026-12"},
    "zz_anrechenbar": {"titel": "Techniker Krankenkasse: Welche Zuzahlungen werden angerechnet? (nicht: Zahnersatz, "
                                "Mehrkosten über dem Festbetrag, private Leistungen)",
                       "url": "https://www.tk.de/techniker/versicherung/tk-leistungen/weitere-leistungen/"
                              "zuzahlung-und-erstattung/anrechenbare-zuzahlungen-zuzahlungsbefreiung-2002452",
                       "stand": "2026"},
    "zz_chroniker": {"titel": "Bundesgesundheitsministerium: Belastungsgrenze – 1 % gilt bei schwerwiegend chronisch "
                              "Kranken für den gesamten Familienhaushalt",
                     "url": "https://www.bundesgesundheitsministerium.de/service/begriffe-von-a-z/b/"
                            "belastungsgrenze.html",
                     "stand": "2026-04-13"},
    "zz_verbraucher": {"titel": "Verbraucherzentrale: Zuzahlungen – die Regeln für eine Befreiung (Angehörige, "
                                "Kinder bis zum Jahr, in dem sie 18 werden, Unterlagen)",
                       "url": "https://www.verbraucherzentrale.de/wissen/gesundheit-pflege/krankenversicherung/"
                              "zuzahlungen-die-regeln-fuer-eine-befreiung-11108",
                       "stand": "2025-12-17"},
    "zz_verjaehrung": {"titel": "§ 45 SGB I: Ansprüche verjähren vier Jahre nach Ende des Kalenderjahres; ein "
                                "schriftlicher Antrag hemmt die Verjährung",
                       "url": "https://www.gesetze-im-internet.de/sgb_1/__45.html", "stand": "2026"},
    "zz_vorauszahlung": {"titel": "DAK-Gesundheit: Zuzahlungsbefreiung im Voraus (für das kommende Jahr vom 15.09. "
                                  "bis 31.12. möglich)",
                         "url": "https://www.dak.de/dak/ihr-anliegen/zuzahlungsbefreiung/"
                                "zuzahlungsbefreiung-im-voraus_20510",
                         "stand": "2026-12"},
    "efzg": {"titel": "§ 3 Entgeltfortzahlungsgesetz (bis zu 6 Wochen je Krankheit; dieselbe Krankheit: neuer "
                      "Anspruch nach 6 Monaten ohne AU oder 12 Monate nach Beginn der ersten AU); Krankengeld bis zu "
                      "78 Wochen in 3 Jahren (§ 48 SGB V)",
             "url": "https://www.gesetze-im-internet.de/entgfg/__3.html", "stand": "2026"},
}


def quelle(schluessel: str) -> dict[str, str]:
    return {"schluessel": schluessel, **Q.get(schluessel, {"titel": schluessel, "url": "", "stand": ""})}


# ---------------------------------------------------------------- Leistungsbereiche

BEREICHE: dict[str, dict[str, str]] = {
    "ambulant": {"name": "Ambulante ärztliche Leistungen", "kurz": "Arzt", "icon": "mdi:stethoscope"},
    "zahn": {"name": "Zahnmedizinische Leistungen", "kurz": "Zahnarzt", "icon": "mdi:tooth-outline"},
    "krankenhaus": {"name": "Krankenhaus- und Reha-Leistungen", "kurz": "Krankenhaus", "icon": "mdi:hospital-building"},
    "arznei": {"name": "Arzneimittel", "kurz": "Rezept", "icon": "mdi:pill"},
    "hilfsmittel": {"name": "Hilfsmittel", "kurz": "Hilfsmittel", "icon": "mdi:medical-bag"},
    "heilmittel": {"name": "Heilmittel", "kurz": "Heilmittel", "icon": "mdi:human-handsup"},
    "sonstige": {"name": "Sonstige Leistungen", "kurz": "Sonstiges", "icon": "mdi:dots-horizontal-circle-outline"},
}
BEREICH_REIHE = ["ambulant", "zahn", "krankenhaus", "arznei", "hilfsmittel", "heilmittel", "sonstige"]

SICHERHEIT = {"G": "gesichert", "V": "Verdacht", "A": "ausgeschlossen", "Z": "Zustand nach"}
SEITE = {"R": "rechts", "L": "links", "B": "beidseits"}

# ---------------------------------------------------------------- ICD-10-GM

ICD_KAPITEL: list[tuple[str, str, str, str]] = [
    ("I", "A00", "B99", "Bestimmte infektiöse und parasitäre Krankheiten"),
    ("II", "C00", "D48", "Neubildungen"),
    ("III", "D50", "D90", "Krankheiten des Blutes und des Immunsystems"),
    ("IV", "E00", "E90", "Endokrine, Ernährungs- und Stoffwechselkrankheiten"),
    ("V", "F00", "F99", "Psychische und Verhaltensstörungen"),
    ("VI", "G00", "G99", "Krankheiten des Nervensystems"),
    ("VII", "H00", "H59", "Krankheiten des Auges"),
    ("VIII", "H60", "H95", "Krankheiten des Ohres"),
    ("IX", "I00", "I99", "Krankheiten des Kreislaufsystems"),
    ("X", "J00", "J99", "Krankheiten des Atmungssystems"),
    ("XI", "K00", "K93", "Krankheiten des Verdauungssystems"),
    ("XII", "L00", "L99", "Krankheiten der Haut"),
    ("XIII", "M00", "M99", "Krankheiten des Muskel-Skelett-Systems"),
    ("XIV", "N00", "N99", "Krankheiten des Urogenitalsystems"),
    ("XV", "O00", "O99", "Schwangerschaft, Geburt und Wochenbett"),
    ("XVI", "P00", "P96", "Zustände mit Ursprung in der Perinatalperiode"),
    ("XVII", "Q00", "Q99", "Angeborene Fehlbildungen"),
    ("XVIII", "R00", "R99", "Symptome und abnorme Befunde"),
    ("XIX", "S00", "T98", "Verletzungen und Vergiftungen"),
    ("XX", "V01", "Y84", "Äußere Ursachen"),
    ("XXI", "Z00", "Z99", "Faktoren, die zur Inanspruchnahme führen (z. B. Vorsorge, Impfung)"),
    ("XXII", "U00", "U99", "Schlüsselnummern für besondere Zwecke"),
]


def kapitel(icd: str) -> tuple[str, str]:
    """ICD-Kapitel (römische Nummer, Name) zu einem Code wie „E10.90“."""
    k = (icd or "").upper()[:3]
    if len(k) < 3:
        return ("?", "Unbekannt")
    for nr, von, bis, name in ICD_KAPITEL:
        if von <= k <= bis:
            return (nr, name)
    return ("?", "Unbekannt")


def icd_link(icd: str) -> str:
    """Link zur Erklärung auf gesund.bund.de (Seiten gibt es für drei- und vierstellige Codes)."""
    c = (icd or "").upper().replace("!", "").replace("*", "")
    if not re.fullmatch(r"[A-Z]\d{2}(\.\d{1,2})?", c):
        return ""
    teile = c.split(".")
    pfad = teile[0].lower() if len(teile) == 1 else f"{teile[0].lower()}-{teile[1][:1]}"
    return f"https://gesund.bund.de/icd-code-suche/{pfad}"


def suche_link(text: str) -> str:
    return "https://www.google.com/search?q=" + quote(text)


# ---------------------------------------------------------------- Fachrichtungen (Stellen 8–9 der LANR)

FACHGRUPPEN: dict[str, str] = {
    "01": "Allgemeinmedizin (Hausarzt)", "02": "Praktischer Arzt (Hausarzt)", "03": "Innere Medizin (Hausarzt)",
    "04": "Anästhesiologie", "05": "Augenheilkunde", "06": "Chirurgie", "07": "Gefäßchirurgie",
    "08": "Viszeralchirurgie", "09": "Kinderchirurgie", "10": "Orthopädie und Unfallchirurgie",
    "11": "Unfallchirurgie", "12": "Chirurgie", "13": "Plastische Chirurgie", "14": "Chirurgie",
    "15": "Frauenheilkunde und Geburtshilfe", "16": "Gynäkologische Endokrinologie und Reproduktionsmedizin",
    "17": "Gynäkologische Onkologie", "18": "Spezielle Geburtshilfe und Perinatalmedizin",
    "19": "Hals-Nasen-Ohrenheilkunde", "20": "Phoniatrie und Pädaudiologie", "21": "Haut- und Geschlechtskrankheiten",
    "22": "Humangenetik", "23": "Innere Medizin (fachärztlich)", "24": "Angiologie",
    "25": "Endokrinologie und Diabetologie", "26": "Gastroenterologie", "27": "Hämatologie und Onkologie",
    "28": "Kardiologie", "29": "Nephrologie", "30": "Pneumologie", "31": "Rheumatologie", "32": "Geriatrie",
    "33": "Infektiologie", "34": "Kinder- und Jugendmedizin (Hausarzt)", "35": "Kinder-Hämatologie und -Onkologie",
    "36": "Kinder-Kardiologie", "37": "Neonatologie", "38": "Neuropädiatrie", "39": "Kinder-Pneumologie",
    "40": "Kinder- und Jugendmedizin (Facharzt)", "41": "Kinder-Hämatologie und -Onkologie",
    "42": "Kinder-Kardiologie", "43": "Neonatologie", "44": "Neuropädiatrie", "45": "Kinder-Pneumologie",
    "46": "Kinder- und Jugendmedizin", "47": "Kinder- und Jugendpsychiatrie und -psychotherapie",
    "48": "Laboratoriumsmedizin", "49": "Mikrobiologie, Virologie und Infektionsepidemiologie",
    "50": "Mund-Kiefer-Gesichtschirurgie", "51": "Nervenheilkunde", "52": "Neurochirurgie", "53": "Neurologie",
    "54": "Nuklearmedizin", "55": "Neuropathologie", "56": "Pathologie",
    "57": "Physikalische und Rehabilitative Medizin", "58": "Psychiatrie und Psychotherapie",
    "59": "Forensische Psychiatrie", "60": "Psychosomatische Medizin und Psychotherapie",
    "61": "Psychotherapeutisch tätige Ärztin/tätiger Arzt", "62": "Radiologie", "63": "Kinderradiologie",
    "64": "Neuroradiologie", "65": "Strahlentherapie", "66": "Transfusionsmedizin", "67": "Urologie",
    "68": "Psychologische Psychotherapie", "69": "Kinder- und Jugendlichenpsychotherapie",
    "85": "Ärztin/Arzt in Weiterbildung", "87": "Ärztin/Arzt ohne Facharztbezeichnung",
    "91": "Zahnmedizin", "99": "Sonstige Fachgruppe",
}


def lanr_gueltig(nr: str) -> bool:
    """Prüfziffer der lebenslangen Arztnummer (Stelle 7 aus den Stellen 1–6, Gewichte 4 und 9)."""
    if not re.fullmatch(r"\d{9}", nr or "") or nr in ("999999900", "000000000") or len(set(nr[:6])) == 1:
        return False
    summe = sum(int(z) * (4 if i % 2 == 0 else 9) for i, z in enumerate(nr[:6]))
    return (10 - summe % 10) % 10 == int(nr[6])


def fachgruppe(lanr: str | None) -> tuple[str, str] | None:
    """(Code, Name) der Fachrichtung aus einer gültigen Arztnummer."""
    if not lanr or not lanr_gueltig(lanr):
        return None
    code = lanr[7:9]
    if code in FACHGRUPPEN:
        return code, FACHGRUPPEN[code]
    if 70 <= int(code) <= 98:
        return code, "Fachgruppe (regional vergeben)"
    return code, f"Fachgruppe {code}"


HAUSARZT_GRUPPEN = {"01", "02", "03", "34"}

# ---------------------------------------------------------------- Hilfsmittelverzeichnis (Produktgruppen)

HMV_GRUPPEN: dict[str, str] = {
    "01": "Absauggeräte", "02": "Adaptionshilfen", "03": "Applikationshilfen", "04": "Badehilfen",
    "05": "Bandagen", "06": "Bestrahlungsgeräte", "07": "Blindenhilfsmittel", "08": "Einlagen",
    "09": "Elektrostimulationsgeräte", "10": "Gehhilfen", "11": "Hilfsmittel gegen Dekubitus",
    "12": "Hilfsmittel bei Tracheostoma und Laryngektomie", "13": "Hörhilfen",
    "14": "Inhalations- und Atemtherapiegeräte", "15": "Inkontinenzhilfen", "16": "Kommunikationshilfen",
    "17": "Hilfsmittel zur Kompressionstherapie", "18": "Kranken- und Behindertenfahrzeuge",
    "19": "Krankenpflegeartikel", "20": "Lagerungshilfen", "21": "Messgeräte für Körperzustände/-funktionen",
    "22": "Mobilitätshilfen", "23": "Orthesen/Schienen", "24": "Beinprothesen", "25": "Sehhilfen",
    "26": "Sitzhilfen", "27": "Sprechhilfen", "28": "Stehhilfen", "29": "Stomaartikel",
    "30": "Hilfsmittel zum Glukosemanagement", "31": "Schuhe", "32": "Therapeutische Bewegungsgeräte",
    "33": "Toilettenhilfen", "34": "Haarersatz", "35": "Epithesen", "36": "Augenprothesen", "37": "Brustprothesen",
    "38": "Armprothesen", "50": "Pflegehilfsmittel zur Erleichterung der Pflege",
    "51": "Pflegehilfsmittel zur Körperpflege/Hygiene", "52": "Pflegehilfsmittel zur selbständigeren Lebensführung",
    "53": "Pflegehilfsmittel zur Linderung von Beschwerden", "54": "Zum Verbrauch bestimmte Pflegehilfsmittel",
    "98": "Sonstige Pflegehilfsmittel", "99": "Verschiedenes",
}


def hmv_gruppe(code: str | None) -> tuple[str, str] | None:
    c = re.sub(r"\D", "", code or "")
    if len(c) < 2:
        return None
    return c[:2], HMV_GRUPPEN.get(c[:2], f"Produktgruppe {c[:2]}")


# ---------------------------------------------------------------- OPS (Prozeduren im Krankenhaus)

OPS_KAPITEL = {"1": "Diagnostische Maßnahmen", "3": "Bildgebende Diagnostik", "5": "Operationen",
               "6": "Medikamente", "8": "Nichtoperative therapeutische Maßnahmen", "9": "Ergänzende Maßnahmen"}


def ops_kapitel(code: str | None) -> str:
    return OPS_KAPITEL.get((code or "")[:1], "")


# Zahnärztliche Kontrolluntersuchung (zählt fürs Bonusheft): BEMA 01, bei Kindern FU
BEMA_KONTROLLE = re.compile(r"^(01|01k|FU\d?\w*)$", re.IGNORECASE)

# ---------------------------------------------------------------- ATC-Hauptgruppen

ATC_GRUPPEN = {
    "A": "Verdauung und Stoffwechsel", "B": "Blut und blutbildende Organe", "C": "Herz und Kreislauf",
    "D": "Haut", "G": "Urogenitalsystem und Sexualhormone", "H": "Hormone (ohne Sexualhormone und Insuline)",
    "J": "Antiinfektiva (z. B. Antibiotika, Impfstoffe)", "L": "Krebs- und Immuntherapie",
    "M": "Muskeln und Skelett", "N": "Nervensystem", "P": "Antiparasitäre Mittel", "R": "Atemwege",
    "S": "Sinnesorgane (Auge, Ohr)", "V": "Verschiedenes", "-": "Medizinprodukte und Bedarf",
}

# ---------------------------------------------------------------- Wirkstoffgruppen und Wirkstoffe
# Gruppe: (Name, typisches Anwendungsgebiet, typische ICD-Anfänge, meist Dauermedikation)

GRUPPEN: dict[str, tuple[str, str, tuple[str, ...], bool]] = {
    "nsar": ("Schmerz- und Entzündungshemmer (NSAR)",
             "Schmerzen, Fieber und Entzündungen (z. B. Gelenk-, Rücken-, Kopf- oder Zahnschmerzen)",
             ("M", "R52", "R50", "G43", "G44", "K08", "S"), False),
    "analgetikum": ("Schmerz- und Fiebermittel", "Schmerzen und Fieber", ("R52", "R50", "M", "G43", "G44"), False),
    "metamizol": ("Schmerzmittel (Metamizol)", "starke oder krampfartige Schmerzen, hohes Fieber",
                  ("R52", "R50", "M", "N20", "K80", "R10"), False),
    "opioid": ("Opioid-Schmerzmittel", "starke Schmerzen", ("R52", "M", "G89", "C"), False),
    "neuropathisch": ("Mittel gegen Nervenschmerzen", "Nervenschmerzen, Epilepsie, teils Angststörungen",
                      ("G40", "G50", "G62", "G63", "M54", "M79", "F41", "E10.4", "E11.4"), True),
    "muskelrelaxans": ("Muskelentspannungsmittel", "schmerzhafte Muskelverspannungen (z. B. Rücken)",
                       ("M54", "M62", "M53", "M79", "M51"), False),
    "migraene": ("Migränemittel (Triptan)", "Migräneanfälle", ("G43", "G44"), False),
    "migraene_prophylaxe": ("Migräne-Vorbeugung (Antikörper)", "Vorbeugung häufiger Migräne", ("G43",), True),
    "insulin_kurz": ("Insulin (kurzwirksam)", "Diabetes mellitus – Mahlzeiten- und Korrekturinsulin",
                     ("E10", "E11", "E13", "E14", "O24"), True),
    "insulin_lang": ("Insulin (langwirksam)", "Diabetes mellitus – Grundbedarf (Basalinsulin)",
                     ("E10", "E11", "E13", "E14", "O24"), True),
    "insulin_misch": ("Mischinsulin", "Diabetes mellitus", ("E10", "E11", "E13", "E14"), True),
    "antidiabetikum": ("Blutzuckersenker", "Diabetes mellitus Typ 2, teils Übergewicht",
                       ("E11", "E13", "E14", "E66"), True),
    "diabetes_bedarf": ("Diabetes-Bedarf (Messen, Spritzen, Sensoren)",
                        "Blutzuckermessung und Insulingabe bei Diabetes", ("E10", "E11", "E13", "E14"), True),
    "glukagon": ("Notfallmittel bei Unterzuckerung", "schwere Unterzuckerung bei Diabetes",
                 ("E10", "E11", "E16"), False),
    "schilddruese": ("Schilddrüsenhormon", "Schilddrüsenunterfunktion, Kropf, nach Schilddrüsen-OP",
                     ("E03", "E01", "E02", "E04", "E06", "E89"), True),
    "thyreostatikum": ("Mittel gegen Schilddrüsenüberfunktion", "Schilddrüsenüberfunktion", ("E05",), True),
    "jod": ("Jod", "Jodmangel, Kropf-Vorbeugung", ("E01", "E04"), True),
    "statin": ("Cholesterinsenker", "erhöhte Blutfette, Schutz von Herz und Gefäßen",
               ("E78", "I25", "I63", "I70"), True),
    "blutdruck": ("Blutdrucksenker", "Bluthochdruck, Herzschwäche, Herz- und Nierenschutz",
                  ("I10", "I11", "I12", "I13", "I15", "I50", "I25", "N18", "E10.2", "E11.2"), True),
    "betablocker": ("Betablocker", "Bluthochdruck, Herzrhythmusstörungen, Herzschwäche, KHK, Migräne-Vorbeugung",
                    ("I10", "I11", "I20", "I25", "I47", "I48", "I49", "I50", "G43"), True),
    "diuretikum": ("Entwässerungsmittel", "Bluthochdruck, Wassereinlagerungen, Herzschwäche",
                   ("I10", "I50", "R60", "N18"), True),
    "gerinnung": ("Blutverdünner (Gerinnungshemmer)",
                  "Vorbeugung von Blutgerinnseln (z. B. bei Vorhofflimmern, Thrombose, Embolie)",
                  ("I48", "I26", "I80", "I82", "I63", "Z95", "Z92"), True),
    "thrombozyten": ("Thrombozytenhemmer", "Schutz vor Herzinfarkt und Schlaganfall (z. B. nach Stent)",
                     ("I20", "I21", "I25", "I63", "I65", "I70", "Z95"), True),
    "herz": ("Herzmittel", "Herzschwäche, Herzrhythmusstörungen, Angina pectoris",
             ("I20", "I25", "I48", "I49", "I50"), True),
    "ppi": ("Magenschutz (Säureblocker)", "Sodbrennen, Magenschleimhautentzündung, Magenschutz",
            ("K21", "K25", "K26", "K29", "K30", "R12"), True),
    "antidepressivum": ("Antidepressivum",
                        "Depression, Angst- und Zwangsstörungen, teils Schlafstörungen oder chronische Schmerzen",
                        ("F32", "F33", "F34", "F41", "F42", "F43", "G47"), True),
    "stimmung": ("Stimmungsstabilisierer", "bipolare Störung, Vorbeugung depressiver Phasen",
                 ("F31", "F33", "F32"), True),
    "adhs": ("ADHS-Medikament", "Aufmerksamkeitsdefizit-/Hyperaktivitätsstörung (ADHS)", ("F90", "F98"), True),
    "schlafmittel": ("Schlafmittel", "Schlafstörungen (meist kurzzeitig)", ("G47", "F51"), False),
    "benzodiazepin": ("Beruhigungsmittel (Benzodiazepin)",
                      "akute Angst- und Unruhezustände, Schlafstörungen, Krampfanfälle",
                      ("F41", "F43", "G47", "F51", "G40"), False),
    "beruhigung": ("Beruhigungsmittel", "Unruhe, Angst, teils Juckreiz", ("F41", "F43", "L29"), False),
    "neuroleptikum": ("Antipsychotikum (Neuroleptikum)",
                      "Psychosen, bipolare Störung, teils Unruhe- und Schlafstörungen",
                      ("F20", "F25", "F31", "F32", "F33", "F43", "F51", "G47"), True),
    "antiepileptikum": ("Antiepileptikum", "Epilepsie, Nervenschmerzen, bipolare Störung, Migräne-Vorbeugung",
                        ("G40", "G41", "F31", "G43", "G50", "M79"), True),
    "parkinson": ("Parkinson-Mittel", "Parkinson, Restless-Legs-Syndrom", ("G20", "G21", "G25"), True),
    "demenz": ("Antidementivum", "Demenz", ("F00", "F01", "F03", "G30"), True),
    "ms": ("MS-Therapie", "Multiple Sklerose", ("G35",), True),
    "sucht": ("Suchtbehandlung", "Raucherentwöhnung, Alkohol- oder Opioidabhängigkeit", ("F10", "F11", "F17"), True),
    "antihistaminikum": ("Antiallergikum (Antihistaminikum)",
                         "Heuschnupfen, Nesselsucht, allergische Reaktionen, Juckreiz",
                         ("J30", "L50", "T78", "L20", "L29", "H10"), False),
    "nasenspray_kortison": ("Kortison-Nasenspray", "Heuschnupfen, chronische Nasennebenhöhlenentzündung, Polypen",
                            ("J30", "J31", "J32", "J33"), False),
    "nasenspray": ("Abschwellendes Nasenspray", "Schnupfen, verstopfte Nase", ("J00", "J01", "J30"), False),
    "asthma": ("Asthma-/COPD-Mittel", "Asthma bronchiale, COPD (Atemwege erweitern, Entzündung hemmen)",
               ("J45", "J44", "J46", "J98", "J40", "J20"), True),
    "husten": ("Husten- und Schleimlöser", "Husten, verschleimte Atemwege", ("J06", "J20", "J40", "R05", "J44"),
               False),
    "antibiotikum": ("Antibiotikum", "bakterielle Infektionen (z. B. Atemwege, Harnwege, Haut, Zähne)",
                     ("J01", "J02", "J03", "J04", "J06", "J15", "J18", "J20", "J32", "N30", "N39", "N10", "L02",
                      "L03", "K04", "K05", "H66", "A46", "A69"), False),
    "virostatikum": ("Virostatikum", "Virusinfektionen (z. B. Herpes, Gürtelrose, Grippe, COVID-19)",
                     ("B00", "B01", "B02", "J10", "J11", "U07", "A60"), False),
    "antimykotikum": ("Pilzmittel", "Pilzinfektionen (Haut, Nägel, Schleimhaut)", ("B35", "B36", "B37"), False),
    "wurm": ("Mittel gegen Würmer und Krätze", "Wurmbefall, Krätze, Läuse", ("B76", "B77", "B80", "B85", "B86"),
             False),
    "kortison": ("Kortison (Tabletten/Spritze)",
                 "Entzündungen und Allergien, Asthma-/COPD-Schübe, Rheuma, Hauterkrankungen",
                 ("J45", "J44", "M05", "M06", "M35", "L", "T78", "J30", "M54", "M75"), False),
    "gicht": ("Gichtmittel", "Gicht, erhöhte Harnsäure", ("M10", "E79"), True),
    "osteoporose": ("Knochenschutz (Osteoporose)", "Osteoporose", ("M80", "M81"), True),
    "vitamin_d": ("Vitamin D/Calcium", "Vitamin-D-Mangel, Knochenschutz", ("E55", "M80", "M81", "E83"), True),
    "eisen": ("Eisenpräparat", "Eisenmangel, Blutarmut", ("D50", "D64", "E61"), False),
    "vitamin_b": ("Vitamin B12/Folsäure", "Vitamin-B12- oder Folsäuremangel, Blutarmut", ("D51", "D52", "E53"),
                  False),
    "blutbildung": ("Blutbildung (Erythropoetin)", "Blutarmut, z. B. bei Nierenschwäche", ("D63", "N18", "D64"),
                    True),
    "mineral": ("Mineralstoff (Kalium/Magnesium)", "Kalium- oder Magnesiummangel, Muskelkrämpfe",
                ("E87", "E83", "R25"), False),
    "prostata_blase": ("Prostata-/Blasenmittel", "gutartige Prostatavergrößerung, Reizblase, Inkontinenz",
                       ("N40", "N32", "N39", "R32", "R35", "R39"), True),
    "potenz": ("Mittel bei Erektionsstörungen", "Erektionsstörungen", ("N48", "F52"), False),
    "hormone": ("Hormonpräparat", "Verhütung, Wechseljahresbeschwerden, Endometriose, Hormonmangel",
                ("Z30", "N95", "N80", "E28", "E29", "E23", "E34"), True),
    "haut_kortison": ("Kortison für die Haut", "Ekzeme, Schuppenflechte, entzündliche Hauterkrankungen",
                      ("L20", "L21", "L23", "L24", "L25", "L28", "L30", "L40"), False),
    "haut": ("Hautmittel", "Hauterkrankungen (z. B. Ekzeme, Schuppenflechte, Infektionen, Wunden)",
             ("L", "B35", "B36"), False),
    "akne": ("Aknemittel", "Akne, Rosazea", ("L70", "L71"), False),
    "glaukom": ("Augentropfen gegen grünen Star", "Grüner Star (Glaukom), erhöhter Augendruck", ("H40", "H42"),
                True),
    "auge": ("Augenmittel", "Augenentzündungen, Bindehautentzündung, trockenes Auge, Allergie am Auge",
             ("H10", "H16", "H04", "H20", "H01"), False),
    "makula": ("Injektion ins Auge (VEGF-Hemmer)",
               "feuchte Makuladegeneration, diabetisches Makulaödem, Venenverschluss",
               ("H35", "H36", "H34", "E10.3", "E11.3"), False),
    "ohr": ("Ohrentropfen", "Ohrenentzündung", ("H60", "H65", "H66"), False),
    "uebelkeit": ("Mittel gegen Übelkeit", "Übelkeit und Erbrechen", ("R11", "K30", "A08", "A09", "T75"), False),
    "abfuehr": ("Abführmittel", "Verstopfung, Darmentleerung vor Untersuchungen", ("K59", "Z01"), False),
    "durchfall": ("Mittel gegen Durchfall", "Durchfall", ("A09", "K52", "K58", "K59"), False),
    "spasmolytikum": ("Krampflöser (Magen-Darm)", "krampfartige Bauchschmerzen", ("R10", "K58", "N20", "K80"),
                      False),
    "ced": ("Mittel bei chronisch-entzündlichen Darmerkrankungen", "Morbus Crohn, Colitis ulcerosa",
            ("K50", "K51"), True),
    "galle": ("Gallen- und Lebermittel", "Gallensteine, bestimmte Lebererkrankungen", ("K80", "K74", "K83"), True),
    "verdauung": ("Verdauungsenzyme", "Bauchspeicheldrüsenschwäche", ("K86", "E84"), True),
    "immunsuppressivum": ("Immunsuppressivum/Biologikum",
                          "Autoimmunerkrankungen (z. B. Rheuma, Schuppenflechte, Morbus Crohn, Neurodermitis, Asthma)",
                          ("M05", "M06", "M07", "M45", "L40", "K50", "K51", "L20", "J45", "M32"), True),
    "rheuma_basis": ("Rheuma-Basismittel", "rheumatoide Arthritis, Lupus und andere Rheumaformen",
                     ("M05", "M06", "M32", "M35", "L40"), True),
    "onko": ("Krebs- oder Hormontherapie bei Krebs", "Krebserkrankungen (z. B. Brust- oder Prostatakrebs)",
             ("C", "D0"), True),
    "hiv": ("HIV-Therapie/-Prophylaxe", "HIV-Infektion oder Vorbeugung", ("B20", "B21", "B22", "B23", "B24", "Z21"),
            True),
    "hepatitis": ("Hepatitis-Therapie", "chronische Hepatitis B oder C", ("B16", "B17", "B18"), True),
    "impfung": ("Impfung", "Schutzimpfung", ("Z23", "Z24", "Z25", "Z26", "Z27"), False),
    "notfall_allergie": ("Adrenalin-Notfallspritze", "schwere allergische Reaktion (Anaphylaxie)",
                         ("T78", "T63", "Z88"), False),
    "lokalanaesthetikum": ("Betäubungsmittel (örtlich)", "örtliche Betäubung, Schmerzen", ("R52", "M"), False),
    "verband": ("Verband- und Wundversorgung", "Wundversorgung", ("S", "T", "L89", "L97"), False),
}

# (Muster, Wirkstoff, ATC, Gruppe, Einheit ohne Angabe, nur wenn eines dieser Wörter vorkommt)
_W: list[tuple[tuple[str, ...], str, str, str, str, tuple[str, ...]]] = []


def _w(muster: tuple[str, ...] | str, wirkstoff: str, atc: str, gruppe: str, einheit: str = "mg",
       nur_wenn: tuple[str, ...] = ()) -> None:
    _W.append(((muster,) if isinstance(muster, str) else muster, wirkstoff, atc, gruppe, einheit, nur_wenn))


# Schmerz, Entzündung, Muskeln, Migräne
_w(("ibuprofen", "ibuflam", "nurofen", "dolormin", "aktren", "ibutop", "ibubeta", "ibu-ratiopharm", "ibuhexal",
    "ibu lysin", "ibu"), "Ibuprofen", "M01AE01", "nsar")
_w(("diclofenac", "voltaren", "diclac", "diclo"), "Diclofenac", "M01AB05", "nsar")
_w(("naproxen", "aleve"), "Naproxen", "M01AE02", "nsar")
_w(("etoricoxib", "arcoxia"), "Etoricoxib", "M01AH05", "nsar")
_w(("celecoxib", "celebrex"), "Celecoxib", "M01AH01", "nsar")
_w(("dexketoprofen", "sympal"), "Dexketoprofen", "M01AE17", "nsar")
_w(("ass 100", "ass 75", "ass 50", "aspirin protect", "ass protect", "herz ass", "ass-ratiopharm 100"),
   "Acetylsalicylsäure (niedrig dosiert)", "B01AC06", "thrombozyten")
_w(("aspirin", "acetylsalicylsäure", "ass"), "Acetylsalicylsäure", "N02BA01", "analgetikum")
_w(("paracetamol", "ben-u-ron", "benuron"), "Paracetamol", "N02BE01", "analgetikum")
_w(("novaminsulfon", "metamizol", "novalgin", "berlosin", "analgin"), "Metamizol", "N02BB02", "metamizol")
_w(("tramadol", "tramal", "tramadolor"), "Tramadol", "N02AX02", "opioid")
_w(("tilidin", "valoron"), "Tilidin/Naloxon", "N02AX51", "opioid")
_w(("oxycodon", "oxygesic", "targin"), "Oxycodon", "N02AA05", "opioid")
_w(("morphin", "sevredol", "mst"), "Morphin", "N02AA01", "opioid")
_w(("hydromorphon", "palladon", "jurnista"), "Hydromorphon", "N02AA03", "opioid")
_w(("tapentadol", "palexia"), "Tapentadol", "N02AX06", "opioid")
_w(("fentanyl", "durogesic"), "Fentanyl", "N02AB03", "opioid", "µg")
_w(("buprenorphin", "transtec", "norspan"), "Buprenorphin", "N02AE01", "opioid", "µg")
_w(("pregabalin", "lyrica"), "Pregabalin", "N03AX16", "neuropathisch")
_w(("gabapentin", "neurontin"), "Gabapentin", "N03AX12", "neuropathisch")
_w(("methocarbamol", "ortoton", "dolovisano"), "Methocarbamol", "M03BA03", "muskelrelaxans")
_w(("tolperison", "mydocalm", "viveo"), "Tolperison", "M03BX04", "muskelrelaxans")
_w(("tizanidin", "sirdalud"), "Tizanidin", "M03BX02", "muskelrelaxans")
_w(("baclofen", "lioresal"), "Baclofen", "M03BX01", "muskelrelaxans")
_w(("orphenadrin", "norflex"), "Orphenadrin", "M03BC01", "muskelrelaxans")
_w(("sumatriptan", "imigran"), "Sumatriptan", "N02CC01", "migraene")
_w(("rizatriptan", "maxalt"), "Rizatriptan", "N02CC04", "migraene")
_w(("zolmitriptan", "ascotop"), "Zolmitriptan", "N02CC03", "migraene")
_w(("eletriptan", "relpax"), "Eletriptan", "N02CC06", "migraene")
_w(("naratriptan", "naramig", "formigran"), "Naratriptan", "N02CC02", "migraene")
_w(("almotriptan",), "Almotriptan", "N02CC05", "migraene")
_w(("frovatriptan",), "Frovatriptan", "N02CC07", "migraene")
_w(("erenumab", "aimovig"), "Erenumab", "N02CD01", "migraene_prophylaxe")
_w(("fremanezumab", "ajovy"), "Fremanezumab", "N02CD03", "migraene_prophylaxe")
_w(("galcanezumab", "emgality"), "Galcanezumab", "N02CD02", "migraene_prophylaxe")

# Diabetes
_w(("humalog mix", "novomix", "actraphane", "huminsulin profil", "insuman comb", "liprolog mix"), "Mischinsulin",
   "A10AD", "insulin_misch", "E/ml")
_w(("humalog", "liprolog", "lyumjev", "insulin lispro"), "Insulin lispro", "A10AB04", "insulin_kurz", "E/ml")
_w(("novorapid", "fiasp", "insulin aspart", "trurapi"), "Insulin aspart", "A10AB05", "insulin_kurz", "E/ml")
_w(("apidra", "insulin glulisin"), "Insulin glulisin", "A10AB06", "insulin_kurz", "E/ml")
_w(("actrapid", "huminsulin normal", "insuman rapid", "insuman infusat", "berlinsulin h normal"),
   "Humaninsulin (Normalinsulin)", "A10AB01", "insulin_kurz", "E/ml")
_w(("lantus", "toujeo", "abasaglar", "semglee", "insulin glargin"), "Insulin glargin", "A10AE04", "insulin_lang",
   "E/ml")
_w(("levemir", "insulin detemir"), "Insulin detemir", "A10AE05", "insulin_lang", "E/ml")
_w(("tresiba", "insulin degludec", "xultophy"), "Insulin degludec", "A10AE06", "insulin_lang", "E/ml")
_w(("awiqli", "insulin icodec"), "Insulin icodec", "A10AE07", "insulin_lang", "E/ml")
_w(("protaphane", "huminsulin basal", "insuman basal", "insulatard"), "NPH-Insulin", "A10AC01", "insulin_lang",
   "E/ml")
_w(("metformin", "glucophage", "siofor"), "Metformin", "A10BA02", "antidiabetikum")
_w(("sitagliptin", "januvia", "janumet"), "Sitagliptin", "A10BH01", "antidiabetikum")
_w(("empagliflozin", "jardiance", "synjardy"), "Empagliflozin", "A10BK03", "antidiabetikum")
_w(("dapagliflozin", "forxiga", "xigduo"), "Dapagliflozin", "A10BK01", "antidiabetikum")
_w(("semaglutid", "ozempic", "rybelsus", "wegovy"), "Semaglutid", "A10BJ06", "antidiabetikum")
_w(("dulaglutid", "trulicity"), "Dulaglutid", "A10BJ05", "antidiabetikum")
_w(("liraglutid", "victoza", "saxenda"), "Liraglutid", "A10BJ02", "antidiabetikum")
_w(("tirzepatid", "mounjaro"), "Tirzepatid", "A10BX16", "antidiabetikum")
_w(("glimepirid", "amaryl"), "Glimepirid", "A10BB12", "antidiabetikum")
_w(("pioglitazon", "actos"), "Pioglitazon", "A10BG03", "antidiabetikum")
_w(("glucagon", "glucagen", "baqsimi"), "Glucagon", "H04AA01", "glukagon")
_w(("accu-chek", "accu chek", "accuchek", "contour", "freestyle", "one touch", "onetouch", "teststreifen", "lanzetten",
    "pen-nadeln", "pennadeln", "penfine", "micro-fine", "mylife", "omnipod", "dexcom", "libre", "glucomen",
    "insulinspritze", "infusionsset", "ketostix", "keto-diastix", "unifine", "autosense", "beta ketone"),
   "Diabetes-Bedarf", "", "diabetes_bedarf", "")

# Schilddrüse
_w(("l-thyroxin", "l thyroxin", "levothyroxin", "euthyrox", "berlthyrox", "eferox", "thyronajod", "thevier",
    "tirosint"), "Levothyroxin", "H03AA01", "schilddruese", "µg")
_w(("thybon", "liothyronin"), "Liothyronin", "H03AA02", "schilddruese", "µg")
_w(("thiamazol", "favistan", "methizol"), "Thiamazol", "H03BB02", "thyreostatikum")
_w(("carbimazol",), "Carbimazol", "H03BB01", "thyreostatikum")
_w(("jodid", "jodetten", "kaliumjodid"), "Kaliumiodid", "H03CA", "jod", "µg")

# Blutfette
_w(("simvastatin", "zocor"), "Simvastatin", "C10AA01", "statin")
_w(("atorvastatin", "sortis"), "Atorvastatin", "C10AA05", "statin")
_w(("rosuvastatin", "crestor"), "Rosuvastatin", "C10AA07", "statin")
_w(("pravastatin",), "Pravastatin", "C10AA03", "statin")
_w(("fluvastatin", "locol"), "Fluvastatin", "C10AA04", "statin")
_w(("pitavastatin", "livazo"), "Pitavastatin", "C10AA08", "statin")
_w(("ezetimib", "ezetrol", "inegy"), "Ezetimib", "C10AX09", "statin")
_w(("bempedoinsäure", "nilemdo", "nustendi"), "Bempedoinsäure", "C10AX15", "statin")
_w(("evolocumab", "repatha"), "Evolocumab", "C10AX13", "statin")
_w(("alirocumab", "praluent"), "Alirocumab", "C10AX14", "statin")
_w(("fenofibrat", "lipidil"), "Fenofibrat", "C10AB05", "statin")

# Blutdruck und Herz
_w(("ramipril", "delix", "vesdil"), "Ramipril", "C09AA05", "blutdruck")
_w(("enalapril", "xanef"), "Enalapril", "C09AA02", "blutdruck")
_w(("lisinopril",), "Lisinopril", "C09AA03", "blutdruck")
_w(("captopril",), "Captopril", "C09AA01", "blutdruck")
_w(("candesartan", "atacand", "blopress"), "Candesartan", "C09CA06", "blutdruck")
_w(("entresto",), "Sacubitril/Valsartan", "C09DX04", "herz")
_w(("valsartan", "diovan"), "Valsartan", "C09CA03", "blutdruck")
_w(("losartan", "lorzaar"), "Losartan", "C09CA01", "blutdruck")
_w(("olmesartan", "olmetec", "votum"), "Olmesartan", "C09CA08", "blutdruck")
_w(("telmisartan", "micardis"), "Telmisartan", "C09CA07", "blutdruck")
_w(("irbesartan", "aprovel", "karvea"), "Irbesartan", "C09CA04", "blutdruck")
_w(("amlodipin", "norvasc"), "Amlodipin", "C08CA01", "blutdruck")
_w(("lercanidipin", "corifeo"), "Lercanidipin", "C08CA13", "blutdruck")
_w(("nifedipin", "adalat"), "Nifedipin", "C08CA05", "blutdruck")
_w(("nitrendipin", "bayotensin"), "Nitrendipin", "C08CA08", "blutdruck")
_w(("verapamil", "isoptin"), "Verapamil", "C08DA01", "herz")
_w(("diltiazem", "dilzem"), "Diltiazem", "C08DB01", "herz")
_w(("bisoprolol", "concor"), "Bisoprolol", "C07AB07", "betablocker")
_w(("metoprolol", "beloc", "lopresor"), "Metoprolol", "C07AB02", "betablocker")
_w(("nebivolol", "nebilet"), "Nebivolol", "C07AB12", "betablocker")
_w(("carvedilol", "dilatrend", "querto"), "Carvedilol", "C07AG02", "betablocker")
_w(("propranolol", "dociton", "obsidan"), "Propranolol", "C07AA05", "betablocker")
_w(("atenolol", "tenormin"), "Atenolol", "C07AB03", "betablocker")
_w(("hydrochlorothiazid", "hct", "esidrix"), "Hydrochlorothiazid", "C03AA03", "diuretikum")
_w(("chlortalidon", "hygroton"), "Chlortalidon", "C03BA04", "diuretikum")
_w(("indapamid", "natrilix"), "Indapamid", "C03BA11", "diuretikum")
_w(("torasemid", "torem", "unat"), "Torasemid", "C03CA04", "diuretikum")
_w(("furosemid", "lasix"), "Furosemid", "C03CA01", "diuretikum")
_w(("spironolacton", "aldactone"), "Spironolacton", "C03DA01", "diuretikum")
_w(("eplerenon", "inspra"), "Eplerenon", "C03DA04", "diuretikum")
_w(("moxonidin", "cynt", "physiotens"), "Moxonidin", "C02AC05", "blutdruck")
_w(("doxazosin", "cardular", "diblocin"), "Doxazosin", "C02CA04", "blutdruck")
_w(("urapidil", "ebrantil"), "Urapidil", "C02CA06", "blutdruck")
_w(("clonidin", "catapresan"), "Clonidin", "C02AC01", "blutdruck")
_w(("digitoxin",), "Digitoxin", "C01AA04", "herz")
_w(("digoxin", "lanicor"), "Digoxin", "C01AA05", "herz")
_w(("amiodaron", "cordarex"), "Amiodaron", "C01BD01", "herz")
_w(("flecainid", "tambocor"), "Flecainid", "C01BC04", "herz")
_w(("ivabradin", "procoralan"), "Ivabradin", "C01EB17", "herz")
_w(("nitrolingual", "glyceroltrinitrat", "nitro spray"), "Glyceroltrinitrat", "C01DA02", "herz")
_w(("isosorbidmononitrat", "ismn", "isosorbiddinitrat"), "Isosorbidnitrat", "C01DA14", "herz")
_w(("ranolazin", "ranexa"), "Ranolazin", "C01EB18", "herz")
_w(("molsidomin", "corvaton"), "Molsidomin", "C01DX12", "herz")

# Gerinnung
_w(("apixaban", "eliquis"), "Apixaban", "B01AF02", "gerinnung")
_w(("rivaroxaban", "xarelto"), "Rivaroxaban", "B01AF01", "gerinnung")
_w(("edoxaban", "lixiana"), "Edoxaban", "B01AF03", "gerinnung")
_w(("dabigatran", "pradaxa"), "Dabigatran", "B01AE07", "gerinnung")
_w(("phenprocoumon", "marcumar", "falithrom"), "Phenprocoumon", "B01AA04", "gerinnung")
_w(("enoxaparin", "clexane", "inhixa"), "Enoxaparin", "B01AB05", "gerinnung")
_w(("fragmin", "dalteparin"), "Dalteparin", "B01AB04", "gerinnung")
_w(("innohep", "tinzaparin"), "Tinzaparin", "B01AB10", "gerinnung")
_w(("mono-embolex", "certoparin"), "Certoparin", "B01AB13", "gerinnung")
_w(("clopidogrel", "plavix", "iscover"), "Clopidogrel", "B01AC04", "thrombozyten")
_w(("ticagrelor", "brilique"), "Ticagrelor", "B01AC24", "thrombozyten")
_w(("prasugrel", "efient"), "Prasugrel", "B01AC22", "thrombozyten")

# Magen und Darm
_w(("pantoprazol", "pantozol", "rifun"), "Pantoprazol", "A02BC02", "ppi")
_w(("esomeprazol", "nexium"), "Esomeprazol", "A02BC05", "ppi")
_w(("omeprazol", "antra"), "Omeprazol", "A02BC01", "ppi")
_w(("lansoprazol", "agopton"), "Lansoprazol", "A02BC03", "ppi")
_w(("rabeprazol", "pariet"), "Rabeprazol", "A02BC04", "ppi")
_w(("famotidin", "pepdul"), "Famotidin", "A02BA03", "ppi")
_w(("ondansetron", "zofran"), "Ondansetron", "A04AA01", "uebelkeit")
_w(("metoclopramid", "mcp", "paspertin"), "Metoclopramid", "A03FA01", "uebelkeit")
_w(("dimenhydrinat", "vomex"), "Dimenhydrinat", "A04AB02", "uebelkeit")
_w(("domperidon", "motilium"), "Domperidon", "A03FA03", "uebelkeit")
_w(("macrogol", "movicol", "laxatan"), "Macrogol", "A06AD15", "abfuehr", "g")
_w(("lactulose", "bifiteral"), "Lactulose", "A06AD11", "abfuehr", "g")
_w(("natriumpicosulfat", "laxoberal"), "Natriumpicosulfat", "A06AB08", "abfuehr")
_w(("bisacodyl", "dulcolax"), "Bisacodyl", "A06AB02", "abfuehr")
_w(("loperamid", "imodium", "lopedium"), "Loperamid", "A07DA03", "durchfall")
_w(("butylscopolamin", "buscopan"), "Butylscopolamin", "A03BB01", "spasmolytikum")
_w(("mesalazin", "salofalk", "pentasa", "claversal", "mezavant"), "Mesalazin", "A07EC02", "ced")
_w(("budenofalk", "entocort", "cortiment"), "Budesonid (Darm)", "A07EA06", "ced")
_w(("sulfasalazin", "azulfidine", "pleon"), "Sulfasalazin", "A07EC01", "rheuma_basis")
_w(("ursofalk", "ursodeoxycholsäure"), "Ursodeoxycholsäure", "A05AA02", "galle")
_w(("kreon", "panzytrat"), "Pankreasenzyme", "A09AA02", "verdauung", "")

# Psyche und Nerven
_w(("sertralin", "zoloft"), "Sertralin", "N06AB06", "antidepressivum")
_w(("escitalopram", "cipralex"), "Escitalopram", "N06AB10", "antidepressivum")
_w(("citalopram", "cipramil"), "Citalopram", "N06AB04", "antidepressivum")
_w(("fluoxetin", "fluctin"), "Fluoxetin", "N06AB03", "antidepressivum")
_w(("paroxetin", "seroxat"), "Paroxetin", "N06AB05", "antidepressivum")
_w(("fluvoxamin", "fevarin"), "Fluvoxamin", "N06AB08", "antidepressivum")
_w(("venlafaxin", "trevilor"), "Venlafaxin", "N06AX16", "antidepressivum")
_w(("duloxetin", "cymbalta", "yentreve"), "Duloxetin", "N06AX21", "antidepressivum")
_w(("mirtazapin", "remergil"), "Mirtazapin", "N06AX11", "antidepressivum")
_w(("bupropion", "elontril", "zyban"), "Bupropion", "N06AX12", "antidepressivum")
_w(("agomelatin", "valdoxan"), "Agomelatin", "N06AX22", "antidepressivum")
_w(("trazodon", "trittico"), "Trazodon", "N06AX05", "antidepressivum")
_w(("vortioxetin", "brintellix"), "Vortioxetin", "N06AX26", "antidepressivum")
_w(("amitriptylin", "saroten"), "Amitriptylin", "N06AA09", "antidepressivum")
_w(("doxepin", "aponal"), "Doxepin", "N06AA12", "antidepressivum")
_w(("trimipramin", "stangyl"), "Trimipramin", "N06AA06", "antidepressivum")
_w(("clomipramin", "anafranil"), "Clomipramin", "N06AA04", "antidepressivum")
_w(("opipramol", "insidon"), "Opipramol", "N06AA05", "antidepressivum")
_w(("spravato", "esketamin"), "Esketamin", "N06AX27", "antidepressivum")
_w(("johanniskraut", "laif", "neuroplant", "jarsin"), "Johanniskraut", "N06AX25", "antidepressivum")
_w(("lithium", "quilonum", "hypnorex"), "Lithium", "N05AN01", "stimmung")
_w(("methylphenidat", "ritalin", "medikinet", "concerta", "equasym", "kinecteen"), "Methylphenidat", "N06BA04",
   "adhs")
_w(("lisdexamfetamin", "elvanse"), "Lisdexamfetamin", "N06BA12", "adhs")
_w(("dexamfetamin", "attentin"), "Dexamfetamin", "N06BA02", "adhs")
_w(("atomoxetin", "strattera"), "Atomoxetin", "N06BA09", "adhs")
_w(("guanfacin", "intuniv"), "Guanfacin", "C02AC02", "adhs")
_w(("zolpidem", "stilnox", "bikalm"), "Zolpidem", "N05CF02", "schlafmittel")
_w(("zopiclon", "ximovan"), "Zopiclon", "N05CF01", "schlafmittel")
_w(("lormetazepam", "noctamid", "sedalam"), "Lormetazepam", "N05CD06", "schlafmittel")
_w(("temazepam", "remestan", "planum"), "Temazepam", "N05CD07", "schlafmittel")
_w(("flurazepam", "dalmadorm"), "Flurazepam", "N05CD01", "schlafmittel")
_w(("melatonin", "circadin", "slenyto"), "Melatonin", "N05CH01", "schlafmittel")
_w(("doxylamin", "hoggar", "schlafsterne"), "Doxylamin", "R06AA09", "schlafmittel")
_w(("diphenhydramin", "vivinox", "betadorm"), "Diphenhydramin", "N05CM", "schlafmittel")
_w(("lorazepam", "tavor"), "Lorazepam", "N05BA06", "benzodiazepin")
_w(("diazepam", "valium"), "Diazepam", "N05BA01", "benzodiazepin")
_w(("alprazolam", "tafil", "xanax"), "Alprazolam", "N05BA12", "benzodiazepin")
_w(("oxazepam", "adumbran"), "Oxazepam", "N05BA04", "benzodiazepin")
_w(("bromazepam", "lexotanil"), "Bromazepam", "N05BA08", "benzodiazepin")
_w(("clonazepam", "rivotril"), "Clonazepam", "N03AE01", "antiepileptikum")
_w(("hydroxyzin", "atarax"), "Hydroxyzin", "N05BB01", "beruhigung")
_w(("lasea",), "Lavendelöl", "N05CM", "beruhigung")
_w(("quetiapin", "seroquel"), "Quetiapin", "N05AH04", "neuroleptikum")
_w(("olanzapin", "zyprexa"), "Olanzapin", "N05AH03", "neuroleptikum")
_w(("risperidon", "risperdal"), "Risperidon", "N05AX08", "neuroleptikum")
_w(("aripiprazol", "abilify"), "Aripiprazol", "N05AX12", "neuroleptikum")
_w(("haloperidol", "haldol"), "Haloperidol", "N05AD01", "neuroleptikum")
_w(("promethazin", "atosil", "proneurin"), "Promethazin", "R06AD02", "neuroleptikum")
_w(("pipamperon", "dipiperon"), "Pipamperon", "N05AD05", "neuroleptikum")
_w(("melperon", "eunerpan"), "Melperon", "N05AD03", "neuroleptikum")
_w(("clozapin", "leponex"), "Clozapin", "N05AH02", "neuroleptikum")
_w(("amisulprid", "solian"), "Amisulprid", "N05AL05", "neuroleptikum")
_w(("cariprazin", "reagila"), "Cariprazin", "N05AX15", "neuroleptikum")
_w(("lurasidon", "latuda"), "Lurasidon", "N05AE05", "neuroleptikum")
_w(("paliperidon", "xeplion", "invega"), "Paliperidon", "N05AX13", "neuroleptikum")
_w(("chlorprothixen", "truxal"), "Chlorprothixen", "N05AF03", "neuroleptikum")
_w(("levomepromazin", "neurocil"), "Levomepromazin", "N05AA02", "neuroleptikum")
_w(("valproat", "valproinsäure", "ergenyl", "orfiril", "convulex"), "Valproinsäure", "N03AG01", "antiepileptikum")
_w(("lamotrigin", "lamictal"), "Lamotrigin", "N03AX09", "antiepileptikum")
_w(("levetiracetam", "keppra"), "Levetiracetam", "N03AX14", "antiepileptikum")
_w(("oxcarbazepin", "trileptal"), "Oxcarbazepin", "N03AF02", "antiepileptikum")
_w(("carbamazepin", "tegretal", "timonil"), "Carbamazepin", "N03AF01", "antiepileptikum")
_w(("topiramat", "topamax"), "Topiramat", "N03AX11", "antiepileptikum")
_w(("lacosamid", "vimpat"), "Lacosamid", "N03AX18", "antiepileptikum")
_w(("briviact", "brivaracetam"), "Brivaracetam", "N03AX23", "antiepileptikum")
_w(("zonisamid", "zonegran"), "Zonisamid", "N03AX15", "antiepileptikum")
_w(("levodopa", "madopar", "nacom", "isicom", "stalevo"), "Levodopa", "N04BA02", "parkinson")
_w(("pramipexol", "sifrol"), "Pramipexol", "N04BC05", "parkinson")
_w(("ropinirol", "requip", "adartrel"), "Ropinirol", "N04BC04", "parkinson")
_w(("rotigotin", "neupro"), "Rotigotin", "N04BC09", "parkinson")
_w(("rasagilin", "azilect"), "Rasagilin", "N04BD02", "parkinson")
_w(("xadago", "safinamid"), "Safinamid", "N04BD03", "parkinson")
_w(("amantadin", "pk-merz"), "Amantadin", "N04BB01", "parkinson")
_w(("donepezil", "aricept"), "Donepezil", "N06DA02", "demenz")
_w(("rivastigmin", "exelon"), "Rivastigmin", "N06DA03", "demenz")
_w(("galantamin", "reminyl"), "Galantamin", "N06DA04", "demenz")
_w(("memantin", "axura", "ebixa"), "Memantin", "N06DX01", "demenz")
_w(("avonex", "rebif", "betaferon", "plegridy", "copaxone", "clift", "tecfidera", "aubagio", "gilenya", "ocrevus",
    "tysabri", "kesimpta", "mavenclad", "mayzent", "zeposia", "ponvory", "vumerity", "glatirameracetat",
    "dimethylfumarat", "teriflunomid", "fingolimod"), "MS-Wirkstoff", "L04", "ms")
_w(("vareniclin", "champix"), "Vareniclin", "N07BA03", "sucht")
_w(("nicotinell", "nicorette", "nikotin"), "Nikotin", "N07BA01", "sucht")
_w(("naltrexon", "adepend"), "Naltrexon", "N07BB04", "sucht")
_w(("nalmefen", "selincro"), "Nalmefen", "N07BB05", "sucht")
_w(("acamprosat", "campral"), "Acamprosat", "N07BB03", "sucht")
_w(("methadon", "levomethadon", "l-polamidon", "methaddict"), "Methadon/Levomethadon", "N07BC02", "sucht")
_w(("subutex", "suboxone"), "Buprenorphin (Substitution)", "N07BC01", "sucht")

# Allergie und Atemwege
_w(("levocetirizin", "xusal"), "Levocetirizin", "R06AE09", "antihistaminikum")
_w(("cetirizin", "zyrtec"), "Cetirizin", "R06AE07", "antihistaminikum")
_w(("desloratadin", "aerius"), "Desloratadin", "R06AX27", "antihistaminikum")
_w(("loratadin", "lisino"), "Loratadin", "R06AX13", "antihistaminikum")
_w(("fexofenadin", "telfast"), "Fexofenadin", "R06AX26", "antihistaminikum")
_w(("bilastin", "bilaxten"), "Bilastin", "R06AX29", "antihistaminikum")
_w(("rupatadin", "rupafin"), "Rupatadin", "R06AX28", "antihistaminikum")
_w(("dimetinden", "fenistil"), "Dimetinden", "R06AB03", "antihistaminikum")
_w(("clemastin", "tavegil"), "Clemastin", "R06AA04", "antihistaminikum")
_w(("ebastin", "ebastel"), "Ebastin", "R06AX22", "antihistaminikum")
_w(("dymista",), "Azelastin/Fluticason (Nasenspray)", "R01AD58", "nasenspray_kortison", "µg")
_w(("azelastin", "allergodil"), "Azelastin", "R01AC03", "antihistaminikum")
_w(("nasonex", "mometason nasenspray", "mometasonfuroat nasenspray"), "Mometason (Nasenspray)", "R01AD09",
   "nasenspray_kortison", "µg")
_w(("mometason",), "Mometason (Nasenspray)", "R01AD09", "nasenspray_kortison", "µg", ("nasen", "nasal"))
_w(("avamys", "flutide nasal", "fluticason nasenspray"), "Fluticason (Nasenspray)", "R01AD08",
   "nasenspray_kortison", "µg")
_w(("fluticason",), "Fluticason (Nasenspray)", "R01AD08", "nasenspray_kortison", "µg", ("nasen", "nasal"))
_w(("pulmicort topinasal", "budes nasenspray"), "Budesonid (Nasenspray)", "R01AD05", "nasenspray_kortison", "µg")
_w(("budesonid",), "Budesonid (Nasenspray)", "R01AD05", "nasenspray_kortison", "µg", ("nasen", "nasal"))
_w(("xylometazolin", "otriven", "nasic", "olynth"), "Xylometazolin", "R01AA07", "nasenspray")
_w(("oxymetazolin", "nasivin"), "Oxymetazolin", "R01AA05", "nasenspray")
_w(("symbicort", "duoresp", "bufori", "budesonid/formoterol"), "Budesonid/Formoterol", "R03AK07", "asthma", "µg")
_w(("viani", "seretide", "airflusal", "serroflo", "salmeterol/fluticason"), "Salmeterol/Fluticason", "R03AK06",
   "asthma", "µg")
_w(("foster", "inuvair", "kantos"), "Beclometason/Formoterol", "R03AK08", "asthma", "µg")
_w(("relvar",), "Fluticasonfuroat/Vilanterol", "R03AK10", "asthma", "µg")
_w(("trimbow", "trelegy", "elebrato"), "Dreifach-Inhalation (COPD/Asthma)", "R03AL", "asthma", "µg")
_w(("spiolto", "ultibro", "anoro"), "Zweifach-Bronchienerweiterer", "R03AL", "asthma", "µg")
_w(("salbutamol", "sultanol", "salbuhexal", "ventolin", "airomir"), "Salbutamol", "R03AC02", "asthma", "µg")
_w(("formoterol", "foradil", "forair"), "Formoterol", "R03AC13", "asthma", "µg")
_w(("salmeterol", "serevent"), "Salmeterol", "R03AC12", "asthma", "µg")
_w(("terbutalin", "bricanyl"), "Terbutalin", "R03AC03", "asthma")
_w(("pulmicort", "novopulmon", "budesonid easyhaler"), "Budesonid (inhalativ)", "R03BA02", "asthma", "µg")
_w(("flutide",), "Fluticason (inhalativ)", "R03BA05", "asthma", "µg")
_w(("junik", "ventolair", "beclometason"), "Beclometason", "R03BA01", "asthma", "µg")
_w(("alvesco", "ciclesonid"), "Ciclesonid", "R03BA08", "asthma", "µg")
_w(("spiriva", "tiotropium", "braltus"), "Tiotropium", "R03BB04", "asthma", "µg")
_w(("incruse", "umeclidinium"), "Umeclidinium", "R03BB07", "asthma", "µg")
_w(("montelukast", "singulair"), "Montelukast", "R03DC03", "asthma")
_w(("theophyllin", "bronchoretard", "euphylong"), "Theophyllin", "R03DA04", "asthma")
_w(("xolair", "nucala", "fasenra", "omalizumab", "mepolizumab", "benralizumab", "tezspire"),
   "Antikörper gegen schweres Asthma", "R03DX", "asthma")
_w(("acetylcystein", "acc", "fluimucil", "nac"), "Acetylcystein", "R05CB01", "husten")
_w(("ambroxol", "mucosolvan"), "Ambroxol", "R05CB06", "husten")
_w(("codein", "codicaps"), "Codein", "R05DA04", "husten")
_w(("pentoxyverin", "sedotussin", "silomat"), "Pentoxyverin", "R05DB05", "husten")
_w(("dextromethorphan",), "Dextromethorphan", "R05DA09", "husten")
_w(("capval", "noscapin"), "Noscapin", "R05DA07", "husten")

# Kortison
_w(("prednisolon", "decortin h", "prednihexal", "solu-decortin"), "Prednisolon", "H02AB06", "kortison")
_w(("prednison", "decortin"), "Prednison", "H02AB07", "kortison")
_w(("dexa-sine", "isopto-dex", "dexagel", "dexapos", "monodex", "ozurdex"), "Dexamethason (Auge)", "S01BA01",
   "auge")
_w(("dexamethason",), "Dexamethason (Auge)", "S01BA01", "auge", "mg", ("augen", "ophtal", " at ", " ats "))
_w(("dexamethason", "fortecortin"), "Dexamethason", "H02AB02", "kortison")
_w(("methylprednisolon", "urbason", "medrate"), "Methylprednisolon", "H02AB04", "kortison")
_w(("triamhexal", "volon a", "lederlon"), "Triamcinolon (Spritze)", "H02AB08", "kortison")
_w(("hydrocortone", "plenadren"), "Hydrocortison (Tabletten)", "H02AB09", "kortison")

# Infektionen
_w(("augmentan", "amoxiclav", "amoclav", "amoxicillin/clavulansäure"), "Amoxicillin/Clavulansäure", "J01CR02",
   "antibiotikum")
_w(("amoxicillin", "amoxi", "amoxihexal", "amoxypen", "infectomox"), "Amoxicillin", "J01CA04", "antibiotikum")
_w(("unacid", "sultamicillin"), "Sultamicillin", "J01CR04", "antibiotikum")
_w(("penicillin v", "isocillin", "infectocillin", "megacillin", "phenoxymethylpenicillin", "arcasin"),
   "Penicillin V", "J01CE02", "antibiotikum", "I.E.")
_w(("flucloxacillin", "staphylex"), "Flucloxacillin", "J01CF05", "antibiotikum")
_w(("cefuroxim", "elobact", "zinacef"), "Cefuroxim", "J01DC02", "antibiotikum")
_w(("cefaclor", "infectocef", "panoral"), "Cefaclor", "J01DC04", "antibiotikum")
_w(("cefpodoxim", "orelox", "podomexef"), "Cefpodoxim", "J01DD13", "antibiotikum")
_w(("cefixim", "cephoral"), "Cefixim", "J01DD08", "antibiotikum")
_w(("cefalexin",), "Cefalexin", "J01DB01", "antibiotikum")
_w(("azithromycin", "zithromax", "ultreon"), "Azithromycin", "J01FA10", "antibiotikum")
_w(("clarithromycin", "klacid", "klaciped"), "Clarithromycin", "J01FA09", "antibiotikum")
_w(("erythromycin", "infectomycin", "paediathrocin"), "Erythromycin", "J01FA01", "antibiotikum")
_w(("roxithromycin", "rulid"), "Roxithromycin", "J01FA06", "antibiotikum")
_w(("doxycyclin", "doxy", "doxyhexal", "vibramycin"), "Doxycyclin", "J01AA02", "antibiotikum")
_w(("minocyclin", "skid"), "Minocyclin", "J01AA08", "antibiotikum")
_w(("floxal", "ofloxacin augen"), "Ofloxacin (Auge)", "S01AE01", "auge")
_w(("ciloxan", "panotile cipro", "infectocipro"), "Ciprofloxacin (Ohr)", "S02AA15", "ohr")
_w(("ciprofloxacin", "ciprobay", "cipro"), "Ciprofloxacin", "J01MA02", "antibiotikum")
_w(("levofloxacin", "tavanic"), "Levofloxacin", "J01MA12", "antibiotikum")
_w(("moxifloxacin", "avalox"), "Moxifloxacin", "J01MA14", "antibiotikum")
_w(("cotrimoxazol", "cotrim", "eusaprim", "kepinol", "sulfamethoxazol"), "Cotrimoxazol", "J01EE01", "antibiotikum")
_w(("trimethoprim", "infectotrimet"), "Trimethoprim", "J01EA01", "antibiotikum")
_w(("nitrofurantoin", "furadantin", "uro-tablinen", "nifurantin"), "Nitrofurantoin", "J01XE01", "antibiotikum")
_w(("fosfomycin", "monuril", "infectofos"), "Fosfomycin", "J01XX01", "antibiotikum", "g")
_w(("pivmecillinam", "x-systo"), "Pivmecillinam", "J01CA08", "antibiotikum")
_w(("nitroxolin",), "Nitroxolin", "J01XX07", "antibiotikum")
_w(("clindamycin", "sobelin", "clinda"), "Clindamycin", "J01FF01", "antibiotikum")
_w(("rosiced", "metrocreme", "metrogel"), "Metronidazol (Haut)", "D06BX01", "akne")
_w(("metronidazol", "arilin", "clont", "vagimid"), "Metronidazol", "J01XD01", "antibiotikum")
_w(("dificlir", "fidaxomicin"), "Fidaxomicin", "A07AA12", "antibiotikum")
_w(("xifaxan", "rifaximin"), "Rifaximin", "A07AA11", "antibiotikum")
_w(("valaciclovir", "valtrex"), "Valaciclovir", "J05AB11", "virostatikum")
_w(("aciclovir", "zovirax"), "Aciclovir", "J05AB01", "virostatikum")
_w(("famvir", "famciclovir"), "Famciclovir", "J05AB09", "virostatikum")
_w(("zostex", "brivudin"), "Brivudin", "J05AB15", "virostatikum")
_w(("oseltamivir", "tamiflu"), "Oseltamivir", "J05AH02", "virostatikum")
_w(("paxlovid",), "Nirmatrelvir/Ritonavir", "J05AE30", "virostatikum")
_w(("fluconazol", "diflucan"), "Fluconazol", "J02AC01", "antimykotikum")
_w(("itraconazol", "sempera"), "Itraconazol", "J02AC02", "antimykotikum")
_w(("terbinafin", "lamisil"), "Terbinafin", "D01BA02", "antimykotikum")
_w(("nystatin", "moronal", "candio-hermal"), "Nystatin", "A07AA02", "antimykotikum", "I.E.")
_w(("clotrimazol", "canesten"), "Clotrimazol", "D01AC01", "antimykotikum")
_w(("ciclopirox", "batrafen", "ciclopoli"), "Ciclopirox", "D01AE14", "antimykotikum")
_w(("bifonazol", "miconazol", "daktar"), "Azol-Pilzmittel (Haut)", "D01AC", "antimykotikum")
_w(("mebendazol", "vermox"), "Mebendazol", "P02CA01", "wurm")
_w(("scabioral", "infectoscab", "permethrin", "ivermectin"), "Mittel gegen Krätze", "P03AC04", "wurm")
_w(("biktarvy", "genvoya", "descovy", "truvada", "triumeq", "dovato", "juluca", "odefsey", "symtuza", "isentress",
    "tivicay", "prezista", "emtricitabin"), "HIV-Wirkstoff", "J05AR", "hiv")
_w(("epclusa", "maviret", "harvoni", "vemlidy", "baraclude", "viread", "tenofovir"), "Hepatitis-Wirkstoff", "J05A",
   "hepatitis")

# Knochen, Gicht, Blut, Mineralien
_w(("allopurinol", "zyloric"), "Allopurinol", "M04AA01", "gicht")
_w(("febuxostat", "adenuric"), "Febuxostat", "M04AA03", "gicht")
_w(("colchicin", "colchysat"), "Colchicin", "M04AC01", "gicht")
_w(("alendron", "fosamax"), "Alendronsäure", "M05BA04", "osteoporose")
_w(("risedron", "actonel"), "Risedronsäure", "M05BA07", "osteoporose")
_w(("ibandron", "bonviva"), "Ibandronsäure", "M05BA06", "osteoporose")
_w(("aclasta", "zometa", "zoledron"), "Zoledronsäure", "M05BA08", "osteoporose")
_w(("prolia", "xgeva", "denosumab"), "Denosumab", "M05BX04", "osteoporose")
_w(("forsteo", "teriparatid", "movymia"), "Teriparatid", "H05AA02", "osteoporose", "µg")
_w(("evenity", "romosozumab"), "Romosozumab", "M05BX06", "osteoporose")
_w(("colecalciferol", "dekristol", "vigantol", "vitamin d3", "vit. d3", "d-fluoretten", "oleovit"),
   "Colecalciferol (Vitamin D3)", "A11CC05", "vitamin_d", "I.E.")
_w(("calcimagon", "calcium d3", "ideos", "calcium-sandoz", "calcium"), "Calcium (+ Vitamin D)", "A12AX",
   "vitamin_d")
_w(("calcitriol", "rocaltrol"), "Calcitriol", "A11CC04", "vitamin_d", "µg")
_w(("alfacalcidol", "einsalpha"), "Alfacalcidol", "A11CC03", "vitamin_d", "µg")
_w(("eisen(ii)", "eisen ii", "ferro sanol", "ferrosanol", "tardyferon", "ferro-folsan", "ferinject", "ferrlecit",
    "monofer", "ferretab", "eisen"), "Eisen", "B03A", "eisen")
_w(("folsäure", "folsan"), "Folsäure", "B03BB01", "vitamin_b")
_w(("vitamin b12", "cyanocobalamin", "hydroxocobalamin", "b12 ankermann", "b12-ankermann"), "Vitamin B12",
   "B03BA", "vitamin_b", "µg")
_w(("epoetin", "aranesp", "mircera", "binocrit", "retacrit"), "Erythropoetin", "B03XA", "blutbildung", "I.E.")
_w(("kalinor", "kalium verla", "kaliumchlorid", "rekawan", "kalium"), "Kalium", "A12BA", "mineral")
_w(("magnesium", "magnetrans"), "Magnesium", "A12CC", "mineral")

# Urologie, Hormone
_w(("tamsulosin", "alna", "omnic", "duodart"), "Tamsulosin", "G04CA02", "prostata_blase")
_w(("silodosin", "urorec"), "Silodosin", "G04CA04", "prostata_blase")
_w(("alfuzosin", "urion"), "Alfuzosin", "G04CA01", "prostata_blase")
_w(("finasterid", "proscar"), "Finasterid", "G04CB01", "prostata_blase")
_w(("dutasterid", "avodart"), "Dutasterid", "G04CB02", "prostata_blase")
_w(("solifenacin", "vesikur"), "Solifenacin", "G04BD08", "prostata_blase")
_w(("trospium", "spasmex", "spasmolyt", "urivesc"), "Trospium", "G04BD09", "prostata_blase")
_w(("oxybutynin", "dridase", "kentera"), "Oxybutynin", "G04BD04", "prostata_blase")
_w(("toviaz", "fesoterodin", "detrusitol", "tolterodin", "emselex", "darifenacin"), "Blasenmittel", "G04BD",
   "prostata_blase")
_w(("mirabegron", "betmiga"), "Mirabegron", "G04BD12", "prostata_blase")
_w(("sildenafil", "viagra"), "Sildenafil", "G04BE03", "potenz")
_w(("tadalafil", "cialis"), "Tadalafil", "G04BE08", "potenz")
_w(("vardenafil", "levitra"), "Vardenafil", "G04BE09", "potenz")
_w(("desmopressin", "minirin", "nocutil"), "Desmopressin", "H01BA02", "hormone", "µg")
_w(("ethinylestradiol", "levonorgestrel", "desogestrel", "dienogest", "chlormadinon", "drospirenon", "valette",
    "maxim", "belara", "yasmin", "leios", "microgynon", "cerazette", "qlaira", "zoely", "nuvaring", "mirena",
    "kyleena", "jaydess", "visanne"), "Hormonelle Verhütung/Gestagen", "G03A", "hormone")
_w(("estradiol", "estrogel", "gynokadin", "estreva", "lenzetto", "femoston", "angeliq"), "Estradiol", "G03CA03",
   "hormone")
_w(("utrogest", "famenita", "progesteron"), "Progesteron", "G03DA04", "hormone")
_w(("testosteron", "testogel", "tostran", "nebido", "testim"), "Testosteron", "G03BA03", "hormone")
_w(("somatropin", "genotropin", "norditropin", "omnitrope"), "Somatropin", "H01AC01", "hormone")
_w(("dostinex", "cabergolin"), "Cabergolin", "G02CB03", "hormone")

# Haut
_w(("ecural", "monovo", "momegalen", "mometason"), "Mometason (Haut)", "D07AC13", "haut_kortison")
_w(("betagalen", "betnesol", "soderm", "diprosis", "betamethason"), "Betamethason (Haut)", "D07AC01",
   "haut_kortison")
_w(("dermatop", "prednitop", "prednicarbat"), "Prednicarbat", "D07AC18", "haut_kortison")
_w(("advantan",), "Methylprednisolonaceponat", "D07AC14", "haut_kortison")
_w(("dermoxin", "clobegalen", "clarelux", "karison", "clobetasol"), "Clobetasol", "D07AD01", "haut_kortison")
_w(("hydrocortison", "linola h", "hydrogalen", "soventol hydrocort"), "Hydrocortison (Haut)", "D07AA02",
   "haut_kortison")
_w(("protopic", "tacrolimus salbe"), "Tacrolimus (Haut)", "D11AH01", "haut")
_w(("prograf", "advagraf", "envarsus", "tacrolimus"), "Tacrolimus", "L04AD02", "immunsuppressivum")
_w(("elidel", "pimecrolimus"), "Pimecrolimus", "D11AH02", "haut")
_w(("fucidine", "fusicutan", "fusidinsäure"), "Fusidinsäure", "D06AX01", "haut")
_w(("turixin", "infectopyoderm", "mupirocin"), "Mupirocin", "D06AX09", "haut")
_w(("soolantra",), "Ivermectin (Haut)", "D11AX22", "akne")
_w(("skinoren", "finacea", "azelainsäure"), "Azelainsäure", "D10AX03", "akne")
_w(("differin", "epiduo", "adapalen"), "Adapalen", "D10AD03", "akne")
_w(("isotretinoin", "aknenormin", "isotret"), "Isotretinoin", "D10BA01", "akne")
_w(("benzoylperoxid", "aknefug-oxid", "pannogel"), "Benzoylperoxid", "D10AE01", "akne")
_w(("daivonex", "enstilar", "daivobet", "calcipotriol", "xamiol"), "Calcipotriol", "D05AX02", "haut")
_w(("basodexan", "harnstoff", "urea"), "Harnstoff-Creme", "D02AE01", "haut", "%")
_w(("bepanthen", "dexpanthenol"), "Dexpanthenol", "D03AX03", "haut", "%")

# Immunsystem, Rheuma, Krebs
_w(("methotrexat", "mtx", "lantarel", "metex", "metoject", "trexject", "nordimet"), "Methotrexat", "L04AX03",
   "rheuma_basis")
_w(("humira", "hyrimoz", "amgevita", "imraldi", "idacio", "hulio", "yuflyma", "adalimumab"), "Adalimumab",
   "L04AB04", "immunsuppressivum")
_w(("enbrel", "benepali", "erelzi", "nepexto", "etanercept"), "Etanercept", "L04AB01", "immunsuppressivum")
_w(("remicade", "inflectra", "remsima", "flixabi", "infliximab"), "Infliximab", "L04AB02", "immunsuppressivum")
_w(("stelara", "uzpruvo", "wezenla", "pyzchiva", "ustekinumab"), "Ustekinumab", "L04AC05", "immunsuppressivum")
_w(("cosentyx", "taltz", "tremfya", "skyrizi", "ilumetri", "cimzia", "simponi", "roactemra", "orencia",
    "entyvio", "olumiant", "xeljanz", "rinvoq", "otezla"), "Biologikum/Immunmodulator", "L04", "immunsuppressivum")
_w(("dupixent", "adtralza", "dupilumab"), "Dupilumab/Tralokinumab", "D11AH05", "immunsuppressivum")
_w(("azathioprin", "imurek"), "Azathioprin", "L04AX01", "immunsuppressivum")
_w(("cellcept", "myfortic", "mycophenol"), "Mycophenolat", "L04AA06", "immunsuppressivum")
_w(("sandimmun", "ciclosporin"), "Ciclosporin", "L04AD01", "immunsuppressivum")
_w(("quensyl", "hydroxychloroquin"), "Hydroxychloroquin", "P01BA02", "rheuma_basis")
_w(("arava", "leflunomid"), "Leflunomid", "L04AA13", "rheuma_basis")
_w(("tamoxifen", "nolvadex", "letrozol", "femara", "anastrozol", "arimidex", "exemestan", "aromasin",
    "bicalutamid", "xtandi", "zytiga", "abirateron", "enantone", "eligard", "trenantone", "zoladex", "pamorelin",
    "decapeptyl", "xeloda", "capecitabin", "glivec", "ibrance", "kisqali", "verzenios", "lynparza", "keytruda",
    "opdivo"), "Krebs-/Hormontherapie", "L0", "onko")

# Augen und Ohren
_w(("latanoprost", "xalatan", "monoprost", "xalacom"), "Latanoprost", "S01EE01", "glaukom")
_w(("bimatoprost", "lumigan", "ganfort"), "Bimatoprost", "S01EE03", "glaukom")
_w(("travatan", "duotrav", "travoprost"), "Travoprost", "S01EE04", "glaukom")
_w(("taflotan", "saflutan", "tafluprost"), "Tafluprost", "S01EE05", "glaukom")
_w(("timolol", "timo-comod", "tim-ophtal", "timohexal", "arutimol", "cosopt", "combigan"), "Timolol", "S01ED01",
   "glaukom")
_w(("dorzolamid", "trusopt"), "Dorzolamid", "S01EC03", "glaukom")
_w(("azopt", "azarga", "simbrinza", "brinzolamid"), "Brinzolamid", "S01EC04", "glaukom")
_w(("brimonidin", "alphagan"), "Brimonidin", "S01EA05", "glaukom")
_w(("inflanefran", "ultracortenol", "predni-pos", "pred forte"), "Prednisolon (Auge)", "S01BA04", "auge")
_w(("gentamicin pos", "refobacin augen", "infectogenta", "kanamytrex", "vigamox"), "Antibiotikum (Auge)",
   "S01AA", "auge")
_w(("hylo", "hyaluron", "artelac", "systane", "vismed", "thilo-tears", "corneregel", "tränenersatz", "liposic",
    "evotears", "cationorm", "optive"), "Tränenersatzmittel", "S01XA20", "auge", "")
_w(("vividrin", "crom-ophtal", "cromohexal", "zaditen ophtha", "opatanol"), "Antiallergikum (Auge)", "S01GX",
   "auge")
_w(("eylea", "lucentis", "byooviz", "vabysmo", "aflibercept", "ranibizumab", "faricimab"), "VEGF-Hemmer",
   "S01LA", "makula")
_w(("ikervis", "cyclokat"), "Ciclosporin (Auge)", "S01XA18", "auge")
_w(("otalgan",), "Ohrentropfen (Phenazon/Procain)", "S02DA30", "ohr")

# Verschiedenes
_w(("fastjekt", "jext", "emerade", "anapen", "epipen", "adrenalin-autoinjektor"), "Adrenalin (Autoinjektor)",
   "C01CA24", "notfall_allergie", "µg")
_w(("impfstoff", "vakzine", "boostrix", "repevax", "revaxis", "td-pur", "td-rix", "priorix", "m-m-rvaxpro",
    "gardasil", "fsme-immun", "encepur", "influvac", "vaxigrip", "fluad", "efluelda", "flucelvax", "influsplit",
    "comirnaty", "spikevax", "nuvaxovid", "shingrix", "pneumovax", "prevenar", "vaxneuvance", "capvaxive", "havrix",
    "engerix", "twinrix", "vaqta", "bexsero", "nimenrix", "menveo", "rotarix", "rotateq", "infanrix", "hexyon",
    "vaxelis", "varivax", "varilrix", "abrysvo", "arexvy", "mresvia", "beyfortus", "dukoral", "typhim", "ixiaro",
    "stamaril", "rabipur", "imvanex"), "Impfstoff", "J07", "impfung", "")
_w(("lidocain", "emla", "xylocain", "procain"), "Lokalanästhetikum", "N01B", "lokalanaesthetikum")
_w(("kompressen", "verband", "pflaster", "mullbinde", "fixierbinde", "wundauflage", "aquacel", "mepilex", "cutimed",
    "tegaderm", "fixomull", "leukoplast", "elastomull", "idealbinde", "tupfer", "cutasept", "octenisept",
    "einmalspritze", "kanüle"), "Verbandmittel/Wundversorgung", "", "verband", "")


def normalisieren(name: str) -> str:
    n = (name or "").lower().replace("­", "")
    n = re.sub(r"\s+", " ", n)
    return n.strip()


@lru_cache(maxsize=1)
def _index() -> list[tuple[re.Pattern[str], int, str, str, str, str, tuple[str, ...]]]:
    eintraege = []
    for nr, (muster, wirkstoff, atc, gruppe, einheit, nur_wenn) in enumerate(_W):
        for m in muster:
            kern = re.escape(m)
            ende = r"(?![a-zäöüß])" if len(m) <= 5 or m[-1].isalpha() is False else ""
            muster_re = re.compile(r"(?<![a-zäöüß])" + kern + ende)
            eintraege.append((muster_re, nr, m, wirkstoff, atc, gruppe, einheit, nur_wenn))
    # Lange (genaue) Muster zuerst; bei gleicher Länge die mit Bedingung, dann Reihenfolge der Liste
    eintraege.sort(key=lambda e: (-len(e[2]), 0 if e[7] else 1, e[1]))
    return [(e[0], e[1], e[3], e[4], e[5], e[6], e[7]) for e in eintraege]


@lru_cache(maxsize=4096)
def wirkstoff_finden(name: str) -> dict[str, Any] | None:
    """Wirkstoff, Gruppe und typisches Anwendungsgebiet zu einem Arzneimittelnamen (oder None)."""
    n = normalisieren(name)
    if not n:
        return None
    for muster_re, _nr, wirkstoff, atc, gruppe, einheit, nur_wenn in _index():
        if nur_wenn and not any(w in f" {n} " for w in nur_wenn):
            continue
        if muster_re.search(n):
            g_name, anwendung, icd, dauer = GRUPPEN[gruppe]
            return {"wirkstoff": wirkstoff, "atc": atc, "atc_gruppe": atc[:1] if atc else "-", "gruppe": gruppe,
                    "gruppe_name": g_name, "anwendung": anwendung, "icd": list(icd), "dauer": dauer,
                    "einheit": einheit}
    return None


def icd_passt(icd: str, praefixe: list[str] | tuple[str, ...]) -> bool:
    c = (icd or "").upper()
    return any(c.startswith(p.upper()) for p in praefixe)


# ---------------------------------------------------------------- Regeln (mit Quelle)

BONUSHEFT = {
    "bis_2026": {"ohne": 60, "fuenf": 70, "zehn": 75, "quelle": "bonus"},
    "ab_2027": {"ohne": 50, "fuenf": 60, "zehn": 65, "quelle": "bstabg"},
}
ZUZAHLUNG_TEXT = (
    "Zuzahlung bei Arzneimitteln bis Ende 2026: 10 % des Preises, mindestens 5 €, höchstens 10 € je Packung; ab "
    "2027 mindestens 7,50 €, höchstens 15 €. Mehr als 2 % der jährlichen Bruttoeinnahmen des Haushalts nach "
    "Freibeträgen (chronisch Kranke 1 %) muss niemand zuzahlen – darüber hinaus kann man sich bei der Krankenkasse "
    "befreien lassen. Der Reiter „Zuzahlungen“ rechnet die Belastungsgrenze aus."
)

# Zuzahlungsbefreiung (§ 62 SGB V): jährliche Bezugsgröße (§ 18 SGB IV; in der Krankenversicherung gilt
# bundeseinheitlich der Westwert) und steuerlicher Freibetrag je Kind (§ 32 Abs. 6 Satz 1 und 2 EStG:
# Kinderfreibetrag und Freibetrag für Betreuung, Erziehung oder Ausbildung für beide Eltern). Abzug vom
# Familienbrutto: erster Angehöriger 15 %, jeder weitere 10 % der Bezugsgröße, jedes Kind der Freibetrag je Kind.
ZUZAHLUNG_WERTE: dict[int, dict[str, Any]] = {
    2021: {"bezugsgroesse": 39480, "kind": 8388, "quelle": "zz_freibetraege"},
    2022: {"bezugsgroesse": 39480, "kind": 8548, "quelle": "zz_freibetraege"},
    2023: {"bezugsgroesse": 40740, "kind": 8952, "quelle": "zz_freibetraege"},
    2024: {"bezugsgroesse": 42420, "kind": 9312, "quelle": "zz_freibetraege"},
    2025: {"bezugsgroesse": 44940, "kind": 9600, "quelle": "zz_freibetraege"},
    2026: {"bezugsgroesse": 47460, "kind": 9756, "quelle": "zz_freibetraege"},
    2027: {"bezugsgroesse": 49560, "kind": 10056, "quelle": "zz_2027",
           "vorbehalt": "Freibetrag je Kind 2027: vom Bundestag beschlossen (Jahressteuergesetz 2026), die "
                        "Zustimmung des Bundesrats am 18.12.2026 stand bei dieser Version noch aus.",
           "vorbehalt_quelle": "zz_kind_2027"},
}
# Zuzahlung je Leistung (§ 61 SGB V): 10 % des Preises zwischen Mindest- und Höchstbetrag (nie mehr als der Preis),
# Krankenhaus und stationäre Reha je Tag, Heilmittel und häusliche Krankenpflege 10 % plus ein Betrag je Verordnung.
ZUZAHLUNG_REGELN: dict[str, dict[str, Any]] = {
    "bis_2026": {"prozent": 10, "min": 5.0, "max": 10.0, "tag": 10.0, "verordnung": 10.0, "quelle": "zuzahlung"},
    "ab_2027": {"prozent": 10, "min": 7.5, "max": 15.0, "tag": 15.0, "verordnung": 15.0, "quelle": "zz_regeln_2027"},
}
KRANKENHAUS_TAGE_MAX = 28  # Zuzahlung im Krankenhaus für höchstens 28 Tage je Kalenderjahr
ZUZAHLUNG_STAND = "2026-12-16"
LEISTUNGSAUSKUNFT_TEXT = (
    "Die DAK stellt die Leistungsauskunft einmal jährlich in die ePA. Sie zeigt die abgerechneten Leistungen, "
    "behandelnden Personen und Diagnosen der letzten 10 Jahre. Die Übermittlung kann bis zu neun Monate dauern – "
    "die jüngsten Monate fehlen daher oft noch."
)
HINWEIS_ALLGEMEIN = (
    "Diagnosen in Abrechnungsdaten dienen der Abrechnung und sind nicht immer vollständig oder genau. Fehler lassen "
    "sich über die behandelnde Praxis korrigieren. Wirkstoffgruppen und Anwendungsgebiete sind allgemein – sie sagen "
    "nicht, warum ein Mittel verordnet wurde."
)
