"""Zuzahlungen und Belastungsgrenze (§ 61, § 62 SGB V) – je Kalenderjahr für den ganzen Haushalt.

Reine Logik ohne Home Assistant (testbar mit ``python -m pytest tests``). Eingaben je Jahr (Einnahmen, Angehörige,
chronisch krank, welche Zuzahlungen zählen, Stand des Antrags) und eigene Belege stehen im Speicher der Integration;
die Zuzahlungen aus den Kassendaten kommen aus den zusammengeführten Zeilen der Auswertung (Patientenquittung:
Zuzahlung bzw. Eigenanteil je Leistung).

Gerechnet wird wie bei der Kasse: Bruttoeinnahmen aller im Haushalt minus Familienabschläge = maßgebliche Einnahmen,
davon 2 % (1 %, wenn jemand im Haushalt schwerwiegend chronisch krank ist) = Belastungsgrenze. Angerechnet werden nur
gesetzliche Zuzahlungen – Eigenanteile beim Zahnersatz und Beträge zu ambulanter Behandlung nicht.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any

from . import wissen

# Arten von Zuzahlungen; "rechnung" sagt, wie sich der Betrag aus Preis oder Tagen ergibt (für eigene Belege)
ARTEN: dict[str, dict[str, str]] = {
    "arznei": {"name": "Arznei- und Verbandmittel", "icon": "mdi:pill", "rechnung": "preis"},
    "hilfsmittel": {"name": "Hilfsmittel", "icon": "mdi:medical-bag", "rechnung": "preis"},
    "heilmittel": {"name": "Heilmittel (z. B. Physiotherapie)", "icon": "mdi:human-handsup", "rechnung": "verordnung"},
    "krankenhaus": {"name": "Krankenhaus", "icon": "mdi:hospital-building", "rechnung": "tage"},
    "reha": {"name": "Reha und Vorsorge (stationär)", "icon": "mdi:bed-outline", "rechnung": "tage"},
    "fahrkosten": {"name": "Fahrkosten", "icon": "mdi:car-outline", "rechnung": "preis"},
    "pflege": {"name": "Häusliche Krankenpflege", "icon": "mdi:home-heart", "rechnung": "verordnung"},
    "haushaltshilfe": {"name": "Haushaltshilfe", "icon": "mdi:broom", "rechnung": "preis"},
    "sonstige": {"name": "Sonstige gesetzliche Zuzahlung", "icon": "mdi:dots-horizontal-circle-outline",
                 "rechnung": ""},
}
# Bereiche der Kassendaten mit gesetzlicher Zuzahlung (Zahnersatz-Eigenanteile und ambulante Behandlung zählen nicht)
BEREICH_ART = {"arznei": "arznei", "hilfsmittel": "hilfsmittel", "heilmittel": "heilmittel",
               "krankenhaus": "krankenhaus", "sonstige": "sonstige"}
QUELLEN = {"beides": "Kassendaten und eigene Belege (Doppelte zählen einmal)", "kasse": "nur Kassendaten",
           "belege": "nur eigene Belege"}
ANTRAG = {"offen": "noch nicht beantragt", "vorauszahlung": "Vorauszahlung geleistet", "beantragt": "beantragt",
          "befreit": "befreit (Ausweis liegt vor)", "erstattet": "erstattet", "abgelehnt": "abgelehnt"}
HAUSHALT_FELDER = ("partner", "kinder", "weitere", "chronisch", "quelle")
DOPPELT_TAGE = 7  # eigener Beleg und Kassenzeile mit gleichem Betrag höchstens so viele Tage auseinander = doppelt
VERJAEHRUNG_JAHRE = 4  # § 45 SGB I: vier Jahre nach Ende des Kalenderjahres
FRIST_WARNUNG_TAGE = 90
HINWEIS_AB_EUR = 100.0  # Zuzahlungen eines Jahres ohne Einnahmen: ab diesem Betrag ein Hinweis
STEIGERUNG_2027 = 1.5  # Zuzahlungen ab 2027 um höchstens 50 % höher (Mindest- und Höchstbeträge, Tagessätze)


# ---------------------------------------------------------------- Hilfen

def _d(iso: Any) -> date | None:
    try:
        return date.fromisoformat(str(iso)[:10]) if iso else None
    except ValueError:
        return None


def _zahl(x: Any) -> float:
    """Betrag als Zahl; Text auch deutsch geschrieben („1.234,56 €“)."""
    if isinstance(x, str):
        x = x.strip().replace("€", "").replace(" ", "")
        if "," in x:
            x = x.replace(".", "").replace(",", ".")
    try:
        return round(float(x), 2)
    except (TypeError, ValueError):
        return 0.0


def _ganz(x: Any) -> int:
    try:
        return max(0, int(float(x)))
    except (TypeError, ValueError):
        return 0


def eur(x: float | None) -> str:
    """1234.5 → „1.234,50 €“."""
    if x is None:
        return "–"
    text = f"{x:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return f"{text} €"


def regel_name(jahr: int) -> str:
    return "ab_2027" if jahr >= 2027 else "bis_2026"


def regel(jahr: int) -> dict[str, Any]:
    return wissen.ZUZAHLUNG_REGELN[regel_name(jahr)]


def werte(jahr: int) -> dict[str, Any]:
    """Bezugsgröße und Freibetrag je Kind; für Jahre ohne bekannte Werte die nächstliegenden (``geschaetzt``)."""
    if jahr in wissen.ZUZAHLUNG_WERTE:
        return {**wissen.ZUZAHLUNG_WERTE[jahr], "jahr_werte": jahr, "geschaetzt": False}
    bekannt = sorted(wissen.ZUZAHLUNG_WERTE)
    naechstes = bekannt[-1] if jahr > bekannt[-1] else bekannt[0]
    return {**wissen.ZUZAHLUNG_WERTE[naechstes], "jahr_werte": naechstes, "geschaetzt": True}


# ---------------------------------------------------------------- Zuzahlung einer Leistung

def zuzahlung_berechnen(art: str, jahr: int, preis: Any = None, tage: Any = None, bereits_tage: int = 0
                        ) -> float | None:
    """Gesetzliche Zuzahlung aus Preis bzw. Tagen (None, wenn sich nichts ausrechnen lässt).

    Packung, Hilfsmittel, Fahrt, Haushaltshilfe: 10 % zwischen Mindest- und Höchstbetrag, nie mehr als der Preis.
    Heilmittel, häusliche Krankenpflege: 10 % plus Betrag je Verordnung. Krankenhaus, Reha: Tagessatz je Tag
    (Krankenhaus höchstens 28 Tage im Jahr – ``bereits_tage`` sind die schon bezahlten Tage desselben Jahres).
    """
    r = regel(jahr)
    rechnung = (ARTEN.get(art) or {}).get("rechnung")
    if rechnung == "tage":
        n = _ganz(tage)
        if art == "krankenhaus":
            n = max(0, min(n, wissen.KRANKENHAUS_TAGE_MAX - _ganz(bereits_tage)))
        return round(n * r["tag"], 2) if _ganz(tage) else None
    p = _zahl(preis)
    if p <= 0:
        return None
    anteil = p * r["prozent"] / 100
    if rechnung == "verordnung":
        return round(anteil + r["verordnung"], 2)
    if rechnung == "preis":
        return round(min(p, max(r["min"], min(r["max"], anteil))), 2)
    return None


# ---------------------------------------------------------------- Eingaben

def einstellung_normal(e: dict[str, Any] | None) -> dict[str, Any]:
    """Eingaben eines Jahres in fester Form (fehlende Felder mit Standardwerten)."""
    e = e or {}
    einnahmen = []
    for x in e.get("einnahmen") or []:
        x = x if isinstance(x, dict) else {}
        betrag = _zahl(x.get("betrag"))
        if betrag > 0:
            einnahmen.append({"name": str(x.get("name") or "").strip()[:80] or "Einnahmen", "betrag": betrag})
    return {
        "einnahmen": einnahmen, "partner": bool(e.get("partner")), "kinder": _ganz(e.get("kinder")),
        "weitere": _ganz(e.get("weitere")), "chronisch": bool(e.get("chronisch")),
        "quelle": e.get("quelle") if e.get("quelle") in QUELLEN else "beides",
        "antrag": e.get("antrag") if e.get("antrag") in ANTRAG else "offen",
        "antrag_datum": str(e.get("antrag_datum"))[:10] if _d(e.get("antrag_datum")) else "",
        "erstattet": _zahl(e.get("erstattet")) or None, "notiz": str(e.get("notiz") or "")[:500],
    }


def beleg_normal(key: str, b: dict[str, Any]) -> dict[str, Any] | None:
    datum = _d(b.get("datum"))
    betrag = _zahl(b.get("betrag"))
    if not datum or betrag <= 0:
        return None
    art = b.get("art") if b.get("art") in ARTEN else "sonstige"
    return {"id": key, "datum": datum.isoformat(), "person": b.get("person") or "", "art": art, "betrag": betrag,
            "quelle": "beleg", "angerechnet": True, "grund": "", "notiz": str(b.get("notiz") or ""),
            "ort": str(b.get("ort") or ""), "preis": _zahl(b.get("preis")) or None, "tage": _ganz(b.get("tage")) or None,
            "berechnet": bool(b.get("berechnet"))}


def kassen_eintraege(zeilen: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Zuzahlungen und Eigenanteile aus den Kassendaten; angerechnet nur in Bereichen mit gesetzlicher Zuzahlung."""
    aus = []
    for z in zeilen:
        tag = _d(z.get("datum"))
        if not tag:
            continue
        for feld in ("zuzahlung", "eigenanteil"):
            betrag = _zahl(z.get(feld))
            if betrag <= 0:
                continue
            art = BEREICH_ART.get(z.get("bereich") or "")
            grund = "" if art else ("Eigenanteil beim Zahnersatz – keine gesetzliche Zuzahlung"
                                    if z.get("bereich") == "zahn" else "keine gesetzliche Zuzahlung")
            aus.append({"id": f"k:{z.get('id')}:{feld}", "zeile": z.get("id"), "datum": tag.isoformat(),
                        "person": z.get("person") or "", "art": art or "", "bereich": z.get("bereich"),
                        "betrag": betrag, "quelle": "kasse", "feld": feld, "angerechnet": bool(art), "grund": grund})
    return aus


