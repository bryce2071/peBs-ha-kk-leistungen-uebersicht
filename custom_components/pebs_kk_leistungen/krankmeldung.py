"""Krankmeldungen (Arbeitsunfähigkeitsbescheinigungen) und Listen von AU-Zeiten auslesen.

Eine AU-Bescheinigung (Muster 1) nennt „arbeitsunfähig seit“, „voraussichtlich arbeitsunfähig bis einschließlich
oder letzter Tag der Arbeitsunfähigkeit“ und „festgestellt am“, dazu Erst-/Folgebescheinigung und auf der Ausfertigung
für die Krankenkasse die Diagnosen. Eingescannte Bescheinigungen liefern oft nur ungeordnete Daten – dann gilt das
früheste Datum als Beginn und das späteste als Ende („unsicher“).
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from . import zellen

_D = r"(\d{1,2}\.\d{1,2}\.\d{2,4}|\d{2}\s?\d{2}\s?\d{2,4})"
_SEIT = re.compile(r"arbeitsunf[äa]hig\s+seit\D{0,40}?" + _D, re.IGNORECASE)
_BIS = re.compile(r"(?:arbeitsunf[äa]hig\s+bis(?:\s+einschlie(?:ß|ss)lich)?|letzte[rn]?\s+Tag\s+der\s+"
                  r"Arbeitsunf[äa]higkeit)\D{0,60}?" + _D, re.IGNORECASE)
_FESTGESTELLT = re.compile(r"festgestellt\s+am\D{0,30}?" + _D, re.IGNORECASE)
_LISTE = re.compile(r"Arbeitsunf[äa]higkeitszeiten|Zeiten der Arbeitsunf[äa]higkeit|Bescheinigung über "
                    r"Arbeitsunf[äa]higkeit", re.IGNORECASE)
_PAAR = re.compile(r"(\d{1,2}\.\d{1,2}\.\d{4})\s*(?:bis|-|–|—)\s*(\d{1,2}\.\d{1,2}\.\d{4})")
_MARKE = r"[xX☒✓✔■●]"


def ist_krankmeldung(text: str, titel: str = "") -> bool:
    t = (text or "")[:8000].lower()
    ti = (titel or "").lower()
    if "arbeitsunfähigkeitsbescheinigung" in t or "arbeitsunfähig seit" in t or "au-bescheinigung" in t:
        return True
    if _LISTE.search(text or ""):
        return True
    return bool(re.search(r"(?<![a-zäöü])(au|krankmeldung|krankschreibung|arbeitsunfähig\w*)(?![a-zäöü])", ti))


def _iso(roh: str) -> str | None:
    roh = roh.strip()
    if "." in roh:
        return zellen.datum(roh)
    ziffern = re.sub(r"\s", "", roh)
    if len(ziffern) == 6:
        return zellen.iso(ziffern[:2], ziffern[2:4], ziffern[4:])
    if len(ziffern) == 8:
        return zellen.iso(ziffern[:2], ziffern[2:4], ziffern[4:])
    return None


def _plausibel(d: str | None, heute: str) -> bool:
    if not d:
        return False
    return "1990-01-01" <= d <= str(int(heute[:4]) + 1) + heute[4:]


def lesen(text: str, titel: str = "", heute: str | None = None) -> list[dict[str, Any]]:
    """Eine oder mehrere Krankmeldungen aus Text und Titel."""
    heute = heute or date.today().isoformat()
    t = text or ""
    if _LISTE.search(t) and len(_PAAR.findall(t)) >= 1 and "arbeitsunfähig seit" not in t.lower():
        aus = []
        for a, b in _PAAR.findall(t):
            von, bis = zellen.datum(a), zellen.datum(b)
            if _plausibel(von, heute) and _plausibel(bis, heute) and von <= bis:
                aus.append({"von": von, "bis": bis, "art": "", "quelle_art": "au_liste", "unsicher": False})
        if aus:
            return aus
    k: dict[str, Any] = {"quelle_art": "au", "art": "", "arbeitsunfall": False, "unsicher": False}
    m = _SEIT.search(t)
    if m:
        k["von"] = _iso(m.group(1))
    m = _BIS.search(t)
    if m:
        k["bis"] = _iso(m.group(1))
    m = _FESTGESTELLT.search(t)
    if m:
        k["festgestellt"] = _iso(m.group(1))
    if re.search(_MARKE + r"\s*Folgebescheinigung", t):
        k["art"] = "folge"
    elif re.search(_MARKE + r"\s*Erstbescheinigung", t):
        k["art"] = "erst"
    elif "Folgebescheinigung" in t and "Erstbescheinigung" not in t:
        k["art"] = "folge"
    elif "Erstbescheinigung" in t and "Folgebescheinigung" not in t:
        k["art"] = "erst"
    if re.search(_MARKE + r"\s*Arbeitsunfall", t):
        k["arbeitsunfall"] = True
    # Ohne Beschriftung: früheste und späteste plausible Datumsangabe
    if not k.get("von") or not k.get("bis"):
        daten = sorted({d for d in zellen.alle_daten(t) if _plausibel(d, heute)})
        if daten:
            k.setdefault("von", daten[0])
            if not k.get("bis"):
                spaetere = [d for d in daten if d >= k["von"] and (date.fromisoformat(d) -
                                                                    date.fromisoformat(k["von"])).days <= 366]
                k["bis"] = spaetere[-1] if spaetere else k["von"]
            k["unsicher"] = True
    # Titel wie „AU 2023-11-29 bis 30“ oder „Krankmeldung 29.11.2023 - 30.11.2023“
    if not k.get("von") or not _plausibel(k.get("von"), heute):
        von, bis = _aus_titel(titel)
        if von:
            k["von"], k["bis"] = von, bis or von
            k["unsicher"] = True
    if not k.get("von"):
        return []
    if not k.get("bis") or k["bis"] < k["von"]:
        k["bis"] = k["von"]
    if k.get("festgestellt") and not (k["von"] >= k["festgestellt"] or (
            date.fromisoformat(k["von"]) - date.fromisoformat(k["festgestellt"])).days > -40):
        k.pop("festgestellt")
    diag = [d for d in zellen.diagnosen_kurz(t) if re.fullmatch(r"[A-TV-Z]\d{2}(\.\d{1,2})?", d["icd"])]
    if diag:
        k["diagnosen"] = diag[:6]
    return [k]


def _aus_titel(titel: str) -> tuple[str | None, str | None]:
    t = titel or ""
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})(?:\s*(?:bis|-|–)\s*(?:(\d{4})-(\d{2})-)?(\d{1,2}))?", t)
    if m:
        von = zellen.iso(m.group(3), m.group(2), m.group(1))
        if m.group(6):
            jahr = m.group(4) or m.group(1)
            monat = m.group(5) or m.group(2)
            bis = zellen.iso(m.group(6), monat, jahr)
            if bis and von and bis < von and not m.group(5):
                monat2 = int(monat) % 12 + 1
                bis = zellen.iso(m.group(6), monat2, int(jahr) + (1 if monat2 == 1 else 0))
            return von, bis
        return von, None
    d = zellen.alle_daten(t)
    if d:
        return d[0], d[1] if len(d) > 1 else None
    return None, None
