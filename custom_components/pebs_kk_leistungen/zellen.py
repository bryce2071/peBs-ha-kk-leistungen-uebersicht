"""Bausteine zum Auslesen: Datum, Beträge, Zellen zusammensetzen, Leistungserbringer, Diagnosen, Codes, Wirkstärken."""

from __future__ import annotations

import hashlib
import re
from datetime import date
from typing import Any

from . import wissen

DATUM_RE = re.compile(r"(?<![\d.])(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})(?![\d])")
ISO_RE = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
BETRAG_RE = re.compile(r"(-?\d{1,3}(?:\.\d{3})*,\d{2})\s*(?:€|EUR\b|Euro\b)")


def iso(tag: str | int, monat: str | int, jahr: str | int) -> str | None:
    try:
        j = int(jahr)
        if j < 100:
            j += 2000 if j <= (date.today().year % 100) + 1 else 1900
        return date(j, int(monat), int(tag)).isoformat()
    except (TypeError, ValueError):
        return None


def datum(text: str | None) -> str | None:
    """Erstes Datum im Text als ISO-Zeichenkette (auch „2026-02-24“)."""
    if not text:
        return None
    m = DATUM_RE.search(text)
    if m:
        return iso(m.group(1), m.group(2), m.group(3))
    m = ISO_RE.search(text)
    if m:
        return iso(m.group(3), m.group(2), m.group(1))
    return None


def alle_daten(text: str | None) -> list[str]:
    aus = []
    for m in DATUM_RE.finditer(text or ""):
        d = iso(m.group(1), m.group(2), m.group(3))
        if d:
            aus.append(d)
    return aus


def betrag(text: str | None) -> float | None:
    if not text:
        return None
    m = BETRAG_RE.search(text) or re.search(r"(-?\d{1,3}(?:\.\d{3})*,\d{2})", text)
    if not m:
        return None
    try:
        return float(m.group(1).replace(".", "").replace(",", "."))
    except ValueError:
        return None


def alle_betraege(text: str | None) -> list[float]:
    aus = []
    for m in BETRAG_RE.finditer(text or ""):
        try:
            aus.append(float(m.group(1).replace(".", "").replace(",", ".")))
        except ValueError:
            pass
    return aus


def zahl(text: str | None) -> float | None:
    try:
        return float(str(text).replace(",", "."))
    except (TypeError, ValueError):
        return None


def schluessel(*teile: Any) -> str:
    roh = "|".join(str(t if t is not None else "") for t in teile)
    return hashlib.sha1(roh.encode("utf-8")).hexdigest()[:14]


# ---------------------------------------------------------------- Zellen

_CODE_UMBRUCH = [
    # „(E10.“ + „30G)“ → „(E10.30G)“, „(J30.“ + „1)“ → „(J30.1)“
    (re.compile(r"\((([A-Z]\d{2})\.)\s+(\d{1,2}[A-Z]{0,2}[*†!+]?\))"), r"(\1\3"),
    # „(M54.“ + „99G)“
    (re.compile(r"\(([A-Z]\d{2})\s+\.(\d)"), r"(\1.\2"),
    # OPS „(9-500.“ + „1)“
    (re.compile(r"\((\d-\d{2,3}\.)\s+([0-9a-z]{1,2}\))"), r"(\1\2"),
    # „(06087048,“ + „1)“ hat schon ein Leerzeichen – passt
]


def codes_reparieren(text: str) -> str:
    for muster, ersatz in _CODE_UMBRUCH:
        text = muster.sub(ersatz, text)
    return text


_BINDEWOERTER = {"und", "oder", "bzw.", "sowie", "u."}


def zelle(zeilen: list[str]) -> str:
    """Zeilen einer Tabellenzelle zu einem Text: Trennstriche am Zeilenende bleiben ohne Leerzeichen
    („Muster-“ + „Stadt“), weiche Trennzeichen fallen weg, Codes über den Umbruch werden zusammengesetzt."""
    aus = ""
    for z in zeilen:
        z = re.sub(r"\s+", " ", (z or "").strip())
        if not z:
            continue
        if not aus:
            aus = z
        elif aus.endswith("­"):
            aus = aus[:-1] + z
        elif aus.endswith("-") and not aus.endswith(" -") and not aus.endswith("--"):
            erstes = z.split(" ", 1)[0]
            aus += (" " + z) if erstes.lower() in _BINDEWOERTER else z
        else:
            aus += " " + z
    return codes_reparieren(aus.replace("­", ""))


# ---------------------------------------------------------------- Zeitraum

def zeitraum(text: str | None) -> tuple[str | None, str | None]:
    """„23.07.2018 bis 27.07.2018“ → (von, bis); ein Datum → (von, None)."""
    d = alle_daten(text)
    if not d:
        return None, None
    return d[0], (d[1] if len(d) > 1 else None)


