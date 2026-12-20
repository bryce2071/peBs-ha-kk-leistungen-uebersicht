"""Wo stehen die Karten anderer peBs-Integrationen in den Dashboards? (ab 1.14.0)

Für die Links unter den Hinweisen: „In peBs Kontoauszüge ansehen“ (Karte ``custom:pebs-kontoauszuege-karte``, Sprung
mit ``?pebs_suche=``) und „Zu überweisen öffnen“ (Karte ``custom:pebs-zahlungen-karte`` des peBs Assistenten). Gesucht
wird wie im peBs Assistenten (``posteingang.orte_laden``): erste Ansicht, in der der Kartentyp vorkommt – auch in
Abschnitten, Stapeln und bedingten Karten. Ohne Fundstelle fehlt der Link.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any

_LOGGER = logging.getLogger(__name__)

KARTEN = {"kontoauszuege": "pebs-kontoauszuege-karte", "zahlungen": "pebs-zahlungen-karte"}


def kartentypen(knoten: Any, tiefe: int = 0) -> Iterator[str]:
    """Typen aller Karten unter einer Ansicht."""
    if tiefe > 10:
        return
    if isinstance(knoten, list):
        for x in knoten:
            yield from kartentypen(x, tiefe + 1)
    elif isinstance(knoten, dict):
        if tiefe and isinstance(knoten.get("type"), str):
            yield knoten["type"]
        for wert in knoten.values():
            if isinstance(wert, (dict, list)):
                yield from kartentypen(wert, tiefe + 1)


def in_konfig(basis: str, cfg: Any, karten: dict[str, str], gefunden: dict[str, str]) -> None:
    """Fundstellen aus der Konfiguration eines Dashboards (basis = dessen Adresse) in gefunden eintragen."""
    if not isinstance(cfg, dict):
        return
    for nr, ansicht in enumerate(cfg.get("views") or []):
        if not isinstance(ansicht, dict):
            continue
        for typ in kartentypen(ansicht):
            name = next((n for n, t in karten.items() if typ.removeprefix("custom:") == t), None)
            if name and name not in gefunden:
                gefunden[name] = f"/{basis}/{ansicht.get('path') or nr}"


async def finden(hass: Any, karten: dict[str, str] | None = None) -> dict[str, str]:
    karten = karten or KARTEN
    gefunden: dict[str, str] = {}
    try:
        lovelace = hass.data.get("lovelace")
        dashboards = getattr(lovelace, "dashboards", None)
        if dashboards is None and isinstance(lovelace, dict):
            dashboards = lovelace.get("dashboards")
        for url_path, dash in list((dashboards or {}).items()):
            try:
                cfg = await dash.async_load(False)
            except Exception:  # noqa: BLE001 – leeres oder fehlerhaftes Dashboard
                continue
            in_konfig(url_path or "lovelace", cfg, karten, gefunden)
            if len(gefunden) == len(karten):
                break
    except Exception:  # noqa: BLE001 – ohne Fundstelle fehlen nur die Links
        _LOGGER.debug("Karten anderer peBs-Integrationen nicht gefunden", exc_info=True)
    return gefunden