# ---------------------------------------------------------------- Rechnen

def freibetraege(jahr: int, partner: bool, kinder: int, weitere: int) -> dict[str, Any]:
    """Familienabschläge nach § 62 Abs. 2 SGB V: erster Angehöriger 15 %, jeder weitere 10 % der Bezugsgröße, jedes
    Kind der steuerliche Freibetrag (Kinder nie mit 15 % oder 10 %)."""
    w = werte(jahr)
    bg = w["bezugsgroesse"]
    posten = []
    for i in range((1 if partner else 0) + max(0, weitere)):
        satz = 15 if i == 0 else 10
        wer = "Ehe- oder Lebenspartner" if partner and i == 0 else "weiterer Angehöriger"
        posten.append({"name": f"{wer} ({satz} % der Bezugsgröße)", "betrag": round(bg * satz / 100, 2),
                       "art": "angehoerig"})
    for i in range(max(0, kinder)):
        posten.append({"name": f"Kind {i + 1}" if kinder > 1 else "Kind", "betrag": float(w["kind"]), "art": "kind"})
    return {"posten": posten, "summe": round(sum(p["betrag"] for p in posten), 2), "bezugsgroesse": bg,
            "partner_betrag": round(bg * 0.15, 2), "weitere_betrag": round(bg * 0.10, 2), "kind_betrag": w["kind"],
            "geschaetzt": w["geschaetzt"], "jahr_werte": w["jahr_werte"], "quelle": w.get("quelle"),
            "vorbehalt": w.get("vorbehalt"), "vorbehalt_quelle": w.get("vorbehalt_quelle")}


