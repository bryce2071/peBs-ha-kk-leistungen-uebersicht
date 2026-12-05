"""Patientenquittung der Krankenkasse (Brief mit Kosten je Leistung, meist eingescannt) auslesen.

Der Text kommt aus der Texterkennung (z. B. Paperless). Die Spalten sind Zeile für Zeile vermischt; sicher
erkennbar sind Daten, Beträge, Diagnosecodes und großgeschriebene Arzneimittelnamen. Alle Zeilen gelten als
„unsicher“ und ergänzen vor allem die Kosten zu den Zeilen aus der Leistungsauskunft.
"""

from __future__ import annotations

import re
from typing import Any

from . import wissen, zellen

ABSCHNITTE: list[tuple[str, re.Pattern[str]]] = [
    ("ambulant", re.compile(r"^(Ärztliche ambulante Leistungen|Ambulante ärztliche Leistungen)\b(.*)$")),
    ("zahn", re.compile(r"^(Zahnärztliche Leistungen|Zahnmedizinische Leistungen)\b(.*)$")),
    ("arznei", re.compile(r"^(Arznei- und Verbandmittel|Arzneimittel)\b(.*)$")),
    ("krankenhaus", re.compile(r"^(Krankenhaus\s*/\s*Stationäre Maßnahmen|Krankenhaus[^\d]{0,30})\b(.*)$")),
    ("hilfsmittel", re.compile(r"^(Hilfsmittel)\b(.*)$")),
    ("heilmittel", re.compile(r"^(Heilmittel)\b(.*)$")),
    ("sonstige", re.compile(r"^(Fahrkosten|Häusliche Krankenpflege|Vorsorge[^\d]{0,30}|Rehabilitation[^\d]{0,30})\b"
                            r"(.*)$")),
]
_KOPFZEILEN = re.compile(
    r"^(Behandlung Leistungserbringer|von bis$|Datum Verordnet|Aufnahme Entlassung|tum$|Patientenquittung \||"
    r"Seite \d+\s*/\s*\d+|Versicherter Geburtstag|Anschrift EKVNR)")
_BETRAG = r"(-?\d{1,3}(?:\.\d{3})*,\d{2})\s*€"
_LEISTUNGSARTEN = ("Vollstationär", "Teilstationär", "Vorstationär", "Nachstationär", "Stationsäquivalent",
                   "Ambulant", "Rehabilitation", "Anschlussheilbehandlung")
_ZAHN_LEISTUNG = re.compile(r"(Zahnärztliche Leistungen|Zahnersatz|Kieferorthopädi\w*(?: Leistungen)?|"
                            r"Parodont\w*|Individualprophylaxe|Kieferbruch)")


def ist_patientenquittung(text: str) -> bool:
    t = (text or "")[:20000]
    return "Patientenquittung" in t and ("Gesamtkosten" in t or "Leistungserbringer" in t)


def kopf_lesen(text: str) -> dict[str, Any]:
    t = text or ""
    k: dict[str, Any] = {"art": "patientenquittung"}
    m = re.search(r"Patientenquittung\s*\|\s*([^|\n]+?)\s*\|\s*([A-Z]\d{9})", t)
    if m:
        k["name"] = zellen.name_umdrehen(m.group(1))
        k["kvnr"] = m.group(2)
    else:
        k["kvnr"] = zellen.kvnr(t)
    m = re.search(r"Leistungszeitraum\s+von\s+(\d{2}\.\d{2}\.\d{4})\s+bis\s+(\d{2}\.\d{2}\.\d{4})", t)
    if m:
        k["zeitraum"] = {"von": zellen.datum(m.group(1)), "bis": zellen.datum(m.group(2))}
    m = re.search(r"\bDatum\s+(\d{2}\.\d{2}\.\d{4})", t[:3000])
    if m:
        k["datenstand"] = zellen.datum(m.group(1))
    summen = {}
    for bereich, muster in ABSCHNITTE:
        for zeile in t.splitlines():
            mo = muster.match(zeile.strip())
            if mo and "Gesamtkosten" in mo.group(2):
                b = zellen.betrag(mo.group(2).replace("Euro", "€"))
                if b is not None:
                    summen[bereich] = b
                break
    k["summen"] = summen
    return k


