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
from collections import Counter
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
    (re.compile(r"^Verordnungsdatum", re.IGNORECASE), "verordnet"),
    (re.compile(r"^Leistungsdatum", re.IGNORECASE), "zeitraum"),
    (re.compile(r"^(?:Leistungs|Behandlungs)?zeitraum", re.IGNORECASE), "zeitraum"),
    (re.compile(r"^(Datum|Behandlungsdatum)$", re.IGNORECASE), "zeitraum"),
    (re.compile(r"^(Einrichtung|Leistungserbringer|Lieferant)", re.IGNORECASE), "erbringer"),
    (re.compile(r"Diagnose", re.IGNORECASE), "diagnose"),
    (re.compile(r"^Arzneimittel", re.IGNORECASE), "arzneimittel"),
    (re.compile(r"^Erbrachte Leistung", re.IGNORECASE), "leistung"),
    (re.compile(r"Behandlung|Leistung", re.IGNORECASE), "behandlung"),
]
ERSTE_SPALTE = {"zeitraum", "verordnet"}
ZWEITE_SPALTE = {"erbringer", "verordner"}
_VERORDNUNG_BEREICHE = ("arznei", "hilfsmittel", "heilmittel")
_ERSTE_BESCHRIFTUNG = re.compile(r"^(?:verordnet(?!\s+von)|(?:Leistungs|Behandlungs)?zeitraum|Datum|Zeit-)",
                                 re.IGNORECASE)
_ALLGEMEINE_WOERTER = {"am", "von", "bis", "verordnet", "zeitraum", "datum"}
_FUSS = re.compile(r"^Leistungsauskunft für |\bSeite \d+\s*/\s*\d+\b")
_DATUM_ANFANG = re.compile(r"^\d{1,2}\.\d{1,2}\.\d{4}")