def _passt(b: dict[str, Any], k: dict[str, Any]) -> bool:
    if abs(b["betrag"] - k["betrag"]) > 0.005:
        return False
    if abs((_d(b["datum"]) - _d(k["datum"])).days) > DOPPELT_TAGE:  # type: ignore[operator]
        return False
    if b["person"] and k["person"] and b["person"] != k["person"]:
        return False
    arten = {b["art"], k["art"]}
    return "sonstige" in arten or len(arten) == 1 or arten <= {"krankenhaus", "reha"}


def doppelte_finden(belege: list[dict[str, Any]], kasse: list[dict[str, Any]]) -> dict[str, str]:
    """Eigener Beleg → Kassenzeile mit gleichem Betrag (gleiche Person oder ohne, höchstens 7 Tage auseinander).

    Jede Kassenzeile deckt höchstens einen Beleg; bei mehreren passenden zählt die zeitlich nächste."""
    frei = [k for k in kasse if k["angerechnet"]]
    paare: dict[str, str] = {}
    for b in sorted(belege, key=lambda x: (x["datum"], x["id"])):
        kandidaten = [k for k in frei if _passt(b, k)]
        if not kandidaten:
            continue
        k = min(kandidaten, key=lambda k: (abs((_d(b["datum"]) - _d(k["datum"])).days), k["id"]))  # type: ignore[operator]
        paare[b["id"]] = k["id"]
        frei.remove(k)
    return paare


