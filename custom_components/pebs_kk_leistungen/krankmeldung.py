"""Krankmeldungen (Arbeitsunfähigkeitsbescheinigungen) und Listen von AU-Zeiten auslesen.

Eine AU-Bescheinigung (Muster 1) nennt „arbeitsunfähig seit“, „voraussichtlich arbeitsunfähig bis einschließlich
oder letzter Tag der Arbeitsunfähigkeit“ und „festgestellt am“, dazu Erst-/Folgebescheinigung und auf der Ausfertigung
für die Krankenkasse die Diagnosen. Eingescannte Bescheinigungen liefern oft nur ungeordnete Daten – dann gilt das
früheste Datum als Beginn und das späteste als Ende („unsicher“).

Steht im Dateinamen ein ausdrücklicher Zeitraum („AU 2025-03-10 bis 2025-03-14“), gilt er vor dem Text; ein einzelnes
Datum im Namen ist oft nur der Zeitpunkt des Scans und zählt nicht. Schreiben über eine Krankmeldung (z. B. der Kasse
zum Krankengeld) sind keine Bescheinigung: Anrede oder ein Titel wie „Informationen“, aber keine Felder des Vordrucks.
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
_TITEL_AU = re.compile(r"(?<![a-zäöü])(au|krankmeldung|krankschreibung|arbeitsunfähig\w*)(?![a-zäöü])", re.IGNORECASE)
# Brief statt Bescheinigung: Anrede/Grußformel bzw. ein Titel wie „Informationen zum Krankengeld“
_ANREDE = re.compile(r"Sehr\s+geehrte|Guten\s+Tag\b|freundlichen\s+Grü|Freundliche\s+Grü|Viele\s+Grü", re.IGNORECASE)
_TITEL_SCHREIBEN = re.compile(r"(?<![a-zäöü])(krankengeld\w*|information\w*|infos?|schreiben|brief|mitteilung|"
                              r"bescheid|antrag|fragebogen)(?![a-zäöü])", re.IGNORECASE)
# Felder, die nur der Vordruck (Muster 1, Ausdruck der eAU) hat – ein Brief über die Krankmeldung hat sie nicht
_VORDRUCK = re.compile(r"Krankenkasse\s+bzw\.?\s+Kostenträger|voraussichtlich\s+arbeitsunf[äa]hig|"
                       r"festgestellt\s+am\s*:?\s*\d|Ausfertigung\s+(?:zur\s+Vorlage|für\s+(?:Versicherte|den\s+"
                       r"Arbeitgeber|die\s+Krankenkasse))", re.IGNORECASE)
# Ausdrücklicher Zeitraum im Dateinamen
_TITEL_ISO_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})\s*(?:bis|–|—|-)\s*(\d{4})-(\d{2})-(\d{2})(?!\d)",
                            re.IGNORECASE)
_TITEL_ISO_BIS = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})\s*bis\s*(?:(\d{1,2})-)?(\d{1,2})(?!\d)(?![.:\-]\d)",
                            re.IGNORECASE)
_TITEL_PUNKT = re.compile(r"(?<![\d.])(\d{1,2})\.(\d{1,2})\.(\d{4})?\s*(?:bis|–|—|-)\s*(\d{1,2})\.(\d{1,2})\.(\d{4})"
                          r"(?!\d)", re.IGNORECASE)


def _ist_liste(text: str) -> bool:
    """Liste von AU-Zeiten (z. B. Bescheinigung der Kasse) mit mindestens einem Zeitraum."""
    return bool(_LISTE.search(text or "")) and bool(_PAAR.search(text or ""))


def ist_schreiben(text: str, titel: str = "") -> bool:
    """Brief über eine Krankmeldung (z. B. der Kasse zum Krankengeld) – keine Bescheinigung und keine AU-Liste."""
    t = (text or "")[:8000]
    if _VORDRUCK.search(t) or _ist_liste(t):
        return False
    if _ANREDE.search(t):
        return True
    ti = titel or ""
    return bool(_TITEL_SCHREIBEN.search(ti)) and not _TITEL_AU.search(ti)


def ist_krankmeldung(text: str, titel: str = "") -> bool:
    t = (text or "")[:8000].lower()
    if _ist_liste(text or ""):
        return True
    if ist_schreiben(text, titel):
        return False
    if "arbeitsunfähigkeitsbescheinigung" in t or "arbeitsunfähig seit" in t or "au-bescheinigung" in t:
        return True
    if _LISTE.search(text or ""):
        return True
    return bool(_TITEL_AU.search(titel or ""))


def titel_zeitraum(titel: str) -> tuple[str | None, str | None]:
    """Ausdrücklicher Zeitraum im Dateinamen: „2025-03-10 bis 2025-03-14“, „2025-03-10 bis 14“, „2025-03-28 bis
    04-02“ oder „10.03.2025 - 14.03.2025“. Ein einzelnes Datum (oft der Zeitpunkt des Scans) zählt nicht."""
    t = titel or ""
    m = _TITEL_ISO_ISO.search(t)
    if m:
        von, bis = zellen.iso(m[3], m[2], m[1]), zellen.iso(m[6], m[5], m[4])
    else:
        m = _TITEL_ISO_BIS.search(t)
        if m:
            von = zellen.iso(m[3], m[2], m[1])
            monat = int(m[4] or m[2])
            jahr = int(m[1]) + (1 if m[4] and monat < int(m[2]) else 0)
            bis = zellen.iso(m[5], monat, jahr)
            if von and bis and bis < von and not m[4]:  # „2025-03-30 bis 02“: der Tag im nächsten Monat
                monat2 = int(m[2]) % 12 + 1
                bis = zellen.iso(m[5], monat2, int(m[1]) + (1 if monat2 == 1 else 0))
        else:
            m = _TITEL_PUNKT.search(t)
            if not m:
                return None, None
            bis = zellen.iso(m[4], m[5], m[6])
            von = zellen.iso(m[1], m[2], m[3] or m[6])
            if von and bis and von > bis and not m[3]:  # „28.12. - 03.01.2026“
                von = zellen.iso(m[1], m[2], int(m[6]) - 1)
    if not von or not bis or bis < von or (date.fromisoformat(bis) - date.fromisoformat(von)).days > 366:
        return None, None
    return von, bis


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
    # Ausdrücklicher Zeitraum im Dateinamen hat Vorrang (das Gelesene bleibt zum Vergleich, wenn es abweicht)
    t_von, t_bis = titel_zeitraum(titel)
    if t_von and _plausibel(t_von, heute) and _plausibel(t_bis, heute):
        if k.get("von") and not k.get("unsicher") and (k["von"], k.get("bis") or k["von"]) != (t_von, t_bis):
            k["zeitraum_text"] = {"von": k["von"], "bis": k.get("bis") or k["von"]}
        k["von"], k["bis"] = t_von, t_bis
        k["zeitraum_aus"] = "dateiname"
        k["unsicher"] = False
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