def ist_leistungsauskunft(text: str) -> bool:
    # ohne Leerzeichen vergleichen: gesperrt gesetzte Überschriften kommen als „LE IS TU N G S …“ an
    kopf = re.sub(r"\s+", "", (text or "")[:4000])
    return "LEISTUNGSAUSKUNFT" in kopf and ("Versichertennummer" in kopf or "Leistungsbereiche" in kopf)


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
    """Datensätze aus den Textstücken der PDF (Spalten nach x-Position).

    Erst werden Bereichstitel, Spaltenköpfe und Datenzeilen bestimmt, dann die Spaltenanfänge an den Daten
    ausgerichtet (stehen die Daten einer Spalte durchgehend etwas links von ihrer Beschriftung, beginnt die Spalte
    dort) und zuletzt die Zeilen zu Datensätzen zusammengefasst.
    """
    stat: dict[str, Any] = {"weg": "positionen", "seiten": len(seiten), "ohne_spalte": 0, "zusammengezogen": 0}
    ereignisse: list[tuple[str, Any, Any]] = []  # (art, inhalt, seite)
    bereich: str | None = None
    for seite in seiten:
        hoehe = seite["hoehe"] or 842.0
        for zeile in pdf_lesen.zeilen(seite["teile"]):
            text = zeile["text"]
            if not text:
                continue
            if zeile["y"] < hoehe * 0.13 and KENNUNG.fullmatch(text.replace(" ", "")):
                continue
            if zeile["y"] > hoehe * 0.85 and _FUSS.search(text):
                continue
            neu = bereich_titel(text) if len(zeile["teile"]) == 1 else None
            if neu:
                bereich = neu
                ereignisse.append(("titel", (neu, text), seite["nr"]))
                continue
            kopf = _spaltenkopf(zeile["teile"], bereich)
            if kopf:
                if bereich is None:
                    bereich = "sonstige"
                ereignisse.append(("kopf", {"felder": kopf, "x": Counter()}, seite["nr"]))
                continue
            if len(zeile["teile"]) == 1 and len(_alle_felder(text)) >= 3:
                stat["zusammengezogen"] += 1  # Spalten in einem Stück – Positionen helfen hier nicht
            for art, inhalt, _nr in reversed(ereignisse):
                if art == "kopf":
                    inhalt["x"].update(round(t["x"]) for t in zeile["teile"])
                    break
                if art == "titel":
                    break
            ereignisse.append(("daten", zeile, seite["nr"]))

    bereich, bereich_name = None, ""
    spalten: list[tuple[float, str]] | None = None
    saetze: list[dict[str, Any]] = []
    aktuell: dict[str, Any] | None = None
    aufbau: dict[str, dict[str, Any]] = {}
    for art, inhalt, seite_nr in ereignisse:
        if art == "titel":
            (bereich, bereich_name), spalten, aktuell = inhalt, None, None
            continue
        if art == "kopf":
            kopf = inhalt["felder"]
            if bereich is None:
                bereich, bereich_name = "sonstige", "Sonstige Leistungen"
            if kopf[0][0] == 0.0 and kopf[0][1] not in {f for _x, f in kopf[1:]}:
                stat["kopf_ergaenzt"] = stat.get("kopf_ergaenzt", 0) + 1
            stat["koepfe"] = stat.get("koepfe", 0) + 1
            ausgerichtet = _an_daten_ausrichten(kopf, inhalt["x"])
            if ausgerichtet != kopf:
                stat["kopf_ausgerichtet"] = stat.get("kopf_ausgerichtet", 0) + 1
            # die erste Spalte reicht bis zum linken Rand (Daten stehen manchmal etwas links vom Spaltenkopf)
            spalten, aktuell = [(0.0, ausgerichtet[0][1])] + ausgerichtet[1:], None
            if bereich not in aufbau:
                aufbau[bereich] = {"kopf": [[f, round(x)] for x, f in kopf],
                                   "spalten": [[f, round(x)] for x, f in spalten],
                                   "daten_x": [[x, n] for x, n in inhalt["x"].most_common(12)], "beispiele": [],
                                   "teile": 0, "ueberlang": 0}
            continue
        zeile = inhalt
        if not bereich or not spalten:
            continue
        zellen_zeile: dict[str, list[dict[str, Any]]] = {}
        a = aufbau.get(bereich)
        for teil in zeile["teile"]:
            feld = _spalte_fuer(spalten, teil["x"])
            if feld is None:
                stat["ohne_spalte"] += 1
                continue
            zellen_zeile.setdefault(feld, []).append(teil)
            if a is not None:
                # Stücke, die weit in die nächste Spalte reichen, sind vermutlich zusammengezogene Zellen
                a["teile"] += 1
                naechste = next((x for x, _f in spalten if x > teil["x"] + 4.0), None)
                if naechste is not None and teil["x"] + len(teil["t"]) * (teil.get("h") or 8.0) * 0.45 > naechste + 15:
                    a["ueberlang"] += 1
        texte = {f: pdf_lesen.zusammensetzen(t) for f, t in zellen_zeile.items()}
        erste = spalten[0][1]
        beginn = texte.get(erste, "")
        if beginn and _DATUM_ANFANG.match(beginn) and (aktuell is None or not aktuell["erwartet_bis"]):
            aktuell = {"bereich": bereich, "bereich_name": bereich_name, "zellen": {}, "seite": seite_nr,
                       "erwartet_bis": False}
            saetze.append(aktuell)
            beispiele = aufbau.get(bereich, {}).get("beispiele")
            if beispiele is not None and len(beispiele) < 3:
                beispiele.append(aktuell)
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
    for a in aufbau.values():  # Zellen der ersten Datensätze nur als Gestalt (Länge, Art) – ohne Inhalt
        a["beispiele"] = [{f: [_gestalt(t) for t in zeilen] for f, zeilen in s["zellen"].items()}
                          for s in a["beispiele"]]
    stat["aufbau"] = aufbau
    return zeilen_aus, stat


def _an_daten_ausrichten(kopf: list[tuple[float, str]], xs: Counter) -> list[tuple[float, str]]:
    """Spaltenanfang an die linke Kante der Daten legen, wenn diese durchgehend etwas links der Beschriftung liegt."""
    if not xs:
        return kopf
    aus: list[tuple[float, str]] = [kopf[0]]
    for i in range(1, len(kopf)):
        x, feld = kopf[i]
        vorher = aus[-1][0]
        kandidaten = [(n, kx) for kx, n in xs.items() if vorher + 10 < kx < x - 3 and kx >= x - 25 and n >= 3]
        if kandidaten:
            n, kx = max(kandidaten)
            if n >= 0.5 * xs.get(round(x), 0):
                x = float(kx)
        aus.append((x, feld))
    return aus


_PZN = re.compile(r"(?<!\d)\d{7,8}(?!\d)")
_NEUN = re.compile(r"(?<!\d)\d{9}(?!\d)")
_ICD = re.compile(r"\b[A-TV-Z]\d{2}(?:\.\d{1,2})?\b")


def _gestalt(text: str) -> str:
    """Gestalt einer Zellzeile ohne Inhalt: Länge und was darin vorkommt (Datum, Nummern, Codes, „bis“)."""
    zeichen = str(len(text))
    daten = len(re.findall(r"\d{1,2}\.\d{1,2}\.\d{4}", text))
    if daten:
        zeichen += f"d{daten}"
    if re.search(r"\bbis\b", text):
        zeichen += "b"
    if _NEUN.search(text):
        zeichen += "n"
    if _PZN.search(text):
        zeichen += "p"
    if _ICD.search(text):
        zeichen += "i"
    if not daten and zeichen == str(len(text)) and any(c.isdigit() for c in text):
        zeichen += "z"
    return zeichen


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


