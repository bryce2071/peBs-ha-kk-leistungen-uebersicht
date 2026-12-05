"""Elektronische Medikationsliste aus der ePA (alle per E-Rezept verordneten und eingelösten Arzneimittel).

Spalten: Verordnungsdatum | Dispensierdatum | Wirkstoffname | Wirkstärke | Arzneimittelbezeichnung | Form |
Dosierangabe/Gebrauchsanweisung | PZN | Verordner | Abgebende Apotheke. Die Liste ist aktueller als die
Leistungsauskunft und enthält Wirkstoff und Dosierung – daraus lassen sich Dosisänderungen ablesen.
"""

from __future__ import annotations

import re
from typing import Any

from . import pdf_lesen, zellen

_KOPF = [
    (re.compile(r"^Verordnungsdatum", re.IGNORECASE), "verordnet"),
    (re.compile(r"^(Dispensierdatum|Abgabedatum)", re.IGNORECASE), "abgabe"),
    (re.compile(r"^Wirkstoffname|^Wirkstoff$", re.IGNORECASE), "wirkstoff"),
    (re.compile(r"^Wirkstärke", re.IGNORECASE), "staerke"),
    (re.compile(r"^Arzneimittel", re.IGNORECASE), "name"),
    (re.compile(r"^(Form|Darreichungsform)$", re.IGNORECASE), "form"),
    (re.compile(r"^Dosier", re.IGNORECASE), "dosierung"),
    (re.compile(r"^PZN$", re.IGNORECASE), "pzn"),
    (re.compile(r"^Verordner", re.IGNORECASE), "verordner"),
    (re.compile(r"^(Abgebende|Apotheke)", re.IGNORECASE), "apotheke"),
]


def ist_medikationsliste(text: str) -> bool:
    t = (text or "")[:3000]
    return "Medikationsliste" in t and "PZN" in t and ("Verordnungsdatum" in t or "Dispensierdatum" in t)


def kopf_lesen(text: str) -> dict[str, Any]:
    t = text or ""
    k: dict[str, Any] = {"art": "medikationsliste"}
    m = re.search(r"\bvon\s+([A-Z]\d{9})\b", t[:2000])
    k["kvnr"] = m.group(1) if m else zellen.kvnr(t)
    m = re.search(r"Heruntergeladen am\s+(\d{2}\.\d{2}\.\d{4})", t)
    if m:
        k["datenstand"] = zellen.datum(m.group(1))
    m = re.search(r"\(([A-ZÄÖÜa-zäöü]+ \d{4})\s*-\s*([A-ZÄÖÜa-zäöü]+ \d{4})\)", t[:2000])
    if m:
        k["zeitraum_text"] = f"{m.group(1)} – {m.group(2)}"
    return k


def _feld(text: str) -> str | None:
    for muster, feld in _KOPF:
        if muster.search(text.strip()):
            return feld
    return None