def aus_text(text: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    bereich: str | None = None
    saetze: list[dict[str, Any]] = []
    aktuell: dict[str, Any] | None = None
    for roh in (text or "").splitlines():
        z = re.sub(r"\s+", " ", roh.replace("­", "")).strip()
        if not z:
            continue
        neu = next(((b, m) for b, m in ABSCHNITTE if m.match(z)), None)
        if neu and (len(z) < 90):
            bereich, aktuell = neu[0], None
            continue
        if _KOPFZEILEN.search(z) or re.match(r"^[A-ZÄÖÜ][\w\-]+, [A-ZÄÖÜ][\w\-]+ \d{2}\.\d{2}\.\d{4}$", z):
            continue
        if bereich is None:
            continue
        if _beginn(bereich, z):
            aktuell = {"bereich": bereich, "zeilen": [z]}
            saetze.append(aktuell)
        elif aktuell is not None:
            aktuell["zeilen"].append(z)
    aus = [zeile for s in saetze if (zeile := _satz(s))]
    return aus, {"weg": "text", "datensaetze": len(saetze)}


def _beginn(bereich: str, z: str) -> bool:
    if bereich == "ambulant":
        return bool(re.match(r"^(von|am)\s+\S", z))
    return bool(re.match(r"^\d{2}\.\d{2}\.\d{4}\s", z))


def _name_vorne(text: str, max_namen: int = 2) -> str:
    """Name am Anfang eines Textes: Titel plus bis zu zwei großgeschriebene Wörter."""
    tok = text.split()
    aus: list[str] = []
    namen = 0
    for t in tok:
        if re.fullmatch(r"(?i)(prof\.?|priv\.?-?doz\.?|pd|dr\.?|med\.?|dent\.?|dipl\.?-?med\.?|univ\.?)", t):
            aus.append(t)
            continue
        if namen < max_namen and re.match(r"^[A-ZÄÖÜ][\wäöüß\-.]*$", t):
            aus.append(t)
            namen += 1
            continue
        break
    return " ".join(aus).strip(" ,")


def _satz(satz: dict[str, Any]) -> dict[str, Any] | None:
    zl = satz["zeilen"]
    bereich = satz["bereich"]
    voll = " ".join(zl)
    daten = zellen.alle_daten(voll)
    betraege = zellen.alle_betraege(zl[0]) or zellen.alle_betraege(voll)
    zeile: dict[str, Any] = {"bereich": bereich, "quelle_art": "patientenquittung", "unsicher": True}
    erste = zl[0]
    if bereich == "ambulant":
        m = re.match(r"^(von|am)\s+(.*)$", erste)
        name = _name_vorne(m.group(2)) if m else ""
        if name:
            zeile["erbringer"] = {"name": name, "key": "name:" + zellen.name_kurz(name)}
        zeile["von"] = daten[0] if daten else None
        zeile["bis"] = daten[1] if len(daten) > 1 and m and m.group(1) == "von" else zeile["von"]
        diag = [d for d in zellen.diagnosen_kurz(re.sub(_BETRAG, " ", voll)) if not d["icd"].startswith("UUU")]
        zeile["diagnosen"] = diag
        if betraege:
            zeile["betrag"] = betraege[0]
    elif bereich in ("zahn", "krankenhaus"):
        zeile["von"] = daten[0] if daten else None
        zeile["bis"] = daten[1] if len(daten) > 1 else zeile["von"]
        rest = re.sub(r"^\d{2}\.\d{2}\.\d{4}\s+(\d{2}\.\d{2}\.\d{4}\s+)?", "", erste)
        rest = re.sub(_BETRAG, "", rest).strip()
        if bereich == "zahn":
            m = _ZAHN_LEISTUNG.search(rest)
            name = rest[: m.start()].strip() if m else rest
            if m:
                zeile["leistungen"] = [{"t": m.group(1), "code": "", "art": "", "n": 1}]
        else:
            art = next((a for a in _LEISTUNGSARTEN if rest.startswith(a)), "")
            name = rest[len(art):].strip()
            folge = " ".join(z for z in zl[1:3] if not zellen.alle_daten(z) and not re.match(r"^\d", z))
            if name.endswith("-") and folge:
                name = name + folge.split(" ")[0]
            if art:
                zeile["leistungen"] = [{"t": art, "code": "", "art": "", "n": 1}]
        name = re.sub(r"\s+", " ", name).strip(" ,")
        if name:
            # doppelte Namen aus zwei Spalten („Dr. Muster Dr. Muster“) kürzen
            haelfte = name.split(" ")
            if len(haelfte) % 2 == 0 and haelfte[: len(haelfte) // 2] == haelfte[len(haelfte) // 2:]:
                name = " ".join(haelfte[: len(haelfte) // 2])
            zeile["erbringer"] = {"name": name, "key": "name:" + zellen.name_kurz(name)}
        if betraege:
            zeile["betrag"] = betraege[0]
            if len(betraege) > 1:
                zeile["eigenanteil"] = betraege[1]
    elif bereich == "arznei":
        zeile["verordnet"] = daten[0] if daten else None
        rest = re.sub(r"^\d{2}\.\d{2}\.\d{4}\s+", "", erste)
        name = _name_vorne(rest)
        if name:
            zeile["verordner"] = {"name": name, "key": "name:" + zellen.name_kurz(name)}
        mittel, zuzahlung = [], 0.0
        for z in zl:
            for eintrag in _arznei_preise(z):
                if eintrag.get("zuzahlung") is not None:
                    zuzahlung += eintrag.pop("zuzahlung")
                mittel.append(eintrag)
        zeile["arzneimittel"] = mittel
        if mittel:
            zeile["betrag"] = round(sum(m.get("betrag") or 0 for m in mittel), 2)
            zeile["zuzahlung"] = round(zuzahlung, 2)
    elif bereich in ("hilfsmittel", "heilmittel", "sonstige"):
        zeile["verordnet"] = daten[0] if daten else None
        if len(daten) > 1:
            zeile["von"] = daten[1]
        rest = re.sub(_BETRAG, "", erste)
        teile = re.split(r"\d{2}\.\d{2}\.\d{4}", rest)
        if len(teile) > 1 and teile[1].strip():
            zeile["verordner"] = {"name": teile[1].strip(), "key": "name:" + zellen.name_kurz(teile[1])}
        hinten = teile[-1].strip() if teile else ""
        gruppe = next(((c, n) for c, n in wissen.HMV_GRUPPEN.items() if hinten.endswith(n)), None)
        if gruppe:
            zeile["leistungen"] = [{"t": gruppe[1], "code": gruppe[0], "art": "HMV", "n": 1, "gruppe": gruppe[0],
                                    "gruppe_name": gruppe[1]}]
            hinten = hinten[: -len(gruppe[1])].strip()
        if hinten:
            zeile["erbringer"] = {"name": hinten, "key": "name:" + zellen.name_kurz(hinten)}
        if betraege:
            zeile["betrag"] = betraege[0]
            if len(betraege) > 1:
                zeile["eigenanteil"] = betraege[1]
    from .leistungsauskunft import zeile_fertig  # noqa: PLC0415

    return zeile_fertig(zeile, unsicher=True)


def _arznei_preise(zeile: str) -> list[dict[str, Any]]:
    """Großgeschriebene Namen direkt vor einem Betrag („NOVORAPID 100E/ML 199,28 € 10,00 €“)."""
    aus = []
    for m in re.finditer(_BETRAG + r"(?:\s+" + _BETRAG + r")?", zeile):
        davor = zeile[: m.start()].split()
        name: list[str] = []
        for tok in reversed(davor):
            if re.search(r"[a-zäöüß]", tok) or re.search(r"€", tok) or zellen.DATUM_RE.fullmatch(tok):
                break
            name.insert(0, tok)
        if not name:
            continue
        eintrag: dict[str, Any] = {"name": " ".join(name), "pzn": "", "n": 1,
                                   "betrag": zellen.betrag(m.group(1) + " €")}
        if m.group(2):
            eintrag["zuzahlung"] = zellen.betrag(m.group(2) + " €")
        aus.append(eintrag)
    return aus
