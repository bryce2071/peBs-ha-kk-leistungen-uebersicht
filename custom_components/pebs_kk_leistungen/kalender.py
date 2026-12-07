"""Gesetzliche Feiertage je Bundesland, Arbeitstage (Montag bis Freitag ohne Feiertage) und die Einträge des
Kalenders „Gesundheit“."""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache
from typing import Any

# Eintrag im Kalender „Gesundheit“: (Beginn, Ende – ausschließlich, Titel, Text, UID)
Eintrag = tuple[date, date, str, str, str]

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


def _tag(wert: Any) -> date | None:
    try:
        return date.fromisoformat(str(wert)[:10]) if wert else None
    except ValueError:
        return None


def eintraege(e: dict[str, Any], details: bool) -> list[Eintrag]:
    """Alle Einträge des Kalenders „Gesundheit“ aus dem Ergebnis, nach Beginn und Titel sortiert.

    Krankmeldungen, Krankenhaus, Rezepte, Zahnarzt, Arztbesuche, Hilfs- und Heilmittel, Kommunikation mit der Kasse
    und die geschätzten nächsten Rezepte. Ohne `details` (nur Administratoren) nur allgemeine Titel, keine
    Medikamente, Ärzte, Diagnosen oder Betreffzeilen. Reine Daten ohne Home Assistant: Das sind schnell einige
    tausend, der Kalender macht nur aus den gerade gebrauchten einen Termin.
    """
    vornamen = {p["key"]: (p.get("name") or "").split(" ")[0] for p in e.get("personen") or []}
    mehrere = len([p for p in e.get("personen") or [] if not p.get("ziel")]) > 1
    erbringer = e.get("erbringer") or {}
    aus: list[Eintrag] = []

    def neu(von: Any, bis: Any, titel: str, text: str, uid: str, person: str = "") -> None:
        a, b = _tag(von), _tag(bis) or _tag(von)
        if not a:
            return
        if mehrere and vornamen.get(person):
            titel = f"{vornamen[person]}: {titel}"
        aus.append((a, max(a, b) + timedelta(days=1), titel, text, uid))

    for z in e.get("zeilen") or []:
        b, p = z.get("b"), z.get("p") or ""
        erb = erbringer.get(z.get("e") or "") or {}
        name = erb.get("name") if details else None
        if b == "arznei":
            mittel = [m.get("n") for m in z.get("am") or [] if m.get("n")]
            titel = "Rezept" + (": " + ", ".join(mittel[:3]) if details and mittel else "")
            text = f"Verordnet {z.get('vo') or '–'}, abgegeben {z.get('ab') or '–'}" + (f" – {name}" if name else "")
            neu(z.get("ab") or z.get("d"), None, titel, text, f"r:{z['id']}", p)
        elif b == "krankenhaus":
            neu(z.get("von") or z.get("d"), z.get("bis"), "Krankenhaus" + (f": {name}" if name else ""), "",
                f"k:{z['id']}", p)
        elif b == "zahn":
            neu(z.get("von") or z.get("d"), None, "Zahnarzt" + (f": {name}" if name else ""), "", f"z:{z['id']}", p)
        elif b == "ambulant":
            fach = erb.get("fach_name") or ""
            titel = "Arztbesuch" + (f": {fach}" if details and fach else "")
            text = "Beginn des Behandlungsfalls (erster Behandlungstag im Quartal)"
            if details and z.get("dg"):
                text += " – " + ", ".join(d[0] for d in z["dg"][:6])
            neu(z.get("von") or z.get("d"), None, titel, text, f"a:{z['id']}", p)
        elif b in ("hilfsmittel", "heilmittel"):
            neu(z.get("d"), None, "Hilfsmittel" if b == "hilfsmittel" else "Heilmittel", "", f"h:{z['id']}", p)
    for pkey, pa in (e.get("auswertung") or {}).items():
        if pkey == "alle":
            continue
        for km in (pa.get("krankmeldungen") or {}).get("liste") or []:
            titel = f"Krankmeldung ({km.get('tage')} Tage)" + (" – Folge" if km.get("art") == "folge" else "")
            text = ", ".join(d.get("icd", "") for d in km["diagnosen"]) if details and km.get("diagnosen") else ""
            neu(km.get("von"), km.get("bis"), titel, text, f"au:{km.get('id')}", pkey)
        for m in pa.get("medikamente") or []:
            if m.get("naechstes") and not m.get("ausgeblendet"):
                neu(m["naechstes"], None, "Rezept fällig (geschätzt)" + (f": {m['name']}" if details else ""),
                    f"Geschätzt aus dem üblichen Abstand von {m.get('intervall')} Tagen.", f"n:{pkey}:{m['key']}",
                    pkey)
    gruende = (e.get("wissen") or {}).get("gruende") or {}
    for c in e.get("kommunikation") or []:
        richtung = c.get("richtung")
        titel = ("Von der Kasse" if richtung == "eingang" else "An die Kasse" if richtung == "ausgang" else "Kasse"
                 ) + f": {gruende.get(c.get('grund'), c.get('grund') or '')}"
        neu(c.get("datum"), None, titel, (c.get("betreff") or "") if details else "",
            f"c:{c.get('id') or c.get('datum')}", c.get("person") or "")
    aus.sort(key=lambda t: (t[0], t[2]))
    return aus
