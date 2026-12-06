"""Leistungsauskunft der Krankenkasse aus der ePA (DAK: „Erhaltene Leistungen von … bis …“) auslesen.

Aufbau: Kopf mit Name, Versichertennummer, Zeitraum, Leistungsbereichen und Datum des Datenabzugs; danach je
Leistungsbereich eine Tabelle mit mehrzeiligen Zellen:

- Krankenhaus- und Reha-Leistungen: Zeitraum | Einrichtung | Diagnosen | Behandlungen (OPS)
- Zahnmedizinische Leistungen: Zeitraum | Leistungserbringer | Behandlungen (BEMA, Anzahl)
- Ambulante ärztliche Leistungen: Zeitraum | Leistungserbringer (BSNR, LANR) | Diagnosen (ICD + G/V/A/Z, R/L/B)
- Arzneimittel: verordnet am | verordnet von | Abgabedatum | Apotheke | Arzneimittel (PZN, Anzahl)
- Hilfsmittel: verordnet am | verordnet von | Leistungsdatum | Leistungserbringer | Leistung (Hilfsmittelnummer)

Bevorzugt werden die Positionen der Textstücke aus der PDF genutzt (saubere Spalten). Ohne PDF (nur Text, z. B.
aus Paperless) liest ein zweiter Weg den Text, in dem die Spalten Zeile für Zeile vermischt sind – dort sind
Namen und Diagnosetexte weniger sicher (Zeilen bekommen „unsicher“).
"""

from __future__ import annotations

import re
from typing import Any

from . import pdf_lesen, zellen

KENNUNG = re.compile(r"\bLEISTUNGSAUSKUNFT\b")

BEREICH_TITEL: list[tuple[str, re.Pattern[str]]] = [
    ("krankenhaus", re.compile(r"^Krankenhaus(?:-|\s).*Leistungen$", re.IGNORECASE)),
    ("zahn", re.compile(r"^Zahn(?:medizinische|ärztliche) Leistungen$", re.IGNORECASE)),
    ("ambulant", re.compile(r"^Ambulante (?:ärztliche )?Leistungen$", re.IGNORECASE)),
    ("arznei", re.compile(r"^Arznei(?:mittel| und Verbandmittel| und Hilfsmittel)?$", re.IGNORECASE)),
    ("hilfsmittel", re.compile(r"^Hilfsmittel$", re.IGNORECASE)),
    ("heilmittel", re.compile(r"^Heilmittel$", re.IGNORECASE)),
    ("sonstige", re.compile(r"^(Vorsorge|Rehabilitation|Häusliche Krankenpflege|Fahrkosten|Sonstige Leistungen|"
                            r"Krankengeld|Psychotherapie|Soziotherapie)\b[^.]{0,40}$", re.IGNORECASE)),
]

SPALTEN: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^verordnet am", re.IGNORECASE), "verordnet"),
    (re.compile(r"^verordnet von", re.IGNORECASE), "verordner"),
    (re.compile(r"^Abgabedatum", re.IGNORECASE), "abgabe"),
    (re.compile(r"^Leistungsdatum", re.IGNORECASE), "zeitraum"),
    (re.compile(r"^Zeitraum", re.IGNORECASE), "zeitraum"),
    (re.compile(r"^(Datum|Behandlungsdatum)$", re.IGNORECASE), "zeitraum"),
    (re.compile(r"^(Einrichtung|Leistungserbringer|Lieferant)", re.IGNORECASE), "erbringer"),
    (re.compile(r"Diagnose", re.IGNORECASE), "diagnose"),
    (re.compile(r"^Arzneimittel", re.IGNORECASE), "arzneimittel"),
    (re.compile(r"^Erbrachte Leistung", re.IGNORECASE), "leistung"),
    (re.compile(r"Behandlung|Leistung", re.IGNORECASE), "behandlung"),
]
ERSTE_SPALTE = {"zeitraum", "verordnet"}
_FUSS = re.compile(r"^Leistungsauskunft für |\bSeite \d+\s*/\s*\d+\b")
_DATUM_ANFANG = re.compile(r"^\d{1,2}\.\d{1,2}\.\d{4}")