# ---------------------------------------------------------------- Leistungserbringer

_NR_KLAMMER = re.compile(r"\((\d{9})(?:\s*,\s*(\d{9}))?\)\s*$")
_NR_ENDE = re.compile(r",\s*(\d{9})(?:\s*,\s*(\d{9}))?\s*$")
_PLZ_ORT = re.compile(r"(?<!\d)(\d{5})\s+([A-ZÄÖÜ][^,()]*)")
_STRASSE = re.compile(r"\d+\s*[a-zA-Z]?(?:\s*[-/]\s*\d+\s*[a-zA-Z]?)?$")
_TITEL = re.compile(r"^(?:(?:prof|priv|doz|dr|med|dent|dipl|univ|pd)\.?\s*)+", re.IGNORECASE)


def name_kurz(name: str) -> str:
    """Name ohne Titel, klein, für den Vergleich („Dr. med. Max Muster“ → „max muster“)."""
    n = _TITEL.sub("", (name or "").strip())
    n = re.sub(r"[^a-zäöüß0-9 ]+", " ", n.lower())
    return re.sub(r"\s+", " ", n).strip()


def erbringer(text: str | None) -> dict[str, Any] | None:
    """„Dr. med. Max Muster, Hauptstr. 1, 12345 Musterstadt (123456700, 123456403)“ → Name, Adresse, Nummern."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    if not t:
        return None
    nummern: list[str] = []
    m = _NR_KLAMMER.search(t) or _NR_ENDE.search(t)
    if m:
        nummern = [g for g in m.groups() if g]
        t = t[: m.start()].strip().rstrip(",").strip()
    # weitere Nummern mitten im Text (z. B. IK in Klammern vor dem Ende)
    for extra in re.findall(r"\((\d{9})\)", t):
        if extra not in nummern:
            nummern.append(extra)
    t = re.sub(r"\s*\(\d{9}\)\s*", " ", t).strip()
    teile = [p.strip() for p in t.split(",") if p.strip()]
    name = teile[0] if teile else ""
    zusatz = []
    adresse = []
    for p in teile[1:]:
        if re.search(r"\d", p):
            adresse.append(p)
        else:
            zusatz.append(p)
    # Orte ohne Komma („12345 Musterstadt“) stecken in den Adressteilen
    plz = ort = ""
    for a in adresse:
        mo = _PLZ_ORT.search(a)
        if mo:
            plz, ort = mo.group(1), mo.group(2).strip()
    if not ort and zusatz and adresse and _STRASSE.search(adresse[-1] or ""):
        # „…, Hauptstr. 1, 12345“ + Ort als letzter Teil ohne Ziffern
        letzter = zusatz[-1]
        if letzter[:1].isupper() and len(letzter.split()) <= 3:
            ort = letzter
            zusatz = zusatz[:-1]
    lanr = next((n for n in nummern if wissen.lanr_gueltig(n)), None)
    andere = [n for n in nummern if n != lanr]
    fg = wissen.fachgruppe(lanr)
    aus: dict[str, Any] = {"name": name, "zusatz": ", ".join(zusatz), "adresse": ", ".join(adresse),
                           "plz": plz, "ort": ort, "lanr": lanr, "nr": andere[0] if andere else None,
                           "fach": fg[0] if fg else None, "fach_name": fg[1] if fg else None}
    aus["key"] = erbringer_schluessel(aus)
    return aus


def erbringer_schluessel(e: dict[str, Any]) -> str:
    if e.get("lanr"):
        return "lanr:" + e["lanr"]
    if e.get("nr"):
        return "nr:" + e["nr"]
    return "name:" + (name_kurz(e.get("name") or "") or "unbekannt")


# ---------------------------------------------------------------- Diagnosen

ICD = r"[A-Z]\d{2}(?:\.\d{1,2})?"
_DIAG = re.compile(r"\s*(.*?)\s*\((" + ICD + r")([GVAZ]?)([RLB]?)[*†!+]?\)\s*[,;]?", re.S)
_DIAG_KURZ = re.compile(r"(?<![A-Z0-9.])(" + ICD + r")\s?([GVAZ])?(?:\s([RLB]))?(?![A-Za-z0-9])")


def diagnosen(text: str | None, standard_sicherheit: str = "") -> list[dict[str, Any]]:
    """„Reine Hypercholesterinämie (E78.0G) Retinopathia diabetica (H36.0G)“ → Liste mit Code, Kennzeichen, Text."""
    aus = []
    for m in _DIAG.finditer(text or ""):
        t = re.sub(r"\s+", " ", m.group(1)).strip(" ,;")
        aus.append({"icd": m.group(2), "s": m.group(3) or standard_sicherheit, "seite": m.group(4) or "",
                    "t": t})
    return aus


def diagnosen_kurz(text: str | None) -> list[dict[str, Any]]:
    """Diagnosen ohne Text, z. B. aus der Patientenquittung: „E10.30 G“."""
    aus = []
    gesehen = set()
    for m in _DIAG_KURZ.finditer(text or ""):
        code = m.group(1)
        if code in gesehen or not re.match(r"[A-Z]\d{2}", code):
            continue
        gesehen.add(code)
        aus.append({"icd": code, "s": m.group(2) or "", "seite": m.group(3) or "", "t": ""})
    return aus


# ---------------------------------------------------------------- Leistungen mit Codes

_ZAHN = re.compile(r"\s*(.+?)\s*(?:\(([^()]{1,14})\))?,\s*([A-ZÄÖÜ]{2,5}),\s*\((\d+(?:[.,]\d+)?)\)\s*,?", re.S)
_OPS = re.compile(r"\s*(.+?)\s*\((\d-\d{2,3}(?:\.[0-9a-z]{1,2})?)\)\s*,?", re.S)
_KEIN_TEXT = re.compile(r"Kein Leistungstext vorhanden", re.IGNORECASE)
_ARZNEI = re.compile(r"\s*(.+?)\s*\((\d{7,8})\s*,\s*(\d+(?:[.,]\d+)?)\)\s*,?", re.S)
_HIMI = re.compile(r"\s*(.*?)\s*\((\d{10})\)(?:\s*,\s*(\d+(?:[.,]\d+)?))?\s*,?", re.S)


def zahn_leistungen(text: str | None) -> list[dict[str, Any]]:
    aus = []
    for m in _ZAHN.finditer(text or ""):
        aus.append({"t": re.sub(r"\s+", " ", m.group(1)).strip(" ,"), "code": (m.group(2) or "").strip(),
                    "art": m.group(3), "n": zahl(m.group(4)) or 1})
    return aus


def kh_leistungen(text: str | None) -> list[dict[str, Any]]:
    """Prozeduren im Krankenhaus; „Kein Leistungstext vorhanden“ zählt nur mit."""
    t = text or ""
    leer = len(_KEIN_TEXT.findall(t))
    rest = _KEIN_TEXT.sub(" ", t)
    aus = [{"t": re.sub(r"\s+", " ", m.group(1)).strip(" ,"), "code": m.group(2), "art": "OPS",
            "n": 1} for m in _OPS.finditer(rest)]
    if leer:
        aus.append({"t": "ohne Leistungstext", "code": "", "art": "", "n": leer})
    return aus


_NAME_ANFANG = re.compile(r"^[^A-Za-zÄÖÜäöü]+")


def arzneimittel(text: str | None) -> list[dict[str, Any]]:
    aus = []
    for m in _ARZNEI.finditer(text or ""):
        name = re.sub(r"\s+", " ", m.group(1)).strip(" ,")
        # Reste der vorigen Angabe („1.0) …“) gehören nicht zum Namen
        name = _NAME_ANFANG.sub("", name)
        aus.append({"name": name, "pzn": m.group(2).zfill(8), "n": zahl(m.group(3)) or 1})
    return aus


def hilfsmittel_leistungen(text: str | None) -> list[dict[str, Any]]:
    t = _KEIN_TEXT.sub(" ", text or "")
    aus = []
    for m in _HIMI.finditer(t):
        rest = re.sub(r"\b[A-Z]{0,3}\d{6,}\b", " ", m.group(1) or "")  # Liefer-/Referenznummern weglassen
        rest = re.sub(r"\s+", " ", rest).strip(" ,")
        g = wissen.hmv_gruppe(m.group(2))
        aus.append({"t": rest, "code": m.group(2), "art": "HMV", "n": zahl(m.group(3)) or 1,
                    "gruppe": g[0] if g else None, "gruppe_name": g[1] if g else None})
    return aus


# ---------------------------------------------------------------- Wirkstärke und Dosierung

_STAERKE = re.compile(
    r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*(MG|MCG|µG|UG|MIKROGRAMM|G|ML|I\.?E\.?|IE|E|%)(?:\s*/\s*(ML|G|H|24\s?H|DOSIS|HUB))?"
    r"(?![A-ZÄÖÜa-zäöü])", re.IGNORECASE)
_EINHEIT = {"mg": "mg", "mcg": "µg", "µg": "µg", "ug": "µg", "mikrogramm": "µg", "g": "g", "ml": "ml", "ie": "I.E.",
            "i.e.": "I.E.", "i.e": "I.E.", "ie.": "I.E.", "e": "E", "%": "%"}


def staerke(name: str | None, einheit_standard: str = "") -> dict[str, Any] | None:
    """Wirkstärke aus dem Namen: „IBUFLAM 600MG“ → 600 mg, „NOVORAPID 100E/ML“ → 100 E/ml,
    „L-THYROXIN 75“ (ohne Einheit) → 75 mit der üblichen Einheit des Wirkstoffs."""
    n = name or ""
    m = _STAERKE.search(n)
    if m:
        wert = zahl(m.group(1))
        einheit = _EINHEIT.get(m.group(2).lower(), m.group(2).lower())
        if m.group(3):
            einheit += "/" + m.group(3).lower().replace(" ", "")
        if wert is not None:
            return {"wert": wert, "einheit": einheit}
    # Zahl ohne Einheit („EFEROX 25 TAB“, „ATORVASTATIN RATIO 40 FTA“) – nur wenn die übliche Einheit des
    # Wirkstoffs bekannt ist, und nicht bei Packungsgrößen („100 ST“, „N3“)
    if not einheit_standard:
        return None
    for m2 in re.finditer(r"(?<![\w.,/])(\d{1,4}(?:[.,]\d{1,3})?)(?![\w.,/%])(?!\s*(?:ST|STK|STÜCK|STUECK|X)\b)", n,
                          re.IGNORECASE):
        wert = zahl(m2.group(1))
        if wert and wert >= 1:
            return {"wert": wert, "einheit": einheit_standard}
    return None


def staerke_text(s: dict[str, Any] | None) -> str:
    if not s:
        return ""
    w = s["wert"]
    w_txt = (f"{w:.3f}".rstrip("0").rstrip(".")).replace(".", ",")
    return f"{w_txt} {s['einheit']}".strip()


def in_einheit(wert: float, einheit: str, ziel: str) -> float | None:
    """mg ↔ µg ↔ g umrechnen; gleiche Einheit unverändert; sonst None."""
    if einheit == ziel:
        return wert
    faktor = {"g": 1_000_000.0, "mg": 1000.0, "µg": 1.0}
    if einheit in faktor and ziel in faktor:
        return wert * faktor[einheit] / faktor[ziel]
    return None


def dosierung(text: str | None) -> float | None:
    """Einheiten pro Tag aus „1-0-1“, „1-0-0-0“, „½-0-0“, „1x1“, „2x täglich 1“, „3 x 2“."""
    t = (text or "").lower().replace("½", "0.5").replace("¼", "0.25").replace("¾", "0.75").replace(",", ".")
    m = re.search(r"(?<![\d.])(\d+(?:\.\d+)?|1/2)\s*-\s*(\d+(?:\.\d+)?|1/2)\s*-\s*(\d+(?:\.\d+)?|1/2)"
                  r"(?:\s*-\s*(\d+(?:\.\d+)?|1/2))?(?![\d.])", t)
    if m:
        werte = [0.5 if g == "1/2" else float(g) for g in m.groups() if g is not None]
        return sum(werte)
    m = re.search(r"(\d+(?:\.\d+)?)\s*[x×]\s*(?:täglich|tgl\.?)?\s*(\d+(?:\.\d+)?)?", t)
    if m:
        mal = float(m.group(1))
        stueck = float(m.group(2)) if m.group(2) else 1.0
        return mal * stueck
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:mal|x)?\s*(?:täglich|tgl)", t)
    if m:
        return float(m.group(1))
    return None


# ---------------------------------------------------------------- Personen

_NAME_VORNAME = re.compile(r"Name,\s*Vorname:\s*([^,\n]+),\s*([^\n]+)")
_KVNR = re.compile(r"\b([A-Z])\s?(\d{3})\s?(\d{3})\s?(\d{3})\b")


def kvnr(text: str | None) -> str | None:
    """Versichertennummer (10 Zeichen, Buchstabe + 9 Ziffern), auch mit Leerzeichen geschrieben."""
    m = re.search(r"Versicherten(?:nummer|-?Nr\.?)\s*:?\s*([A-Z]\s?\d{3}\s?\d{3}\s?\d{3})", text or "")
    if m:
        return re.sub(r"\s", "", m.group(1))
    m = re.search(r"(?:EKVNR|KVNR)\D{0,60}?([A-Z]\d{9})", text or "", re.S)
    if m:
        return m.group(1)
    return None


def kvnr_maske(nr: str | None) -> str:
    return f"{nr[:2]}…{nr[-3:]}" if nr and len(nr) >= 6 else ""


def person_schluessel(kvnr_wert: str | None, name: str | None) -> str:
    if kvnr_wert:
        return "k" + hashlib.sha1(kvnr_wert.upper().encode()).hexdigest()[:10]
    n = re.sub(r"[^a-z0-9]+", "_", (name or "unbekannt").lower()).strip("_") or "unbekannt"
    return "n_" + n[:30]


def name_umdrehen(text: str) -> str:
    """„Muster, Max“ → „Max Muster“."""
    t = (text or "").strip()
    if "," in t:
        nach, vor = [x.strip() for x in t.split(",", 1)]
        return f"{vor} {nach}".strip()
    return t