def _kopf_aus(teile: list[dict[str, Any]], bereich: str | None = None,
              locker: bool = False) -> list[tuple[float, str]] | None:
    """Spaltenköpfe aus den Stücken einer Zeile.

    Streng: alle Stücke sind Beschriftungen, die erste gehört zur ersten Spalte (Zeitraum, verordnet am).
    Locker (erst nach einem Bereichstitel): die Beschriftung der ersten Spalte darf fehlen – sie steht in manchen
    Ausgaben etwas höher oder tiefer als die übrigen – und hinter der letzten Beschriftung dürfen weitere Stücke
    auf gleicher Höhe stehen. Die fehlende erste Spalte beginnt dann am linken Rand.
    """
    if len(teile) < 2:
        return None
    felder: list[tuple[float, str]] = []
    davor: dict[str, Any] | None = None
    for i, t in enumerate(teile):
        f = _feld(t["t"])
        if locker and f and len(t["t"]) > 45:
            return None  # lange Stücke sind Zellinhalte, keine Beschriftung
        if f is None:
            if not locker:
                return None
            if not felder:
                # vor der ersten bekannten Beschriftung: höchstens eine eigene Beschriftung der ersten Spalte
                if davor is not None or re.search(r"\d", t["t"]) or len(t["t"]) > 30:
                    return None
                davor = t
                continue
            if any(_feld(u["t"]) for u in teile[i + 1:]):
                return None  # Fremdes zwischen den Beschriftungen: keine Kopfzeile
            break
        if felder and felder[-1][1] == f and f not in ("behandlung",):
            continue
        felder.append((t["x"], f))
    if len(felder) < 2 or any(b[0] <= a[0] + 2.0 for a, b in zip(felder, felder[1:])):
        return None  # Beschriftungen übereinander statt nebeneinander: Positionen unbrauchbar
    namen = [f for _x, f in felder]
    if namen[0] in ERSTE_SPALTE:
        return None if davor is not None else felder
    ohne_behandlung = [f for f in namen if f != "behandlung"]
    if not locker or namen[0] not in ZWEITE_SPALTE or len(set(ohne_behandlung)) < len(ohne_behandlung):
        return None
    erste = "verordnet" if namen[0] == "verordner" or bereich in _VERORDNUNG_BEREICHE else "zeitraum"
    if erste in namen:
        return None
    return [(davor["x"] if davor else 0.0, erste)] + felder


def _spaltenkopf(teile: list[dict[str, Any]], bereich: str | None = None) -> list[tuple[float, str]] | None:
    """Spaltenköpfe einer Tabelle; auch wenn eine Beschriftung in mehreren Stücken steht."""
    for locker in (False, True):
        if locker and bereich is None:
            break
        kopf = _kopf_aus(teile, bereich, locker) or (
            _kopf_aus(_gruppen(teile), bereich, locker) if len(teile) <= 40 else None)
        if kopf:
            return kopf
    return None


def _kennung(t: dict[str, Any]) -> str:
    """Art eines Textstücks ohne seinen Inhalt: Spaltenbeschriftung, allgemeines Wort oder nur Länge."""
    text = t["t"]
    f = _feld(text)
    if f:
        return f
    if text.lower() in _ALLGEMEINE_WOERTER:
        return "~" + text.lower()
    if _ERSTE_BESCHRIFTUNG.match(text) and len(text) <= 20:
        return "~erste"
    zeichen = "?" + str(len(text))
    if re.search(r"\d{1,2}\.\d{1,2}\.\d{4}", text):
        zeichen += "d"
    elif any(c.isdigit() for c in text):
        zeichen += "z"
    return zeichen


