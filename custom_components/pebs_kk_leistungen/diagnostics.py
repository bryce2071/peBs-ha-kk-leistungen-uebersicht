"""Diagnose: Einstellungen, Status der Quellen und Zählwerte je Dokument – ohne Namen, Diagnosen, Medikamente,
Versichertennummern oder Zugangsdaten."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import VERSION


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    k = entry.runtime_data
    d = k.diagnose()
    return {
        "version": VERSION,
        "optionen": {key: (bool(w) if key in ("personen",) else w) for key, w in (entry.options or {}).items()},
        "status": d["status"],
        "dokumente": [{"art": x["art"], "quelle": x["quelle"], "statistik": x["statistik"], "leser": x["leser"]}
                      for x in d["dokumente"]],
        "personen": d["personen"],
        "krankmeldungen_eigen": d["krankmeldungen_eigen"],
        "kommunikation": d["kommunikation"],
    }
