"""Bausteine: Datum, Zellen, Leistungserbringer, Diagnosen, Codes, Wirkstärke, Dosierung."""

from custom_components.pebs_kk_leistungen import wissen, zellen


def test_datum_und_betrag():
    assert zellen.datum("am 24.02.2026") == "2026-02-24"
    assert zellen.datum("2026-02-24 08-57") == "2026-02-24"
    assert zellen.datum("29.11.23") == "2023-11-29"
    assert zellen.alle_daten("01.01.2016 bis 03.04.2026") == ["2016-01-01", "2026-04-03"]
    assert zellen.betrag("Gesamtkosten 5.998,87 €") == 5998.87
    assert zellen.alle_betraege("199,28 € 10,00 €") == [199.28, 10.0]


def test_zelle_zusammensetzen():
    assert zellen.zelle(["Lindenweg 7, 12345 Muster-", "Stadt, 1"]) == "Lindenweg 7, 12345 Muster-Stadt, 1"
    assert zellen.zelle(["Einfache Aktivitäts-", "und Aufmerksamkeitsstörung"]) == "Einfache Aktivitäts- und Aufmerksamkeitsstörung"
    assert zellen.zelle(["Allergische Rhinopathie durch Pollen (J30.", "1G)"]) == "Allergische Rhinopathie durch Pollen (J30.1G)"
    assert zellen.zelle(["Laparoskopisch (5-470.", "11)"]) == "Laparoskopisch (5-470.11)"
    assert zellen.zelle(["Krankheitszust\u00e4n\u00ad", "den"]) == "Krankheitszust\u00e4nden"


def test_lanr_und_fachgruppe():
    assert wissen.lanr_gueltig("123456603")
    assert not wissen.lanr_gueltig("521234500")
    assert wissen.fachgruppe("456789928") == ("28", "Kardiologie")
    assert wissen.fachgruppe("345678810")[1] == "Orthopädie und Unfallchirurgie"


def test_erbringer():
    e = zellen.erbringer("Dr. med. Erika Beispiel, Lindenweg 3, 12345 Musterstadt (521234500, 123456603)")
    assert e["name"] == "Dr. med. Erika Beispiel" and e["lanr"] == "123456603" and e["nr"] == "521234500"
    assert e["ort"] == "Musterstadt" and e["plz"] == "12345" and e["fach"] == "03" and e["key"] == "lanr:123456603"
    v = zellen.erbringer("Dr. med. Erika Beispiel, Lindenweg 3, 12345 Musterstadt, 123456603, 521234500")
    assert v["lanr"] == "123456603" and v["key"] == e["key"]
    a = zellen.erbringer("Sanitätshaus Beispiel GmbH, sonstiger Hilfsmittellieferant, Hauptstraße 5, 12345 Musterstadt "
                         "(591234567)")
    assert a["name"] == "Sanitätshaus Beispiel GmbH" and a["zusatz"] == "sonstiger Hilfsmittellieferant"
    assert a["nr"] == "591234567" and a["ort"] == "Musterstadt"


def test_diagnosen():
    d = zellen.diagnosen("Essentielle (primäre) Hypertonie: Ohne Angabe (I10.90G) Periphere Netzhautdegeneration "
                         "(H35.4AB) Sonstige Meniskusschädigungen (M23.39VL) Akute Appendizitis (K35.8)")
    assert [(x["icd"], x["s"], x["seite"]) for x in d] == [("I10.90", "G", ""), ("H35.4", "A", "B"),
                                                         ("M23.39", "V", "L"), ("K35.8", "", "")]
    assert d[0]["t"] == "Essentielle (primäre) Hypertonie: Ohne Angabe"
    k = zellen.diagnosen_kurz("Chronikerpauschale A09.9 G 161,88 € I10.91 G UUU")
    assert [(x["icd"], x["s"]) for x in k] == [("A09.9", "G"), ("I10.91", "G")]


def test_codes():
    z = zellen.zahn_leistungen("Entfernen harter Zahnbelege, je Sitzung (107), BKC, (1) Eingehende Untersuchung "
                               "zur Feststellung von Zahn-, Mund- und Kieferkrankheiten einschließlich Beratung (01), "
                               "BKC, (1) Behandlung überempfindlicher Zähne, für jede Sitzung, BKC, (1.0)")
    assert [(x["code"], x["n"]) for x in z] == [("107", 1), ("01", 1), ("", 1)]
    assert z[2]["t"] == "Behandlung überempfindlicher Zähne, für jede Sitzung"
    kh = zellen.kh_leistungen("Kein Leistungstext vorhanden Appendektomie: Laparoskopisch (5-470.11)")
    assert kh[0]["code"] == "5-470.11" and kh[-1]["n"] == 1
    a = zellen.arzneimittel("IBUPROFEN AL 600MG (01234567, 1) RAMIPRIL BEISPIEL 5MG (07654321, 2)")
    assert [(x["name"], x["pzn"], x["n"]) for x in a] == [("IBUPROFEN AL 600MG", "01234567", 1),
                                                          ("RAMIPRIL BEISPIEL 5MG", "07654321", 2)]
    h = zellen.hilfsmittel_leistungen("Kein Leistungstext vorhanden (2199990000) AB1234567 00000000000000000001 "
                                      "(1799991000), 6")
    assert [(x["code"], x["n"], x["gruppe"]) for x in h] == [("2199990000", 1, "21"), ("1799991000", 6, "17")]
    assert h[0]["gruppe_name"] == "Messgeräte für Körperzustände/-funktionen" and h[1]["t"] == ""


def test_staerke_und_dosierung():
    assert zellen.staerke("IBUFLAM 600MG LICHTENSTEIN") == {"wert": 600, "einheit": "mg"}
    assert zellen.staerke("NOVAMINSULFON LICHTEN500MG") == {"wert": 500, "einheit": "mg"}
    assert zellen.staerke("NOVORAPID 100E/ML") == {"wert": 100, "einheit": "E/ml"}
    assert zellen.staerke("L-THYROXIN 75 HEXAL", "µg") == {"wert": 75, "einheit": "µg"}
    assert zellen.staerke("L-THYROXIN 75 HEXAL") is None
    assert zellen.staerke("VERBANDPAECKCHEN 50 ST", "") is None
    assert zellen.staerke_text({"wert": 2.5, "einheit": "mg"}) == "2,5 mg"
    assert zellen.in_einheit(0.1, "mg", "µg") == 100
    assert zellen.dosierung("1-0-1") == 2 and zellen.dosierung("½-0-0") == 0.5 and zellen.dosierung("1x1") == 1
    assert zellen.dosierung("2x täglich 1") == 2 and zellen.dosierung("1-0-0-0") == 1 and zellen.dosierung("Dj") is None


def test_person_und_kvnr():
    assert zellen.kvnr("Versichertennummer: X123456789") == "X123456789"
    assert zellen.kvnr("Versicherten-Nr. X 123 456 789") == "X123456789"
    assert zellen.kvnr_maske("X123456789") == "X1…789"
    assert zellen.person_schluessel("X123456789", "egal") == zellen.person_schluessel("X123456789", None)
    assert zellen.name_umdrehen("Muster, Max") == "Max Muster"


def test_arzneimittelname_ohne_reste_davor():
    assert zellen.arzneimittel("1.0) RAMIPRIL BEISPIEL 5MG (07654321, 2)") == [
        {"name": "RAMIPRIL BEISPIEL 5MG", "pzn": "07654321", "n": 2}]