def ist_leistungsauskunft(text: str) -> bool:
    kopf = (text or "")[:4000]
    return bool(KENNUNG.search(kopf)) and ("Versichertennummer" in kopf or "Leistungsbereiche" in kopf)


def kopf_lesen(text: str) -> dict[str, Any]:
    t = text or ""
    k: dict[str, Any] = {"art": "leistungsauskunft"}
    m = re.search(r"Name,\s*Vorname:\s*([^\n]+)", t)
    if m:
        k["name"] = zellen.name_umdrehen(re.split(r"\s{2,}|Geburtsdatum", m.group(1))[0].strip())
    k["kvnr"] = zellen.kvnr(t)
    m = re.search(r"(\d{2}\.\d{2}\.\d{4})\s*bis\s*(\d{2}\.\d{2}\.\d{4})", t[:3000])
    if m:
        k["zeitraum"] = {"von": zellen.datum(m.group(1)), "bis": zellen.datum(m.group(2))}
    m = re.search(r"Leistungsauskunft für [^\n]*?Datum:\s*(\d{2}\.\d{2}\.\d{4})", t)
    if m:
        k["datenstand"] = zellen.datum(m.group(1))
    else:
        m = re.search(r"Datum des Datenabzugs[\s\S]{0,400}?\d{2}\.\d{2}\.\d{4}\s*bis\s*\d{2}\.\d{2}\.\d{4}[^\n]*?"
                      r"(\d{2}\.\d{2}\.\d{4})\s*$", t[:3000], re.M)
        if m:
            k["datenstand"] = zellen.datum(m.group(1))
    m = re.search(r"\d{2}\.\d{2}\.\d{4}\s*bis\s*\d{2}\.\d{2}\.\d{4}\s+([\s\S]{0,400}?)(?:\n\s*\n|Leistungsauskunft für)",
                  t[:3000])
    if m:
        roh = re.sub(r"\d{2}\.\d{2}\.\d{4}", " ", m.group(1))
        roh = re.sub(r"\s+", " ", roh)
        roh = re.sub(r"-\s+(?=[a-zäöü])", "", roh)
        k["bereiche"] = [b.strip() for b in re.split(r",\s*", roh) if len(b.strip()) > 3][:12]
    return k


def bereich_titel(text: str) -> str | None:
    t = text.strip()
    for bereich, muster in BEREICH_TITEL:
        if muster.match(t):
            return bereich
    return None


def _feld(text: str) -> str | None:
    for muster, feld in SPALTEN:
        if muster.search(text):
            return feld
    return None


# ---------------------------------------------------------------- Weg 1: Positionen aus der PDF

