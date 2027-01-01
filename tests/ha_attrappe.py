"""Kleine Attrappe der Home-Assistant-Schnittstellen, die koordinator.py und quellen.py nutzen.

Damit lässt sich der Ablauf (Dokumente lesen → Personen → Auswertung → Daten für die Karte) ohne Home Assistant
durchspielen. Ob die echte API genau so aussieht, prüfen diese Tests nicht.
"""

from __future__ import annotations

import asyncio
import sys
import types
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any
from zoneinfo import ZoneInfo

JETZT = datetime(2026, 12, 6, 10, 0, tzinfo=ZoneInfo("Europe/Berlin"))
GESENDET: list[str] = []


def _modul(name: str, **inhalt: Any) -> types.ModuleType:
    modul = sys.modules.get(name) or types.ModuleType(name)
    for k, v in inhalt.items():
        setattr(modul, k, v)
    sys.modules[name] = modul
    if "." in name:
        eltern, _, kurz = name.rpartition(".")
        setattr(_modul(eltern), kurz, modul)
    else:
        modul.__path__ = []  # type: ignore[attr-defined]
    return modul


class ConfigEntryState(Enum):
    LOADED = "loaded"
    NOT_LOADED = "not_loaded"


class ConfigEntry:
    def __init__(self, options: dict[str, Any] | None = None, entry_id: str = "eintrag1") -> None:
        self.entry_id = entry_id
        self.data: dict[str, Any] = {}
        self.options = options or {}
        self.title = "peBs Krankenkassenleistungen"
        self.state = ConfigEntryState.LOADED


class DeviceEntryType(Enum):
    SERVICE = "service"


class Store:
    ABLAGE: dict[str, Any] = {}

    def __init__(self, hass: Any, version: int, key: str) -> None:
        self.key = key

    async def async_load(self) -> Any:
        return Store.ABLAGE.get(self.key)

    async def async_save(self, daten: Any) -> None:
        import copy  # noqa: PLC0415

        Store.ABLAGE[self.key] = copy.deepcopy(daten)

    async def async_remove(self) -> None:
        Store.ABLAGE.pop(self.key, None)


def callback(f: Any) -> Any:
    return f


def async_dispatcher_send(hass: Any, signal: str, *args: Any) -> None:
    GESENDET.append(signal)


VERBUNDEN: dict[str, list[Any]] = {}


def async_dispatcher_connect(hass: Any, signal: str, ziel: Any) -> Any:
    VERBUNDEN.setdefault(signal, []).append(ziel)
    return lambda: VERBUNDEN[signal].remove(ziel)


def _abmelden(*_a: Any, **_k: Any) -> Any:
    return lambda: None


class HomeAssistant:  # nur für Typangaben
    pass


@dataclass
class CalendarEvent:
    start: Any
    end: Any
    summary: str
    description: str | None = None
    uid: str | None = None


class CalendarEntity:
    """Nur was der Kalender nutzt; zählt geschriebene Zustände und kann wie Home Assistant entfernen."""

    hass: Any = None
    geschrieben = 0

    def async_on_remove(self, funktion: Any) -> None:
        self.__dict__.setdefault("_beim_entfernen", []).append(funktion)

    def async_write_ha_state(self) -> None:
        self.geschrieben += 1

    def entfernen(self) -> None:
        for funktion in self.__dict__.pop("_beim_entfernen", []):
            funktion()


def installieren() -> None:
    _modul("homeassistant")
    _modul("homeassistant.config_entries", ConfigEntry=ConfigEntry, ConfigEntryState=ConfigEntryState)
    _modul("homeassistant.core", HomeAssistant=HomeAssistant, callback=callback)
    _modul("homeassistant.helpers")
    _modul("homeassistant.helpers.device_registry", DeviceEntryType=DeviceEntryType, DeviceInfo=dict)
    _modul("homeassistant.helpers.dispatcher", async_dispatcher_send=async_dispatcher_send,
           async_dispatcher_connect=async_dispatcher_connect)
    _modul("homeassistant.helpers.entity_platform", AddConfigEntryEntitiesCallback=Any)
    _modul("homeassistant.components.calendar", CalendarEntity=CalendarEntity, CalendarEvent=CalendarEvent)
    _modul("homeassistant.helpers.start", async_at_started=lambda hass, aktion: (aktion(hass), lambda: None)[1])
    _modul("homeassistant.helpers.event", async_call_later=_abmelden, async_track_time_interval=_abmelden)
    _modul("homeassistant.helpers.storage", Store=Store)
    _modul("homeassistant.helpers.aiohttp_client", async_get_clientsession=lambda hass, **k: None)
    _modul("homeassistant.util")
    _modul("homeassistant.util.dt", now=lambda: JETZT)


class _Zustand:
    def __init__(self, entity_id: str, name: str) -> None:
        self.entity_id = entity_id
        self.attributes = {"friendly_name": name}


class _Zustaende:
    def __init__(self, personen: dict[str, str]) -> None:
        self._p = {k: _Zustand(k, v) for k, v in personen.items()}

    def async_entity_ids(self, domain: str | None = None) -> list[str]:
        return [k for k in self._p if domain is None or k.startswith(domain + ".")]

    def get(self, entity_id: str) -> _Zustand | None:
        return self._p.get(entity_id)


class _Dienste:
    """Dienste anderer Integrationen: in ``da`` eintragen ((domain, dienst) → Antwort), Aufrufe stehen in ``aufrufe``."""

    def __init__(self) -> None:
        self.da: dict[tuple[str, str], Any] = {}
        self.aufrufe: list[tuple[str, str, dict[str, Any]]] = []

    def has_service(self, domain: str, service: str) -> bool:
        return (domain, service) in self.da

    async def async_call(self, domain: str, service: str, daten: dict[str, Any] | None = None, blocking: bool = False,
                         return_response: bool = False, **_k: Any) -> Any:
        self.aufrufe.append((domain, service, dict(daten or {})))
        return self.da.get((domain, service))


class _Eintraege:
    def async_entries(self, domain: str) -> list[Any]:
        return []


class _Konfig:
    def __init__(self, pfad: str) -> None:
        self._pfad = pfad

    def path(self, *teile: str) -> str:
        import os  # noqa: PLC0415

        return os.path.join(self._pfad, *teile)

    def is_allowed_path(self, pfad: str) -> bool:
        return pfad.startswith(self._pfad)


class Bus:
    """Ereignisse: merkt sich nur, was gesendet wurde."""

    def __init__(self):
        self.gesendet = []

    def async_listen(self, _ereignis, _funktion):
        return lambda: None

    def async_fire(self, ereignis, daten=None):
        self.gesendet.append((ereignis, daten))


class FalschesHass:
    def __init__(self, pfad: str, personen: dict[str, str] | None = None) -> None:
        self.bus = Bus()
        self.config = _Konfig(pfad)
        self.states = _Zustaende(personen or {})
        self.services = _Dienste()
        self.config_entries = _Eintraege()
        self.data: dict[str, Any] = {}
        self.aufgaben: list[Any] = []

    async def async_add_executor_job(self, funktion: Any, *args: Any) -> Any:
        await asyncio.sleep(0)
        return funktion(*args)

    def async_create_task(self, coro: Any, *_a: Any, **_k: Any) -> Any:
        t = asyncio.ensure_future(coro)
        self.aufgaben.append(t)
        return t

    async def aufgaben_abwarten(self) -> None:
        while self.aufgaben:
            await self.aufgaben.pop(0)
