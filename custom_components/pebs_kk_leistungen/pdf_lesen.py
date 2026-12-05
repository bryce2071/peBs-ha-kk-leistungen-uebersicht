"""PDF lesen: einfacher Text und Textstücke mit Position (für Tabellen mit mehrzeiligen Zellen).

Die Leistungsauskunft ist eine Tabelle, deren Zellen über mehrere Zeilen gehen. Der einfache Text vermischt die
Spalten Zeile für Zeile; mit den Positionen lassen sich die Spalten sauber trennen.
"""

from __future__ import annotations

import logging
import math
import re
from io import BytesIO
from typing import Any

_LOGGER = logging.getLogger(__name__)
MAX_SEITEN = 250


def ist_pdf(daten: bytes | None) -> bool:
    return bool(daten) and daten[:1024].lstrip().startswith(b"%PDF")


def _leser(daten: bytes) -> Any:
    import pypdf  # noqa: PLC0415 – erst bei Bedarf laden

    leser = pypdf.PdfReader(BytesIO(daten))
    if leser.is_encrypted:
        try:
            leser.decrypt("")
        except Exception as err:  # noqa: BLE001
            raise ValueError("PDF ist mit Passwort geschützt") from err
    return leser


def text(daten: bytes, max_seiten: int = MAX_SEITEN) -> str:
    """Einfacher Text aller Seiten (gescannte Seiten ohne Textebene bleiben leer)."""
    try:
        leser = _leser(daten)
    except Exception as err:  # noqa: BLE001 – kaputte PDFs sollen den Lauf nicht abbrechen
        _LOGGER.debug("PDF nicht lesbar: %s", err)
        return ""
    teile = []
    for seite in leser.pages[:max_seiten]:
        try:
            teile.append(seite.extract_text() or "")
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Seite nicht lesbar: %s", err)
            teile.append("")
    return "\n".join(teile)


def seiten(daten: bytes, max_seiten: int = MAX_SEITEN) -> list[dict[str, Any]]:
    """Je Seite Breite, Höhe und Textstücke {x, y (von oben), t, h}, sortiert nach Zeile und Spalte."""
    leser = _leser(daten)
    aus: list[dict[str, Any]] = []
    for nr, seite in enumerate(leser.pages[:max_seiten], 1):
        try:
            if int(seite.get("/Rotate") or 0) % 360:
                seite.transfer_rotation_to_content()
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Drehung von Seite %s nicht übernommen: %s", nr, err)
        box = seite.mediabox
        breite, hoehe = float(box.width), float(box.height)
        x0, y0 = float(box.left), float(box.bottom)
        teile: list[dict[str, Any]] = []

        def besucher(t: str, cm: list[float], tm: list[float], _schrift: Any, groesse: float) -> None:
            if not t or not t.strip():
                return
            # Gesamtmatrix tm × cm: Position und senkrechte Skalierung
            e = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            f = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            c = tm[2] * cm[0] + tm[3] * cm[2]
            d = tm[2] * cm[1] + tm[3] * cm[3]
            h = abs(float(groesse or 0)) * (math.hypot(c, d) or 1.0)
            if h <= 0:
                h = 9.0
            for i, stueck in enumerate(t.split("\n")):
                if stueck.strip():
                    teile.append({"x": round(e - x0, 2), "y": round(hoehe - (f - y0) + i * h * 1.2, 2),
                                  "t": re.sub(r"\s+", " ", stueck.replace(" ", " ")).strip(),
                                  "h": round(h, 2)})

        try:
            seite.extract_text(visitor_text=besucher)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Positionen von Seite %s nicht lesbar: %s", nr, err)
        teile.sort(key=lambda s: (s["y"], s["x"]))
        aus.append({"nr": nr, "breite": breite, "hoehe": hoehe, "teile": teile})
    return aus


def zeilen(teile: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Textstücke zu Zeilen gruppieren (gleiche Höhe ± Toleranz); innerhalb der Zeile nach x sortiert."""
    if not teile:
        return []
    hoehen = sorted(s["h"] for s in teile if s.get("h"))
    median = hoehen[len(hoehen) // 2] if hoehen else 9.0
    toleranz = max(1.2, median * 0.4)
    aus: list[dict[str, Any]] = []
    for s in sorted(teile, key=lambda s: (s["y"], s["x"])):
        if aus and abs(s["y"] - aus[-1]["y"]) <= toleranz:
            aus[-1]["teile"].append(s)
        else:
            aus.append({"y": s["y"], "teile": [s]})
    for z in aus:
        z["teile"].sort(key=lambda s: s["x"])
        z["text"] = " ".join(s["t"] for s in z["teile"]).strip()
    return aus


def zusammensetzen(teile: list[dict[str, Any]]) -> str:
    """Stücke einer Zeile innerhalb einer Spalte verbinden (Einzelzeichen-PDFs ohne Leerzeichen dazwischen)."""
    if not teile:
        return ""
    teile = sorted(teile, key=lambda s: s["x"])
    aus = teile[0]["t"]
    ende = teile[0]["x"] + len(teile[0]["t"]) * teile[0]["h"] * 0.5
    for s in teile[1:]:
        luecke = s["x"] - ende
        aus += ("" if luecke < s["h"] * 0.15 and len(s["t"]) <= 2 else " ") + s["t"]
        ende = s["x"] + len(s["t"]) * s["h"] * 0.5
    return re.sub(r"\s+", " ", aus).strip()