def _vorlage(jahr: int, einst: dict[int, dict[str, Any]]) -> int | None:
    frueher = [j for j in einst if j < jahr]
    if frueher:
        return max(frueher)
    spaeter = [j for j in einst if j > jahr]
    return min(spaeter) if spaeter else None


def jahr_auswerten(jahr: int, einst: dict[int, dict[str, Any]], kasse: list[dict[str, Any]],
                   belege: list[dict[str, Any]], heute: date) -> dict[str, Any]:
    eigene = einst.get(jahr)
    basis = dict(eigene) if eigene else einstellung_normal({})
    vorlage = None if eigene else _vorlage(jahr, einst)
    einnahmen_aus = None
    if vorlage is not None:
        v = einst[vorlage]
        basis.update({f: v[f] for f in HAUSHALT_FELDER})
        if vorlage < jahr and v["einnahmen"]:  # Einnahmen nur nach vorn übernehmen (Schätzung)
            basis["einnahmen"] = v["einnahmen"]
            einnahmen_aus = vorlage
    fb = freibetraege(jahr, basis["partner"], basis["kinder"], basis["weitere"])
    brutto = round(sum(e["betrag"] for e in basis["einnahmen"]), 2) if basis["einnahmen"] else None
    massgeblich = max(0.0, round(brutto - fb["summe"], 2)) if brutto is not None else None
    prozent = 1 if basis["chronisch"] else 2
    grenze = round(massgeblich * prozent / 100, 2) if massgeblich is not None else None

    j = str(jahr)
    kj = [k for k in kasse if k["datum"][:4] == j]
    bj = [b for b in belege if b["datum"][:4] == j]
    quelle = basis["quelle"]
    paare = doppelte_finden(bj, kj) if quelle == "beides" else {}
    eintraege: list[dict[str, Any]] = []
    for k in kj:
        zaehlt = k["angerechnet"] and quelle in ("beides", "kasse")
        grund = k["grund"] or ("eingestellt: nur eigene Belege" if not zaehlt else "")
        eintraege.append({**k, "zaehlt": zaehlt, "grund": grund})
    for b in bj:
        doppelt = paare.get(b["id"])
        zaehlt = quelle in ("beides", "belege") and not doppelt
        grund = ("steht auch in den Kassendaten – zählt einmal" if doppelt else
                 "eingestellt: nur Kassendaten" if not zaehlt else "")
        eintraege.append({**b, "zaehlt": zaehlt, "doppelt": doppelt, "grund": grund})
    eintraege.sort(key=lambda e: (e["datum"], e["id"]))

    summe = 0.0
    erreicht_am = None
    je_person: dict[str, dict[str, Any]] = defaultdict(lambda: {"summe": 0.0, "anzahl": 0})
    je_art: dict[str, dict[str, Any]] = defaultdict(lambda: {"summe": 0.0, "anzahl": 0})
    nicht = {"keine_zuzahlung": [0.0, 0], "doppelt": [0.0, 0], "ausgelassen": [0.0, 0]}
    for e in eintraege:
        if not e["zaehlt"]:
            art = "doppelt" if e.get("doppelt") else "keine_zuzahlung" if not e["angerechnet"] else "ausgelassen"
            nicht[art][0] = round(nicht[art][0] + e["betrag"], 2)
            nicht[art][1] += 1
            continue
        summe = round(summe + e["betrag"], 2)
        e["summe_bis"] = summe
        if grenze is not None and erreicht_am is None and summe >= grenze:
            erreicht_am = e["datum"]
        for ziel, schluessel in ((je_person, e["person"]), (je_art, e["art"] or "sonstige")):
            ziel[schluessel]["summe"] = round(ziel[schluessel]["summe"] + e["betrag"], 2)
            ziel[schluessel]["anzahl"] += 1

    if grenze is None:
        status = "einnahmen_fehlen"
    elif summe > 0 and summe >= grenze:
        status = "erreicht"
    else:
        status = "offen"
    prognose = None
    if jahr == heute.year:
        tag = (heute - date(jahr, 1, 1)).days + 1
        if summe > 0 and tag >= 30:
            prognose = round(summe / tag * ((date(jahr, 12, 31) - date(jahr, 1, 1)).days + 1), 2)
    frist = date(jahr + VERJAEHRUNG_JAHRE, 12, 31)
    return {
        "jahr": jahr, "eingestellt": bool(eigene), "uebernommen_aus": vorlage, "einnahmen_aus": einnahmen_aus,
        "einstellungen": basis, "brutto": brutto, "freibetraege": fb, "massgeblich": massgeblich,
        "prozent": prozent, "grenze": grenze, "summe": summe,
        "summe_kasse": round(sum(e["betrag"] for e in eintraege if e["zaehlt"] and e["quelle"] == "kasse"), 2),
        "summe_belege": round(sum(e["betrag"] for e in eintraege if e["zaehlt"] and e["quelle"] == "beleg"), 2),
        "nicht_angerechnet": {k: {"summe": v[0], "anzahl": v[1]} for k, v in nicht.items()},
        "eintraege": eintraege, "anzahl": sum(1 for e in eintraege if e["zaehlt"]),
        "je_person": [{"person": p, **w} for p, w in sorted(je_person.items(), key=lambda x: -x[1]["summe"])],
        "je_art": [{"art": a, "name": ARTEN.get(a, {}).get("name", a), **w}
                   for a, w in sorted(je_art.items(), key=lambda x: -x[1]["summe"])],
        "status": status, "erreicht_am": erreicht_am,
        "zu_viel": round(summe - grenze, 2) if status == "erreicht" else None,
        "rest": round(grenze - summe, 2) if status == "offen" and grenze is not None else None,
        "anteil": round(summe / grenze, 4) if grenze else None, "prognose": prognose,
        "frist": frist.isoformat(), "verjaehrt": heute > frist, "tage_bis_frist": (frist - heute).days,
        "regel": regel_name(jahr), "antrag": basis["antrag"], "antrag_datum": basis["antrag_datum"],
    }


