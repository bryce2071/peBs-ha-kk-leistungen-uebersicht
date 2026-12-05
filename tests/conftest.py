"""Logik-Module ohne Home Assistant laden: das Paket wird ohne __init__.py (HA-Teil) registriert."""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

PAKET = Path(__file__).resolve().parents[1] / "custom_components" / "pebs_kk_leistungen"
sys.path.insert(0, str(Path(__file__).resolve().parent))

_cc = sys.modules.get("custom_components") or types.ModuleType("custom_components")
_cc.__path__ = [str(PAKET.parent)]  # type: ignore[attr-defined]
sys.modules["custom_components"] = _cc
if "custom_components.pebs_kk_leistungen" not in sys.modules:
    _pk = types.ModuleType("custom_components.pebs_kk_leistungen")
    _pk.__path__ = [str(PAKET)]  # type: ignore[attr-defined]
    sys.modules["custom_components.pebs_kk_leistungen"] = _pk

HEUTE = "2026-12-06"


@pytest.fixture(scope="session")
def la_pdf() -> bytes:
    import beispiele

    return beispiele.leistungsauskunft_pdf("spalten")


@pytest.fixture(scope="session")
def la_pdf_zeilen() -> bytes:
    import beispiele

    return beispiele.leistungsauskunft_pdf("zeilen")
