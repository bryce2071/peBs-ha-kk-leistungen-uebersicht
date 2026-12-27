"""Getrennte Verbindungen: gleich noch einmal versuchen, sonst später nachholen (``verbindung.py``)."""

from __future__ import annotations

import asyncio
import re
import sys
import types
from pathlib import Path

import pytest

from custom_components.pebs_kk_leistungen import verbindung


class _Getrennt(Exception):
    """Wie aiohttp.ServerDisconnectedError: kein OSError."""


@pytest.fixture(autouse=True)
def _ohne_warten(monkeypatch):
    monkeypatch.setattr(verbindung, "PAUSEN_S", (0, 0))
    monkeypatch.setitem(sys.modules, "aiohttp", types.SimpleNamespace(
        ClientConnectionError=_Getrennt, ClientPayloadError=type("Payload", (Exception,), {})))


def _abruf(fehler: list[Exception]):
    zaehler = {"n": 0}

    @verbindung.nochmal
    async def holen(wert: int) -> int:
        zaehler["n"] += 1
        if fehler:
            raise fehler.pop(0)
        return wert

    return holen, zaehler


def test_nach_kurzer_unterbrechung_klappt_es():
    vorher = verbindung.ausfaelle()
    holen, z = _abruf([_Getrennt("Server disconnected"), _Getrennt()])
    assert asyncio.run(holen(7)) == 7 and z["n"] == 3
    assert verbindung.ausfaelle() == vorher


def test_dauerhaft_getrennt_ist_ein_oserror():
    vorher = verbindung.ausfaelle()
    holen, z = _abruf([_Getrennt("Server disconnected")] * 5)
    with pytest.raises(OSError, match="nach 3 Versuchen"):
        asyncio.run(holen(7))
    assert z["n"] == 3 and verbindung.ausfaelle() == vorher + 1


def test_andere_fehler_und_zeitueberschreitung_ohne_wiederholung():
    vorher = verbindung.ausfaelle()
    for fehler, dazu in ((ValueError("x"), 0), (TimeoutError(), 1)):
        holen, z = _abruf([fehler])
        with pytest.raises(type(fehler)):
            asyncio.run(holen(1))
        assert z["n"] == 1 and verbindung.ausfaelle() == vorher + dazu


def test_jeder_lesende_abruf_hat_den_dekorator():
    """Wer in quellen.py lesend auf eine Sitzung zugreift, trägt @nochmal (Schreiben ausgenommen)."""
    text = Path(verbindung.__file__).with_name("quellen.py").read_text(encoding="utf-8")
    for block in re.split(r"\n\n\n(?=@nochmal\n|async def |def |class )", text):
        if re.search(r"session\.get\(|session\.request\(\"PROPFIND\"", block):
            assert "@nochmal\nasync def " in block, block[:120]
        if "session.post(" in block or "session.request(methode" in block:
            assert "@nochmal" not in block, block[:120]
