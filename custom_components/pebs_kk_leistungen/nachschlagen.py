"""Unbekannte Arzneimittel nachschlagen – bei Wikipedia (ohne Konto) oder über eine KI-Aufgabe in Home Assistant.

Hinaus geht nur der Handelsname eines Mittels (z. B. „Ibuflam“) – nie Namen, Diagnosen, Daten oder Mengen.
Führt der Name bei Wikipedia zu einem Wirkstoff, den die eingebaute Wirkstoffliste kennt, gelten deren Angaben
(Gruppe, Anwendung); sonst der erste Satz des Artikels mit Verweis auf die Quelle.
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import quote

from . import wissen

WIKIPEDIA = "https://de.wikipedia.org/api/rest_v1/page/summary/{}?redirect=true"
QUELLE_WIKIPEDIA = "wikipedia"
QUELLE_KI = "ki"
NOCHMAL_NACH_TAGEN = 30  # nicht gefundene Mittel nach so vielen Tagen erneut nachschlagen

# Woran ein Artikel über ein Arzneimittel oder einen Wirkstoff zu erkennen ist (statt über einen Ort, eine Firma …)
_ARZNEI = re.compile(
    r"Arzneistoff|Wirkstoff|Arzneimittel|Medikament|Präparat|Handelsname|Fertigarzneimittel|Antibiotik|Analgetik|"
    r"Antirheumatik|Antidepressiv|Antihypertensiv|Hormon|Impfstoff|Vitamin|Insulin|Antikoagul|Statin|Betablocker|"
    r"Diuretik|Antiepilept|Antihistamin|Kortikoid|Corticoid|Protonenpumpen|Zytostatik|Psychopharmak|Opioid|"
    r"Augentropfen|Nasenspray|Salbe", re.IGNORECASE)

Abrufen = Callable[[str], Awaitable[tuple[int, Any]]]


def _gross(wort: str) -> str:
    return "-".join(t[:1].upper() + t[1:].lower() for t in wort.split("-"))


def suchbegriffe(name: str) -> list[str]:
    """Begriffe, unter denen ein Mittel bei Wikipedia stehen könnte – der Handelsname vorne im Namen.

    „IBUFLAM 600MG LICHTENSTEIN“ → ["Ibuflam"], „L-THYROX HEXAL 100“ → ["L-Thyrox"],
    „RAMIPRIL-RATIOPHARM 5MG“ → ["Ramipril-Ratiopharm", "Ramipril"].
    """
    woerter = re.findall(r"[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß\-]*", name or "")
    if not woerter:
        return []
    erstes = woerter[0].strip("-")
    aus = []
    if len(erstes.replace("-", "")) >= 4:
        aus.append(_gross(erstes))
    teil = erstes.split("-")[0]
    if teil != erstes and len(teil) >= 4:
        aus.append(_gross(teil))
    return list(dict.fromkeys(aus))


def erster_satz(text: str, laenge: int = 240) -> str:
    """Erster Satz eines Artikels ohne Klammern (Aussprache, Herkunft, Summenformel), höchstens laenge Zeichen."""
    t = text or ""
    for _ in range(3):
        t = re.sub(r"\s*\([^()]*\)", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    m = re.match(r"(.{30,}?[.!?])\s+(?=[A-ZÄÖÜ])", t)
    satz = m.group(1) if m else t
    if len(satz) > laenge:
        satz = satz[:laenge].rsplit(" ", 1)[0].rstrip(",;:") + " …"
    return satz


def auswerten(antwort: Any) -> dict[str, Any] | None:
    """Zusammenfassung eines Wikipedia-Artikels → {wirkstoff, gruppe, anwendung, url, bekannt} oder None."""
    if not isinstance(antwort, dict) or antwort.get("type") != "standard":
        return None  # nicht gefunden oder Begriffsklärung
    titel = str(antwort.get("title") or "").strip()
    auszug = str(antwort.get("extract") or "")
    if not titel or not _ARZNEI.search(f"{antwort.get('description') or ''} {auszug[:600]}"):
        return None
    info = wissen.wirkstoff_finden(titel)
    url = str(((antwort.get("content_urls") or {}).get("desktop") or {}).get("page") or "")
    return {"wirkstoff": info["wirkstoff"] if info else titel[:80], "gruppe": info["gruppe_name"] if info else "",
            "anwendung": erster_satz(auszug), "url": url if url.startswith("https://") else "",
            "bekannt": bool(info)}


async def wikipedia(abrufen: Abrufen, name: str) -> tuple[dict[str, Any] | None, str | None]:
    """Ein Mittel bei Wikipedia nachschlagen. abrufen(url) liefert (HTTP-Status, JSON).

    Rückgabe: (Ergebnis oder None, Fehlermeldung oder None). „Nicht gefunden“ ist kein Fehler.
    """
    for begriff in suchbegriffe(name):
        status, daten = await abrufen(WIKIPEDIA.format(quote(begriff.replace(" ", "_"), safe="")))
        if status == 404:
            continue
        if status != 200:
            return None, f"Wikipedia antwortet mit {status}"
        ergebnis = auswerten(daten)
        if ergebnis:
            return ergebnis, None
    return None, None