def aus_seiten(seiten: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    spalten: list[tuple[float, str]] | None = None
    saetze: list[dict[str, Any]] = []
    aktuell: dict[str, Any] | None = None
    for seite in seiten:
        for zeile in pdf_lesen.zeilen(seite["teile"]):
            teile = zeile["teile"]
            felder = [(_feld(t["t"]), t["x"]) for t in teile]
            if len(teile) >= 4 and sum(1 for f, _ in felder if f) >= 4 and felder[0][0] == "verordnet":
                spalten = [(x, f) for f, x in felder if f]
                aktuell = None
                continue
            if spalten is None:
                continue
            zellen_zeile: dict[str, list[dict[str, Any]]] = {}
            for t in teile:
                feld = None
                for start, f in spalten:
                    if t["x"] + 4.0 >= start:
                        feld = f
                zellen_zeile.setdefault(feld or "rest", []).append(t)
            texte = {f: pdf_lesen.zusammensetzen(t) for f, t in zellen_zeile.items()}
            if re.match(r"^\d{1,2}\.\d{1,2}\.\d{4}", texte.get("verordnet", "")):
                aktuell = {"zellen": {}, "seite": seite["nr"]}
                saetze.append(aktuell)
            if aktuell is None:
                continue
            for f, t in texte.items():
                aktuell["zellen"].setdefault(f, []).append(t)
    aus = [z for s in saetze if (z := _satz({f: zellen.zelle(v) for f, v in s["zellen"].items()}))]
    return aus, {"weg": "positionen", "datensaetze": len(saetze)}


def _satz(z: dict[str, str]) -> dict[str, Any] | None:
    verordnet = zellen.datum(z.get("verordnet"))
    if not verordnet:
        return None
    pzn = re.search(r"\b(\d{7,8})\b", z.get("pzn", "") or "")
    name = (z.get("name") or "").strip()
    wirkstoff = re.split(r";", z.get("wirkstoff") or "")[0].strip()
    st = (z.get("staerke") or "").strip()
    if ";" in (z.get("wirkstoff") or "") and not st:
        st = (z.get("wirkstoff") or "").split(";", 1)[1].strip()
    mittel = {"name": name or wirkstoff, "pzn": pzn.group(1).zfill(8) if pzn else "", "n": 1,
              "wirkstoff": wirkstoff, "staerke_text": st, "form": (z.get("form") or "").strip(),
              "dosierung": (z.get("dosierung") or "").strip()}
    zeile: dict[str, Any] = {"bereich": "arznei", "quelle_art": "medikationsliste", "verordnet": verordnet,
                             "abgabe": zellen.datum(z.get("abgabe")), "arzneimittel": [mittel]}
    if z.get("verordner"):
        zeile["verordner"] = {"name": z["verordner"], "key": "name:" + zellen.name_kurz(z["verordner"])}
    if z.get("apotheke"):
        zeile["erbringer"] = {"name": z["apotheke"], "key": "name:" + zellen.name_kurz(z["apotheke"])}
    from .leistungsauskunft import zeile_fertig  # noqa: PLC0415

    return zeile_fertig(zeile)


_TEXT_ZEILE = re.compile(r"^(\d{2}\.\d{2}\.\d{4})(?:\s+\(\w\))?(?:\s+(\d{2}\.\d{2}\.\d{4}))?\s+(.*?)\s+(\d{8})\b\s*(.*)$")
_FORMEN = r"(?:TAB|FTA|HKP|KPS|ILO|IFE|REK|RET|SUS|SAF|TRO|TRS|SPR|AEO|CRE|SAL|GEL|PFL|LSG|INF|PUL|INH|AMP|BTA|DRA|" \
          r"KAU|LUT|SMF|TMR|HARTK|PEN|FER|DIL|ZAP|SUP|AUGT|NAS|DOS|Hartk|Tab|Kps)"


def aus_text(text: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Ersatzweg ohne Positionen: eine Zeile je Verordnung (Name zwischen Daten und PZN)."""
    aus = []
    for roh in (text or "").splitlines():
        z = re.sub(r"\s+", " ", roh).strip()
        m = _TEXT_ZEILE.match(z)
        if not m:
            continue
        mitte = m.group(3)
        wirkstoff = ""
        st = ""
        if ";" in mitte:
            wirkstoff, mitte = [x.strip() for x in mitte.split(";", 1)]
            ms = re.match(r"^([\d.,]+\s*\S+)\s+(.*)$", mitte)
            if ms:
                st, mitte = ms.group(1), ms.group(2)
        dos = re.search(r"\b(\d+(?:[.,/]\d+)?-\d+(?:[.,/]\d+)?-\d+(?:[.,/]\d+)?(?:-\d+(?:[.,/]\d+)?)?|\d+\s?[x×]\s?\d+|Dj)\b$",
                        mitte)
        dosierung = dos.group(1) if dos and dos.group(1) != "Dj" else ""
        if dos:
            mitte = mitte[: dos.start()].strip()
        form = re.search(r"\b(" + _FORMEN + r")$", mitte)
        if form:
            mitte = mitte[: form.start()].strip()
        rest = m.group(5)
        verordner = re.sub(r"^(?:[A-Z]{2}\s+)?", "", rest)
        verordner = re.split(r"\s+(?=\S*[Aa]potheke)", verordner)[0].strip()
        zeile: dict[str, Any] = {
            "bereich": "arznei", "quelle_art": "medikationsliste", "verordnet": zellen.datum(m.group(1)),
            "abgabe": zellen.datum(m.group(2)) if m.group(2) else None, "unsicher": True,
            "arzneimittel": [{"name": mitte, "pzn": m.group(4), "n": 1, "wirkstoff": wirkstoff, "staerke_text": st,
                              "form": form.group(1) if form else "", "dosierung": dosierung}]}
        if verordner:
            zeile["verordner"] = {"name": verordner, "key": "name:" + zellen.name_kurz(verordner)}
        ap = re.search(r"(\S*[Aa]potheke\S*)", rest)
        if ap:
            zeile["erbringer"] = {"name": ap.group(1), "key": "name:" + zellen.name_kurz(ap.group(1))}
        from .leistungsauskunft import zeile_fertig  # noqa: PLC0415

        if (fertig := zeile_fertig(zeile, unsicher=True)):
            aus.append(fertig)
    return aus, {"weg": "text", "datensaetze": len(aus)}
