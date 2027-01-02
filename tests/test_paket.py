"""Paket: Versionsnummern gleich, Dienste übersetzt, Übersetzungen gleich aufgebaut, Karte vorhanden."""

import json
import re

import yaml
from conftest import PAKET

KARTE = PAKET / "frontend" / "pebs-kk-leistungen-karte.js"


def test_versionen_gleich():
    manifest = json.loads((PAKET / "manifest.json").read_text())["version"]
    const = re.search(r'^VERSION = "([^"]+)"', (PAKET / "const.py").read_text(), re.M).group(1)
    js = re.search(r'const VERSION = "([^"]+)"', KARTE.read_text()).group(1)
    assert manifest == const == js


def test_dienste_uebersetzt_und_angemeldet():
    dienste = yaml.safe_load((PAKET / "services.yaml").read_text())
    const = (PAKET / "const.py").read_text()
    angemeldet = set(re.findall(r'^DIENST_\w+ = "(\w+)"', const, re.M))
    assert angemeldet == set(dienste)
    for sprache in ("de", "en"):
        t = json.loads((PAKET / "translations" / f"{sprache}.json").read_text())
        for name, inhalt in dienste.items():
            assert name in t["services"], (sprache, name)
            for feld in ((inhalt or {}).get("fields") or {}):
                assert feld in t["services"][name]["fields"], (sprache, name, feld)


def test_uebersetzungen_gleiche_schluessel():
    def schluessel(d, p=""):
        aus = set()
        for k, v in d.items():
            aus.add(p + k)
            if isinstance(v, dict):
                aus |= schluessel(v, p + k + ".")
        return aus

    de = json.loads((PAKET / "translations" / "de.json").read_text())
    en = json.loads((PAKET / "translations" / "en.json").read_text())
    assert schluessel(de) == schluessel(en)


def test_keine_platzhalter_in_uebersetzungen():
    """hassfest liest {…} als Platzhalter – in Beschreibungen keine geschweiften Klammern."""

    def texte(x):
        if isinstance(x, dict):
            for v in x.values():
                yield from texte(v)
        elif isinstance(x, str):
            yield x

    for sprache in ("de", "en"):
        t = json.loads((PAKET / "translations" / f"{sprache}.json").read_text())
        assert not [s for s in texte(t) if "{" in s or "}" in s], sprache


def test_auswahllisten_uebersetzt():
    dienste = yaml.safe_load((PAKET / "services.yaml").read_text())
    for sprache in ("de", "en"):
        t = json.loads((PAKET / "translations" / f"{sprache}.json").read_text())
        for inhalt in dienste.values():
            for feld in ((inhalt or {}).get("fields") or {}).values():
                sel = (feld.get("selector") or {}).get("select")
                if sel and sel.get("translation_key"):
                    optionen = t["selector"][sel["translation_key"]]["options"]
                    assert set(sel["options"]) <= set(optionen), (sprache, sel["translation_key"])


def test_karte_und_symbole_vorhanden():
    text = KARTE.read_text()
    assert 'customElements.define("pebs-kk-leistungen-karte"' in text
    assert "pebs_kk_leistungen/daten" in text
    for name in ("icon.png", "icon@2x.png"):
        assert (PAKET / "brand" / name).stat().st_size > 1000


def test_manifest():
    m = json.loads((PAKET / "manifest.json").read_text())
    assert m["domain"] == "pebs_kk_leistungen" and m["name"].startswith("peBs ")
    assert m["config_flow"] and m["single_config_entry"]
    assert "websocket_api" in m["dependencies"] and "http" in m["dependencies"]


def test_hinweis_zustaende_in_karte_und_dienst_gleich():
    """ab 1.14.0: Karte, Dienst und hinweise.py kennen dieselben Zustände (wie „Zu tun“ im peBs Assistenten)."""
    from custom_components.pebs_kk_leistungen import hinweise

    text = KARTE.read_text()
    liste = re.search(r"const AUFGABE_STATUS = (\[.*?\]\]);", text).group(1)
    paare = re.findall(r'\["(\w+)", "([^"]+)"\]', liste)
    assert tuple(k for k, _ in paare) == hinweise.STATUS
    assert all(hinweise.STATUS_TEXT[k] == v for k, v in paare)
    abschluss = re.search(r"const STATUS_ABSCHLUSS = \[(.*?)\];", text).group(1)
    assert tuple(re.findall(r'"(\w+)"', abschluss)) == hinweise.ABSCHLUSS
    dienste = yaml.safe_load((PAKET / "services.yaml").read_text())
    optionen = dienste["hinweis_antwort"]["fields"]["status"]["selector"]["select"]["options"]
    assert set(optionen) == {*hinweise.STATUS, "spaeter"}


def test_pdfjs_kein_zweite_versionsnummer():
    """Die Release-Action liest das erste „…VERSION = "x.y.z"“ der Karte – pdf.js heißt deshalb PDFJS_STAND."""
    text = KARTE.read_text()
    treffer = re.findall(r"""\b[A-Z_]*VERSION\s*=\s*["'](\d+\.\d+\.\d+[^"']*)["']""", text)
    assert len(set(treffer)) == 1


def test_vorschau_haengt_nicht():
    """Dokumente kommen nur über den Baustein PebsLaden (Zeitgrenze, neuer Versuch, „Neu laden“) – nie mit eigenem fetch,
    das hängen bleiben kann (Anlass 2.1.2027: „Wird geladen …“ blieb stehen)."""
    karte = KARTE.read_text(encoding="utf-8")
    assert karte.count("getDocument(") == 1 and karte.count("await fetch(s.path") == 1
    assert "await PebsLaden.los(" in karte and "PebsLaden.stopp(" in karte