def auswerten(zeilen: list[dict[str, Any]], gespeichert: dict[str, Any] | None, heute: str) -> dict[str, Any]:
    """Alle Jahre mit Zuzahlungen oder Eingaben, dazu das laufende (ab September auch das kommende) Jahr."""
    gespeichert = gespeichert or {}
    h = _d(heute) or date.today()
    kasse = kassen_eintraege(zeilen)
    belege = [b for k, v in (gespeichert.get("belege") or {}).items()
              if (b := beleg_normal(k, v if isinstance(v, dict) else {}))]
    einst = {int(j): einstellung_normal(e) for j, e in (gespeichert.get("jahre") or {}).items()
             if str(j).isdigit() and isinstance(e, dict)}
    jahre = {int(e["datum"][:4]) for e in kasse + belege} | set(einst) | {h.year}
    if h.month >= 9:
        jahre.add(h.year + 1)
    erg = {jahr: jahr_auswerten(jahr, einst, kasse, belege, h) for jahr in jahre}
    for jahr, j in erg.items():  # Schätzung für das kommende Jahr aus dem laufenden (ab 2027 bis zu +50 %)
        vor = erg.get(jahr - 1)
        if jahr > h.year and vor and (vor["prognose"] or vor["summe"]):
            faktor = STEIGERUNG_2027 if regel_name(jahr) != regel_name(jahr - 1) else 1.0
            j["schaetzung"] = round((vor["prognose"] or vor["summe"]) * faktor, 2)
            j["schaetzung_faktor"] = faktor
            j["vorauszahlung_lohnt"] = bool(j["grenze"] is not None and j["schaetzung"] >= j["grenze"])
    liste = [erg[j] for j in sorted(erg, reverse=True)]
    return {
        "jahre": liste, "hinweise": hinweise(liste, h), "belege": len(belege),
        "arten": {k: v["name"] for k, v in ARTEN.items()}, "arten_icons": {k: v["icon"] for k, v in ARTEN.items()},
        "arten_rechnung": {k: v["rechnung"] for k, v in ARTEN.items()}, "quellen": QUELLEN, "antrag": ANTRAG,
        "regeln": wissen.ZUZAHLUNG_REGELN, "kh_tage_max": wissen.KRANKENHAUS_TAGE_MAX,
        "werte": {str(j): {"bezugsgroesse": w["bezugsgroesse"], "partner": round(w["bezugsgroesse"] * 0.15, 2),
                           "weitere": round(w["bezugsgroesse"] * 0.10, 2), "kind": w["kind"],
                           "vorbehalt": w.get("vorbehalt")}
                  for j, w in sorted(wissen.ZUZAHLUNG_WERTE.items())},
        "stand": wissen.ZUZAHLUNG_STAND, "heute": h.isoformat(),
    }


