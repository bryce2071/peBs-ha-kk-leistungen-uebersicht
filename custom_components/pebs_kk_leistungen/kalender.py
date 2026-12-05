"""Gesetzliche Feiertage je Bundesland und Arbeitstage (Montag bis Freitag ohne Feiertage)."""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

LAENDER = {
    "BW": "Baden-Württemberg", "BY": "Bayern", "BE": "Berlin", "BB": "Brandenburg", "HB": "Bremen",
    "HH": "Hamburg", "HE": "Hessen", "MV": "Mecklenburg-Vorpommern", "NI": "Niedersachsen",
    "NW": "Nordrhein-Westfalen", "RP": "Rheinland-Pfalz", "SL": "Saarland", "SN": "Sachsen",
    "ST": "Sachsen-Anhalt", "SH": "Schleswig-Holstein", "TH": "Thüringen",
}


def ostersonntag(jahr: int) -> date:
    """Gaußsche Osterformel (gregorianisch)."""
    a = jahr % 19
    b, c = divmod(jahr, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    monat, tag = divmod(h + l_ - 7 * m + 114, 31)
    return date(jahr, monat, tag + 1)


@lru_cache(maxsize=256)
def feiertage(jahr: int, land: str = "BW") -> frozenset[date]:
    o = ostersonntag(jahr)
    t = {
        date(jahr, 1, 1), o - timedelta(days=2), o + timedelta(days=1), date(jahr, 5, 1),
        o + timedelta(days=39), o + timedelta(days=50), date(jahr, 10, 3), date(jahr, 12, 25), date(jahr, 12, 26),
    }
    if land in ("BW", "BY", "ST"):
        t.add(date(jahr, 1, 6))
    if land == "BE" and jahr >= 2019 or land == "MV" and jahr >= 2023:
        t.add(date(jahr, 3, 8))
    if land in ("BW", "BY", "HE", "NW", "RP", "SL"):
        t.add(o + timedelta(days=60))
    if land == "SL":
        t.add(date(jahr, 8, 15))
    if land == "TH" and jahr >= 2019:
        t.add(date(jahr, 9, 20))
    if land in ("BB", "MV", "SN", "ST", "TH") or (land in ("HB", "HH", "NI", "SH") and jahr >= 2018) or jahr == 2017:
        t.add(date(jahr, 10, 31))
    if land in ("BW", "BY", "NW", "RP", "SL"):
        t.add(date(jahr, 11, 1))
    if land == "SN":
        tag = date(jahr, 11, 22)
        while tag.weekday() != 2:
            tag -= timedelta(days=1)
        t.add(tag)
    return frozenset(t)


def ist_arbeitstag(tag: date, land: str = "BW") -> bool:
    return tag.weekday() < 5 and tag not in feiertage(tag.year, land)


def tage(von: date, bis: date, land: str = "BW") -> dict[int, tuple[int, int]]:
    """Je Jahr (Kalendertage, Arbeitstage) für den Zeitraum einschließlich beider Tage."""
    aus: dict[int, list[int]] = {}
    if bis < von:
        von, bis = bis, von
    tag = von
    while tag <= bis:
        e = aus.setdefault(tag.year, [0, 0])
        e[0] += 1
        if ist_arbeitstag(tag, land):
            e[1] += 1
        tag += timedelta(days=1)
    return {j: (w[0], w[1]) for j, w in aus.items()}


def nur_freie_tage_dazwischen(ende: date, beginn: date, land: str = "BW") -> bool:
    """Liegen zwischen zwei Zeiträumen nur Wochenenden/Feiertage (z. B. Freitag bis Montag)?"""
    tag = ende + timedelta(days=1)
    while tag < beginn:
        if ist_arbeitstag(tag, land):
            return False
        tag += timedelta(days=1)
    return True
