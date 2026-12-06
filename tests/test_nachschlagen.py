"""Nachschlagen unbekannter Mittel: Suchbegriffe, Wikipedia-Antworten, Zuordnung zu bekannten Wirkstoffen."""

import asyncio

from custom_components.pebs_kk_leistungen import nachschlagen

IBUPROFEN = {  # so liefert Wikipedia die Zusammenfassung nach einer Weiterleitung vom Handelsnamen (gekürzt)
    "type": "standard", "title": "Ibuprofen", "description": "chemische Verbindung",
    "extract": "Ibuprofen (von Isobutylphenylpropionsäure) ist ein Arzneistoff aus der Gruppe der nichtsteroidalen "
               "Antirheumatika, der gegen Schmerzen, Entzündungen und Fieber eingesetzt wird. Er wurde in den "
               "1960er-Jahren entwickelt.",
    "content_urls": {"desktop": {"page": "https://de.wikipedia.org/wiki/Ibuprofen"}},
}


def test_suchbegriffe():
    assert nachschlagen.suchbegriffe("BEISPIELFEN 600MG MUSTERPHARM") == ["Beispielfen"]
    assert nachschlagen.suchbegriffe("L-BEISPIELTHYROX HEXAL 100") == ["L-Beispielthyrox"]
    assert nachschlagen.suchbegriffe("RAMIPRIL-MUSTER 5MG") == ["Ramipril-Muster", "Ramipril"]
    assert nachschlagen.suchbegriffe("1.0) ASS 100") == []  # zu kurz
    assert nachschlagen.suchbegriffe("") == []


def test_erster_satz_ohne_klammern():
    satz = nachschlagen.erster_satz(IBUPROFEN["extract"])
    assert satz.startswith("Ibuprofen ist ein Arzneistoff") and satz.endswith("eingesetzt wird.")
    assert len(nachschlagen.erster_satz("Wort " * 100)) <= 242


def test_wikipedia_antwort_auswerten():
    erg = nachschlagen.auswerten(IBUPROFEN)
    assert erg["wirkstoff"] == "Ibuprofen" and erg["bekannt"] and erg["gruppe"]  # Angaben der Wirkstoffliste
    assert erg["url"] == "https://de.wikipedia.org/wiki/Ibuprofen"
    neu = {"type": "standard", "title": "Beispielin", "extract": "Beispielin ist ein Arzneistoff, der bei "
           "erfundenen Beschwerden eingesetzt wird. Mehr steht hier nicht."}
    erg = nachschlagen.auswerten(neu)
    assert erg["wirkstoff"] == "Beispielin" and not erg["bekannt"] and erg["anwendung"].endswith("eingesetzt wird.")
    ort = {"type": "standard", "title": "Beispielstadt", "extract": "Beispielstadt ist eine Stadt am Fluss."}
    assert nachschlagen.auswerten(ort) is None
    assert nachschlagen.auswerten({"type": "disambiguation", "title": "Beispiel"}) is None
    assert nachschlagen.auswerten(None) is None


def test_wikipedia_abfrage():
    gefragt = []

    async def abrufen(url):
        gefragt.append(url)
        return (404, None) if "Muster" in url else (200, IBUPROFEN)

    erg, fehler = asyncio.run(nachschlagen.wikipedia(abrufen, "IBUPROFEN-MUSTER 400"))
    assert fehler is None and erg["wirkstoff"] == "Ibuprofen"
    assert gefragt == [nachschlagen.WIKIPEDIA.format("Ibuprofen-Muster"), nachschlagen.WIKIPEDIA.format("Ibuprofen")]

    async def gestoert(_url):
        return 503, None

    assert asyncio.run(nachschlagen.wikipedia(gestoert, "BEISPIELFEN")) == (None, "Wikipedia antwortet mit 503")