# ---------------------------------------------------------------- Hinweise (Übersicht, ganzer Haushalt)

def hinweise(jahre: list[dict[str, Any]], heute: date) -> list[dict[str, Any]]:
    aus: list[dict[str, Any]] = []
    for j in jahre:
        jahr = j["jahr"]
        if j["verjaehrt"] or jahr > heute.year + 1:
            continue
        basis = {"tab": "zuzahlung", "jahr": jahr}
        frist = f"31.12.{jahr + VERJAEHRUNG_JAHRE}"
        # Einnahmen aus einem früheren Jahr übernommen: nur eine Schätzung – das steht dann dabei
        schaetzung = (f" Geschätzt mit den Einnahmen von {j['einnahmen_aus']} – für ein genaues Ergebnis die von {jahr} "
                      "eintragen.") if j["einnahmen_aus"] and jahr <= heute.year else ""
        vielleicht = " (Schätzung)" if schaetzung else ""
        nahe = j["tage_bis_frist"] <= FRIST_WARNUNG_TAGE
        offen = j["antrag"] in ("offen", "abgelehnt")
        if j["status"] == "erreicht" and offen and jahr < heute.year:
            aus.append({**basis, "id": f"zz:{jahr}:zurueck", "art": "warnung" if nahe else "pruefen",
                        "icon": "mdi:cash-refund",
                        "titel": f"{jahr}: {eur(j['zu_viel'])} über der Belastungsgrenze{vielleicht}",
                        "text": f"Die Zuzahlungen {jahr} ({eur(j['summe'])}) liegen über der Grenze von "
                                f"{eur(j['grenze'])}. Die Krankenkasse erstattet den Rest auf Antrag – möglich bis "
                                f"{frist}; ein schriftlicher Antrag hemmt die Verjährung.{schaetzung}",
                        "quelle": "zz_verjaehrung"})
        elif j["status"] == "erreicht" and offen and jahr == heute.year:
            aus.append({**basis, "id": f"zz:{jahr}:erreicht", "art": "pruefen", "icon": "mdi:cash-check",
                        "titel": f"Belastungsgrenze {jahr} erreicht{vielleicht}",
                        "text": f"Seit {_tt(j['erreicht_am'])} liegen die Zuzahlungen über der Grenze von "
                                f"{eur(j['grenze'])}. Mit dem Antrag erstattet die Krankenkasse {eur(j['zu_viel'])} "
                                f"und stellt einen Befreiungsausweis für den Rest des Jahres aus.{schaetzung}",
                        "quelle": "zuzahlung"})
        elif j["status"] == "einnahmen_fehlen" and j["summe"] >= HINWEIS_AB_EUR and jahr <= heute.year:
            aus.append({**basis, "id": f"zz:{jahr}:einnahmen", "art": "warnung" if nahe and jahr < heute.year else "info",
                        "icon": "mdi:calculator-variant-outline",
                        "titel": f"Zuzahlungen {jahr}: {eur(j['summe'])} – Belastungsgrenze ausrechnen",
                        "text": f"Trag im Reiter „Zuzahlungen“ die Bruttoeinnahmen des Haushalts von {jahr} ein – "
                                "dann steht dort, ob die Krankenkasse etwas erstattet."
                                + (f" Für {jahr} ist das nur noch bis {frist} möglich." if jahr < heute.year else ""),
                        "quelle": "zz_verjaehrung" if jahr < heute.year else "zuzahlung"})
        elif (jahr == heute.year and j["status"] == "offen" and j["prognose"] and j["grenze"] is not None
              and j["prognose"] >= j["grenze"]):
            aus.append({**basis, "id": f"zz:{jahr}:prognose", "art": "info", "icon": "mdi:chart-line",
                        "titel": f"Belastungsgrenze {jahr} wird wohl erreicht",
                        "text": f"Hochgerechnet kommen bis Jahresende etwa {eur(j['prognose'])} Zuzahlungen "
                                f"zusammen, die Grenze liegt bei {eur(j['grenze'])}. Quittungen sammeln.",
                        "quelle": "zuzahlung"})
        if jahr == heute.year + 1 and j.get("vorauszahlung_lohnt") and j["antrag"] == "offen":
            aus.append({**basis, "id": f"zz:{jahr}:voraus", "art": "info", "icon": "mdi:calendar-arrow-right",
                        "titel": f"Vorauszahlung für {jahr} prüfen",
                        "text": f"Bei gleichen Leistungen wären es {jahr} bis zu {eur(j['schaetzung'])} Zuzahlungen, "
                                f"die geschätzte Grenze liegt bei {eur(j['grenze'])}. Wer die Grenze vorab an die "
                                "Kasse zahlt, ist ab dem ersten Rezept befreit (DAK: Antrag vom 15.09. bis 31.12.)."
                                + (" Ab 2027 steigen die Zuzahlungen um 50 %." if j.get("schaetzung_faktor", 1) > 1
                                   else ""),
                        "quelle": "zz_vorauszahlung"})
    return aus


def _tt(iso: str | None) -> str:
    return f"{iso[8:10]}.{iso[5:7]}.{iso[:4]}" if iso and len(iso) >= 10 else "–"