def aus_seiten(seiten: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Datensätze aus den Textstücken der PDF (Spalten nach x-Position)."""
    bereich: str | None = None
    bereich_name = ""
    spalten: list[tuple[float, str]] | None = None
    saetze: list[dict[str, Any]] = []
    aktuell: dict[str, Any] | None = None
    stat = {"weg": "positionen", "seiten": len(seiten), "ohne_spalte": 0, "zusammengezogen": 0}
    for seite in seiten:
        hoehe = seite["hoehe"] or 842.0
        for zeile in pdf_lesen.zeilen(seite["teile"]):
            text = zeile["text"]
            if not text:
                continue
            if zeile["y"] < hoehe * 0.13 and KENNUNG.fullmatch(text):
                continue
            if zeile["y"] > hoehe * 0.85 and _FUSS.search(text):
                continue
            neu = bereich_titel(text) if len(zeile["teile"]) == 1 else None
            if neu:
                bereich, bereich_name, spalten, aktuell = neu, text, None, None
                continue
            kopf = _spaltenkopf(zeile["teile"])
            if kopf:
                if bereich is None:
                    bereich, bereich_name = "sonstige", "Sonstige Leistungen"
                spalten, aktuell = kopf, None
                continue
            if len(zeile["teile"]) == 1 and len(_alle_felder(text)) >= 3:
                stat["zusammengezogen"] += 1  # Spalten in einem Stück – Positionen helfen hier nicht
            if not bereich or not spalten:
                continue
            zellen_zeile: dict[str, list[dict[str, Any]]] = {}
            for teil in zeile["teile"]:
                feld = _spalte_fuer(spalten, teil["x"])
                if feld is None:
                    stat["ohne_spalte"] += 1
                    continue
                zellen_zeile.setdefault(feld, []).append(teil)
            texte = {f: pdf_lesen.zusammensetzen(t) for f, t in zellen_zeile.items()}
            erste = spalten[0][1]
            beginn = texte.get(erste, "")
            if beginn and _DATUM_ANFANG.match(beginn) and (aktuell is None or not aktuell["erwartet_bis"]):
                aktuell = {"bereich": bereich, "bereich_name": bereich_name, "zellen": {}, "seite": seite["nr"],
                           "erwartet_bis": False}
                saetze.append(aktuell)
            elif beginn and aktuell is not None and aktuell["erwartet_bis"] and _DATUM_ANFANG.match(beginn):
                aktuell["erwartet_bis"] = False
            if aktuell is None:
                continue
            for f, t in texte.items():
                aktuell["zellen"].setdefault(f, []).append(t)
            if beginn:
                aktuell["erwartet_bis"] = bool(re.search(r"\bbis\s*$", beginn))
    zeilen_aus = [z for s in saetze if (z := satz_zu_zeile(s))]
    stat["datensaetze"] = len(saetze)
    return zeilen_aus, stat


def _alle_felder(text: str) -> list[str]:
    return [f for m, f in SPALTEN if m.search(text)]


def _gruppen(teile: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Dicht beieinanderliegende Textstücke einer Zeile zu einer Beschriftung verbinden („verordnet“ + „am“)."""
    gruppen: list[dict[str, Any]] = []
    for t in sorted(teile, key=lambda t: t["x"]):
        h = t.get("h") or 8.0
        breite = len(t["t"]) * h * 0.5
        if gruppen and t["x"] - gruppen[-1]["ende"] < max(h, 6.0) * 1.2:
            gruppen[-1]["t"] += " " + t["t"]
            gruppen[-1]["ende"] = t["x"] + breite
            continue
        gruppen.append({"x": t["x"], "t": t["t"], "ende": t["x"] + breite, "h": h})
    return gruppen


def _kopf_aus(teile: list[dict[str, Any]]) -> list[tuple[float, str]] | None:
    if len(teile) < 2:
        return None
    felder: list[tuple[float, str]] = []
    for t in teile:
        f = _feld(t["t"])
        if f is None:
            return None
        if felder and felder[-1][1] == f and f not in ("behandlung",):
            continue
        felder.append((t["x"], f))
    if len(felder) < 2 or felder[0][1] not in ERSTE_SPALTE:
        return None
    return felder


def _spaltenkopf(teile: list[dict[str, Any]]) -> list[tuple[float, str]] | None:
    """Spaltenköpfe einer Tabelle; auch wenn eine Beschriftung in mehreren Stücken steht."""
    return _kopf_aus(teile) or (_kopf_aus(_gruppen(teile)) if len(teile) <= 40 else None)


def positionen_info(seiten: list[dict[str, Any]]) -> dict[str, Any]:
    """Aufbau der PDF in Zahlen (ohne Inhalte) – um zu sehen, warum das Lesen über Positionen nicht klappt."""
    teile = [t for s in seiten for t in s["teile"]]
    n = len(teile)
    laengen = sorted(len(t["t"]) for t in teile)
    info: dict[str, Any] = {
        "seiten": len(seiten), "teile": n, "zeichen_median": laengen[n // 2] if n else 0,
        "einzelzeichen_anteil": round(sum(1 for x in laengen if x <= 1) / n, 2) if n else 0,
        "formate": sorted({f"{round(s['breite'])}x{round(s['hoehe'])}" for s in seiten})[:3],
        "titel_einzeln": 0, "titel_in_mehreren_stuecken": 0, "kopf_erkannt": 0, "kopf_teilweise": [],
    }
    for s in seiten:
        for z in pdf_lesen.zeilen(s["teile"]):
            if bereich_titel(z["text"]):
                info["titel_einzeln" if len(z["teile"]) == 1 else "titel_in_mehreren_stuecken"] += 1
            if _spaltenkopf(z["teile"]):
                info["kopf_erkannt"] += 1
                continue
            felder = [_feld(t["t"]) for t in z["teile"]]
            if sum(1 for f in felder if f) >= 2 and len(info["kopf_teilweise"]) < 6 and len(z["teile"]) <= 20:
                info["kopf_teilweise"].append({
                    "seite": s["nr"], "stuecke": len(z["teile"]),
                    "felder": [f or ("?" + str(len(t["t"])) + ("z" if any(c.isdigit() for c in t["t"]) else ""))
                               for f, t in zip(felder, z["teile"])]})
    return info


def _spalte_fuer(spalten: list[tuple[float, str]], x: float) -> str | None:
    feld = None
    for start, f in spalten:
        if x + 4.0 >= start:
            feld = f
        else:
            break
    return feld


# ---------------------------------------------------------------- Datensatz → Leistung

def satz_zu_zeile(satz: dict[str, Any], unsicher: bool = False) -> dict[str, Any] | None:
    z = {f: zellen.zelle(zeilen) for f, zeilen in satz["zellen"].items()}
    bereich = satz["bereich"]
    zeile: dict[str, Any] = {"bereich": bereich, "quelle_art": "leistungsauskunft", "seite": satz.get("seite")}
    if bereich == "sonstige":
        zeile["bereich_name"] = satz.get("bereich_name")
    if "zeitraum" in z:
        zeile["von"], zeile["bis"] = zellen.zeitraum(z["zeitraum"])
    if "verordnet" in z:
        zeile["verordnet"] = zellen.datum(z["verordnet"])
    if "abgabe" in z:
        zeile["abgabe"] = zellen.datum(z["abgabe"])
    if z.get("erbringer"):
        zeile["erbringer"] = zellen.erbringer(z["erbringer"])
    if z.get("verordner"):
        zeile["verordner"] = zellen.erbringer(z["verordner"])
    if z.get("diagnose"):
        zeile["diagnosen"] = zellen.diagnosen(z["diagnose"])
    if bereich == "zahn" and z.get("behandlung"):
        zeile["leistungen"] = zellen.zahn_leistungen(z["behandlung"])
    elif bereich == "krankenhaus" and z.get("behandlung"):
        zeile["leistungen"] = zellen.kh_leistungen(z["behandlung"])
    elif z.get("behandlung"):
        zeile["leistungen"] = [{"t": z["behandlung"], "code": "", "art": "", "n": 1}]
    if z.get("arzneimittel"):
        zeile["arzneimittel"] = zellen.arzneimittel(z["arzneimittel"])
    if z.get("leistung"):
        lst = zellen.hilfsmittel_leistungen(z["leistung"])
        zeile["leistungen"] = lst or [{"t": z["leistung"], "code": "", "art": "", "n": 1}]
    return zeile_fertig(zeile, unsicher)


def zeile_fertig(zeile: dict[str, Any], unsicher: bool = False) -> dict[str, Any] | None:
    """Hauptdatum setzen, leere Datensätze verwerfen."""
    haupt = zeile.get("von") or zeile.get("verordnet") or zeile.get("abgabe")
    if not haupt:
        return None
    zeile["datum"] = haupt
    if zeile["bereich"] == "arznei":
        zeile["datum"] = zeile.get("verordnet") or zeile.get("abgabe") or haupt
    if unsicher:
        zeile["unsicher"] = True
    for leer in [k for k, v in zeile.items() if v in (None, [], "")]:
        zeile.pop(leer)
    return zeile


# ---------------------------------------------------------------- Weg 2: Text (Spalten zeilenweise vermischt)

_KOPF_ZEILE = re.compile(r"^(Zeitraum|verordnet am)\b")
_ADRESSE_ANFANG = [
    re.compile(r"^[A-ZÄÖÜ][\wäöüß.\-]*(?:\s[\wäöüß.\-]+){0,4}\s\d+\s?[a-zA-Z]?(?:\s?-\s?\d+)?,\s*(?:\d{5}\s+)?"),
    re.compile(r"^\d{5}\s+[A-ZÄÖÜ][^()]*?\(\d{9}(?:,\s*\d{9})?\)\s*"),
    re.compile(r"^[A-ZÄÖÜ][^()]*?\(\d{9},\s*\d{9}\)\s*"),
    re.compile(r"^\(\d{9}\)\s*"),
    re.compile(r"^\d{5}\s+[A-ZÄÖÜ][\wäöüß\-]+\s*"),
]


def aus_text(text: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    bereich: str | None = None
    bereich_name = ""
    saetze: list[dict[str, Any]] = []
    aktuell: dict[str, Any] | None = None
    for roh in (text or "").splitlines():
        z = re.sub(r"\s+", " ", roh).strip()
        if not z or KENNUNG.fullmatch(z) or _FUSS.search(z):
            continue
        neu = bereich_titel(z)
        if neu:
            bereich, bereich_name, aktuell = neu, z, None
            continue
        if _KOPF_ZEILE.match(z) and len(_alle_felder(z)) >= 2:
            continue
        if bereich is None:
            continue
        if _DATUM_ANFANG.match(z) and (aktuell is None or not aktuell["erwartet_bis"]):
            aktuell = {"bereich": bereich, "bereich_name": bereich_name, "zeilen": [], "erwartet_bis":
                       bool(re.match(r"^\d{1,2}\.\d{1,2}\.\d{4}\s+bis\b", z)) and bereich not in ("arznei",)}
            saetze.append(aktuell)
        elif aktuell is not None and aktuell["erwartet_bis"] and _DATUM_ANFANG.match(z):
            aktuell["erwartet_bis"] = False
        if aktuell is None:
            continue
        aktuell["zeilen"].append(z)
    aus = [zeile for s in saetze if (zeile := _text_satz(s))]
    return aus, {"weg": "text", "datensaetze": len(saetze)}


def _text_satz(satz: dict[str, Any]) -> dict[str, Any] | None:
    zeilen_txt = satz["zeilen"]
    bereich = satz["bereich"]
    voll = zellen.codes_reparieren(" ".join(zeilen_txt))
    daten = zellen.alle_daten(" ".join(zeilen_txt[:4]))
    zeile: dict[str, Any] = {"bereich": bereich, "quelle_art": "leistungsauskunft"}
    if bereich == "sonstige":
        zeile["bereich_name"] = satz.get("bereich_name")
    erste = zeilen_txt[0]
    if bereich in ("arznei", "hilfsmittel"):
        zeile["verordnet"] = daten[0] if daten else None
        # verordnet von: nach dem ersten Datum bis zum ersten Komma
        m = re.match(r"^\d{1,2}\.\d{1,2}\.\d{4}\s+(.+?),", erste)
        if m:
            zeile["verordner"] = zellen.erbringer(m.group(1))
            nr = re.search(r"(\d{9}),\s*(\d{9})(?!\))", voll)
            if nr and zeile["verordner"]:
                _nummern_setzen(zeile["verordner"], [nr.group(1), nr.group(2)])
        zweit = re.match(r"^\d{1,2}\.\d{1,2}\.\d{4}\s+.+?,\s*(\d{1,2}\.\d{1,2}\.\d{4})(?:\s+bis)?\s+(.+?),", erste)
        if bereich == "arznei":
            zeile["abgabe"] = daten[1] if len(daten) > 1 else None
            zeile["arzneimittel"] = _arznei_aus_zeilen(zeilen_txt)
        else:
            if len(daten) > 1:
                zeile["von"] = daten[1]
                zeile["bis"] = daten[2] if len(daten) > 2 else None
            zeile["leistungen"] = zellen.hilfsmittel_leistungen(voll)
        if zweit:
            zeile["erbringer"] = zellen.erbringer(zweit.group(2))
            ik = re.findall(r"\((\d{9})\)", voll)
            if ik and zeile["erbringer"]:
                _nummern_setzen(zeile["erbringer"], ik[:1])
        return zeile_fertig(zeile, unsicher=True)
    # Zeitraum-Bereiche: ambulant, zahn, krankenhaus, sonstige
    zeile["von"] = daten[0] if daten else None
    zeile["bis"] = daten[1] if len(daten) > 1 else None
    m = re.match(r"^\d{1,2}\.\d{1,2}\.\d{4}(?:\s+bis)?\s+(.+?),", erste)
    if m:
        zeile["erbringer"] = zellen.erbringer(m.group(1))
        nr = re.search(r"\((\d{9})(?:,\s*(\d{9}))?\)", voll)
        if nr and zeile["erbringer"]:
            _nummern_setzen(zeile["erbringer"], [g for g in nr.groups() if g])
    inhalt = _inhalt(zeilen_txt)
    if bereich in ("ambulant", "krankenhaus"):
        ohne = zellen.codes_reparieren(re.sub(r"Kein Leistungstext vorhanden", " ", inhalt))
        diag = zellen.diagnosen(ohne)
        for d in diag:
            d["t"] = re.sub(r"\s+", " ", re.sub(r"\(\d-[^)]*\)", " ", d["t"])).strip()
        zeile["diagnosen"] = diag
    if bereich == "zahn":
        zeile["leistungen"] = zellen.zahn_leistungen(inhalt)
    elif bereich == "krankenhaus":
        zeile["leistungen"] = zellen.kh_leistungen(inhalt)
    return zeile_fertig(zeile, unsicher=True)


def _nummern_setzen(e: dict[str, Any], nummern: list[str]) -> None:
    from . import wissen  # noqa: PLC0415

    lanr = next((n for n in nummern if wissen.lanr_gueltig(n)), None)
    andere = [n for n in nummern if n != lanr]
    if lanr:
        e["lanr"] = lanr
        fg = wissen.fachgruppe(lanr)
        e["fach"], e["fach_name"] = (fg[0], fg[1]) if fg else (None, None)
    if andere and not e.get("nr"):
        e["nr"] = andere[0]
    e["key"] = zellen.erbringer_schluessel(e)


_ORT_FOLGT = re.compile(r"^(?:\d{1,2}\.\d{1,2}\.\d{4}\s+)?[A-ZÄÖÜ][^()]*?\(\d{9}")


def _inhalt(zeilen_txt: list[str]) -> str:
    """Inhaltsspalte: Datum und Leistungserbringer vom Zeilenanfang der ersten Zeilen entfernen."""
    teile = []
    for i, z in enumerate(zeilen_txt):
        z = re.sub(r"^\d{1,2}\.\d{1,2}\.\d{4}(?:\s+bis)?\s*", "", z)
        if i == 0:
            z = re.sub(r"^[^,]+,\s*", "", z, count=1)  # Name
        if i < 4:
            for muster in _ADRESSE_ANFANG:
                neu = muster.sub("", z, count=1)
                if neu != z:
                    # „Str. 1, 12345 Musterstadt der …“: Ort mit entfernen, außer der Ort steht in der nächsten Zeile
                    if muster is _ADRESSE_ANFANG[0] and re.search(r"\d{5}\s+$", z[: len(z) - len(neu)]):
                        naechste = zeilen_txt[i + 1] if i + 1 < len(zeilen_txt) else ""
                        if not _ORT_FOLGT.match(naechste):
                            neu = re.sub(r"^[A-ZÄÖÜ][\wäöüß\-]+\s*", "", neu, count=1)
                    z = neu
                    break
        teile.append(z)
    return zellen.codes_reparieren(" ".join(teile))


_ARZNEI_ENDE = re.compile(r"\((\d{7,8}),?$")


def _arznei_aus_zeilen(zeilen_txt: list[str]) -> list[dict[str, Any]]:
    """Arzneimittelnamen stehen am Zeilenende und sind großgeschrieben – Ende jeder Zeile einsammeln."""
    stuecke = []
    for z in zeilen_txt:
        tokens = z.split(" ")
        ende: list[str] = []
        for tok in reversed(tokens):
            if re.search(r"[a-zäöüß]", tok) or re.fullmatch(r"\(?\d{9}\)?,?", tok):
                break
            if tok.endswith(",") and not _ARZNEI_ENDE.match(tok):
                break
            if _DATUM_ANFANG.match(tok):
                break
            ende.insert(0, tok)
        if ende:
            stuecke.append(" ".join(ende))
    return zellen.arzneimittel(" ".join(stuecke))