def positionen_info(seiten: list[dict[str, Any]]) -> dict[str, Any]:
    """Aufbau der PDF in Zahlen (ohne Inhalte) – um zu sehen, warum das Lesen über Positionen nicht klappt.

    Textstücke erscheinen nur als Spaltenbeschriftung („erbringer“), als allgemeines Wort („~am“) oder als Länge
    mit Kennzeichen für Ziffern („?12z“) bzw. ein Datum („?10d“) – nie mit ihrem Text.
    """
    teile = [t for s in seiten for t in s["teile"]]
    n = len(teile)
    laengen = sorted(len(t["t"]) for t in teile)
    info: dict[str, Any] = {
        "pypdf": pdf_lesen.pypdf_version(),
        "seiten": len(seiten), "teile": n, "zeichen_median": laengen[n // 2] if n else 0,
        "einzelzeichen_anteil": round(sum(1 for x in laengen if x <= 1) / n, 2) if n else 0,
        "formate": sorted({f"{round(s['breite'])}x{round(s['hoehe'])}" for s in seiten})[:3],
        "formulare": sum(s.get("formulare", 0) for s in seiten),
        "doppelt_verworfen": sum(s.get("doppelt", 0) for s in seiten),
        "mehrzeilig": sum(s.get("mehrzeilig", 0) for s in seiten),
        "position_korrigiert": sum(s.get("korrigiert", 0) for s in seiten),
        "getrennt": sum(s.get("getrennt", 0) for s in seiten),
        "titel_einzeln": 0, "titel_in_mehreren_stuecken": 0, "kopf_erkannt": 0, "kopf_ergaenzt": 0,
        "kopf_teilweise": [], "umgebung": [],
    }
    bereich: str | None = None
    for s in seiten:
        liste = pdf_lesen.zeilen(s["teile"])
        hoehen = sorted(t["h"] for t in s["teile"] if t.get("h"))
        mh = hoehen[len(hoehen) // 2] if hoehen else 9.0
        for i, z in enumerate(liste):
            titel = bereich_titel(z["text"])
            if titel:
                info["titel_einzeln" if len(z["teile"]) == 1 else "titel_in_mehreren_stuecken"] += 1
                if len(z["teile"]) == 1:
                    bereich = titel
                continue
            felder = [_feld(t["t"]) for t in z["teile"]]
            if sum(1 for f in felder if f) < 2:
                continue
            kopf = _spaltenkopf(z["teile"], bereich)
            if kopf:
                streng = _spaltenkopf(z["teile"], None)
                info["kopf_erkannt" if streng else "kopf_ergaenzt"] += 1
            elif len(info["kopf_teilweise"]) < 6 and len(z["teile"]) <= 20:
                info["kopf_teilweise"].append({"seite": s["nr"], "stuecke": len(z["teile"]),
                                               "felder": [_kennung(t) for t in z["teile"]]})
            if s["nr"] > 1 and len(info["umgebung"]) < 3 and (not kopf or not _spaltenkopf(z["teile"], None)):
                nachbarn = []
                for j in range(max(0, i - 3), min(len(liste), i + 4)):
                    dy = liste[j]["y"] - z["y"]
                    if abs(dy) > mh * 4:
                        continue
                    nachbarn.append({"dy": round(dy, 1), "stuecke": [
                        [round(t["x"]), _kennung(t), round(t.get("h") or 0, 1)] for t in liste[j]["teile"][:14]]})
                info["umgebung"].append({"seite": s["nr"], "hoehe_median": round(mh, 1), "zeilen": nachbarn})
    return info


def _spalte_fuer(spalten: list[tuple[float, str]], x: float) -> str | None:
    feld = None
    for start, f in spalten:
        if x + 4.0 >= start:
            feld = f
        else:
            break
    return feld


def abgleich(pos: list[dict[str, Any]], txt: list[dict[str, Any]]) -> dict[str, Any]:
    """Ergebnis über Positionen mit dem Textweg vergleichen (nur Zahlen).

    Der Textweg trennt Datensätze zuverlässig am Datum. Stimmen die Daten (Bereich + Datum) beider Wege kaum
    überein, sind die Positionen in dieser PDF verschoben – dann ist der Textweg die bessere Wahl. Zusätzlich wird
    verglichen, ob dieselben Diagnose-Codes und PZN bei denselben Datensätzen landen.
    """
    a = Counter((z["bereich"], z.get("datum")) for z in pos)
    b = Counter((z["bereich"], z.get("datum")) for z in txt)
    gemeinsam = sum((a & b).values())
    praezision = gemeinsam / len(pos) if pos else 0.0
    abdeckung = gemeinsam / len(txt) if txt else 1.0

    def codes(zeilen: list[dict[str, Any]]) -> dict[tuple[str, str], set[str]]:
        aus: dict[tuple[str, str], set[str]] = {}
        for z in zeilen:
            schl = (z["bereich"], z.get("datum") or "")
            menge = aus.setdefault(schl, set())
            menge.update(d.get("icd") for d in z.get("diagnosen") or [] if d.get("icd"))
            menge.update(m.get("pzn") for m in z.get("arzneimittel") or [] if m.get("pzn"))
        return aus

    cp, ct = codes(pos), codes(txt)
    vergleich = [(cp[k], ct[k]) for k in cp.keys() & ct.keys() if cp[k] or ct[k]]
    codes_gleich = sum(1 for x, y in vergleich if x == y)
    return {"positionen": len(pos), "text": len(txt), "gemeinsam": gemeinsam,
            "praezision": round(praezision, 2), "abdeckung": round(abdeckung, 2),
            "codes_verglichen": len(vergleich), "codes_gleich": codes_gleich,
            "passt": not txt or (praezision >= 0.8 and abdeckung >= 0.6)}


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
        if not z or KENNUNG.fullmatch(z.replace(" ", "")) or _FUSS.search(z):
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
