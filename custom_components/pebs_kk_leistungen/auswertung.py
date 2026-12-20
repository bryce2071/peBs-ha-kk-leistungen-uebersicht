"""Auswertung: Zeilen aller Dokumente zusammenführen und je Person zusammenfassen.

Ergebnis je Person: Kennzahlen, Jahre, Erkrankungen (mit Erstfeststellung), Medikamente (mit Intervall, nächstem
Rezept und Dosisänderungen), Ärzte und Fachrichtungen, Zahnarzt mit Bonusheft, Krankenhaus, Hilfsmittel, Kosten,
Krankmeldungen mit Krankheitstagen, Kommunikation, Hinweise und die Daten für die Diagramme.
"""

from __future__ import annotations

import copy
import re
import statistics
from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Any

from . import kalender, wissen, zellen
from .hinweise import kennung
from .kommunikation import GRUND_NAMEN

ALLE = "alle"


def _d(iso: str | None) -> date | None:
    try:
        return date.fromisoformat(str(iso)[:10]) if iso else None
    except ValueError:
        return None


def _quartal(iso: str) -> str:
    return f"{iso[:4]}-Q{(int(iso[5:7]) - 1) // 3 + 1}"


# ---------------------------------------------------------------- Zusammenführen

def _kern(z: dict[str, Any]) -> tuple:
    b = z["bereich"]
    e = (z.get("erbringer") or {}).get("key", "")
    v = (z.get("verordner") or {}).get("key", "")
    if b == "arznei":
        pzn = tuple(sorted(m.get("pzn") or m.get("name", "")[:12] for m in z.get("arzneimittel") or []))
        return (z.get("person"), b, z.get("verordnet"), z.get("abgabe"), pzn)
    if b == "hilfsmittel":
        codes = tuple(sorted(lst.get("code") or "" for lst in z.get("leistungen") or []))
        return (z.get("person"), b, z.get("verordnet"), z.get("von"), e or v, codes)
    return (z.get("person"), b, z.get("von"), z.get("bis"), e)


def _nach_abdeckung(la: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Jede Leistungsauskunft enthält alle Leistungen ihres Zeitraums („von … bis“). Zeilen einer Auskunft zählen nur
    dort, wo keine bessere Auskunft derselben Person den Tag abdeckt – so bleiben aus älteren oder schlechter
    lesbaren Auskünften nur Zeilen außerhalb, und unterschiedlich gelesene Doppel fallen weg.
    Reihenfolge: über Positionen gelesen vor „unsicher“, dann neuester Datenstand, dann mehr Zeilen.
    Ohne Angabe des Zeitraums (ältere Daten) bleibt alles wie bisher."""
    dokumente: dict[tuple, dict[str, Any]] = {}
    for z in la:
        d = dokumente.setdefault((z.get("person"), z.get("dok")), {
            "stand": z.get("dok_stand") or "", "von": z.get("dok_von"), "bis": z.get("dok_bis"), "n": 0, "sicher": 0})
        d["n"] += 1
        d["sicher"] += 0 if z.get("unsicher") else 1
    abgedeckt: dict[Any, list[tuple[str, str]]] = defaultdict(list)
    vorher: dict[tuple, list[tuple[str, str]]] = {}
    for (person, dok), d in sorted(dokumente.items(), key=lambda kv: (
            kv[1]["sicher"] * 2 >= kv[1]["n"], kv[1]["stand"], kv[1]["n"]), reverse=True):
        vorher[(person, dok)] = list(abgedeckt[person])
        if d["von"] and d["bis"]:
            abgedeckt[person].append((d["von"], d["bis"]))
    return [z for z in la if not any(von <= (z.get("datum") or "") <= bis
                                     for von, bis in vorher.get((z.get("person"), z.get("dok")), []))]


def zusammenfuehren(zeilen: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Doppelte Zeilen aus mehreren Jahres-Auskünften entfernen (neueste gewinnt); Kosten aus der Patientenquittung
    und Wirkstoff/Dosierung aus der Medikationsliste an passende Zeilen hängen."""
    la = [z for z in zeilen if z.get("quelle_art") == "leistungsauskunft"]
    pq = [z for z in zeilen if z.get("quelle_art") == "patientenquittung"]
    ml = [z for z in zeilen if z.get("quelle_art") == "medikationsliste"]
    rest = [z for z in zeilen if z.get("quelle_art") not in ("leistungsauskunft", "patientenquittung",
                                                             "medikationsliste")]
    la = _nach_abdeckung(la)
    beste: dict[tuple, dict[str, Any]] = {}
    for z in sorted(la, key=lambda z: (z.get("dok_stand") or "", z.get("unsicher") is not True)):
        beste[_kern(z)] = z
    aus = [copy.deepcopy(z) for z in beste.values()]  # Arzneimittel werden ergänzt – Eingaben nicht verändern
    index: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for z in aus:
        index[(z.get("person"), z["bereich"], z.get("von") or z.get("verordnet"))].append(z)
        if z["bereich"] == "arznei" and z.get("abgabe"):
            index[(z.get("person"), "arznei_abgabe", z.get("abgabe"))].append(z)

    # Medikationsliste: Wirkstoff, Stärke, Dosierung ergänzen oder neue (jüngere) Verordnungen anhängen
    ml_beste: dict[tuple, dict[str, Any]] = {}
    for z in sorted(ml, key=lambda z: z.get("dok_stand") or ""):
        ml_beste[_kern(z)] = z
    for z in ml_beste.values():
        treffer = None
        pzns = {m.get("pzn") for m in z.get("arzneimittel") or [] if m.get("pzn")}
        for kandidat in (index.get((z.get("person"), "arznei", z.get("verordnet"))) or []) + \
                (index.get((z.get("person"), "arznei_abgabe", z.get("abgabe"))) or []):
            if pzns & {m.get("pzn") for m in kandidat.get("arzneimittel") or []}:
                treffer = kandidat
                break
        if treffer:
            for m in treffer.get("arzneimittel") or []:
                for n in z.get("arzneimittel") or []:
                    if n.get("pzn") and n.get("pzn") == m.get("pzn"):
                        for f in ("wirkstoff", "staerke_text", "form", "dosierung"):
                            if n.get(f) and not m.get(f):
                                m[f] = n[f]
            treffer.setdefault("quellen", []).append(z.get("dok"))
        else:
            aus.append(dict(z))

    # Patientenquittung: Kosten anhängen, sonst als eigene Zeile
    for z in pq:
        kandidaten = [k for k in index.get((z.get("person"), z["bereich"], z.get("von") or z.get("verordnet"))) or []
                      if k["bereich"] == z["bereich"]]
        if z["bereich"] == "arznei":
            kandidaten += index.get((z.get("person"), "arznei_abgabe", z.get("verordnet"))) or []
        treffer = _bester_treffer(z, kandidaten)
        if treffer:
            for f in ("betrag", "zuzahlung", "eigenanteil"):
                if z.get(f) is not None and treffer.get(f) is None:
                    treffer[f] = z[f]
            if z["bereich"] == "arznei":
                _preise_uebernehmen(treffer, z)
            treffer.setdefault("quellen", []).append(z.get("dok"))
        else:
            aus.append(dict(z))
    aus.extend(dict(z) for z in rest)
    _namen_aufloesen(aus)
    for z in aus:
        z["id"] = zellen.schluessel(*_kern(z), z.get("quelle_art"))
    aus.sort(key=lambda z: (z.get("datum") or "", z["bereich"]), reverse=True)
    return aus


def _namen_aufloesen(zeilen: list[dict[str, Any]]) -> None:
    """Leistungserbringer nur mit Namen (Patientenquittung, Medikationsliste) dem gleichen Arzt mit Arztnummer
    zuordnen – zuerst über den ganzen Namen, sonst über den Nachnamen, wenn er eindeutig ist."""
    voll: dict[str, str] = {}
    nachname: dict[str, set[str]] = defaultdict(set)
    vorname: dict[str, set[str]] = defaultdict(set)
    for z in zeilen:
        for rolle in ("erbringer", "verordner"):
            e = z.get(rolle)
            if e and e.get("key") and not e["key"].startswith("name:") and e.get("name"):
                n = zellen.name_kurz(e["name"])
                voll.setdefault(n, e["key"])
                if n:
                    nachname[n.split(" ")[-1]].add(e["key"])
                    if " " in n:
                        vorname[n.split(" ")[0]].add(e["key"])
    for z in zeilen:
        for rolle in ("erbringer", "verordner"):
            e = z.get(rolle)
            if not e or not str(e.get("key", "")).startswith("name:"):
                continue
            n = zellen.name_kurz(e.get("name") or "")
            ziel = voll.get(n)
            if not ziel and n and len(nachname.get(n.split(" ")[-1], ())) == 1:
                ziel = next(iter(nachname[n.split(" ")[-1]]))
            if not ziel and n and " " not in n and len(vorname.get(n, ())) == 1:
                # Name in der Medikationsliste oft umbrochen („Dr. med. Erika“ / „Beispiel“) – eindeutiger Vorname
                ziel = next(iter(vorname[n]))
            if ziel:
                z[rolle] = {**e, "key": ziel}


def _bester_treffer(z: dict[str, Any], kandidaten: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not kandidaten:
        return None
    if len(kandidaten) == 1:
        return kandidaten[0]
    name = zellen.name_kurz(((z.get("erbringer") or z.get("verordner") or {}).get("name")) or "")
    teile = set(name.split())
    bester, punkte = None, -1
    for k in kandidaten:
        kn = zellen.name_kurz(((k.get("erbringer") or k.get("verordner") or {}).get("name")) or "")
        p = len(teile & set(kn.split())) + (1 if k.get("bis") == z.get("bis") else 0)
        if p > punkte:
            bester, punkte = k, p
    return bester


def _preise_uebernehmen(ziel: dict[str, Any], quelle: dict[str, Any]) -> None:
    for m in ziel.get("arzneimittel") or []:
        erstes = (m.get("name") or "").split(" ")[0].lower()
        for n in quelle.get("arzneimittel") or []:
            if n.get("betrag") is not None and (n.get("name") or "").lower().startswith(erstes[:6]):
                m.setdefault("betrag", n["betrag"])
                break


# ---------------------------------------------------------------- Medikamente

def _mittel_info(m: dict[str, Any], eingaben: dict[str, Any]) -> dict[str, Any]:
    info = wissen.wirkstoff_finden(m.get("wirkstoff") or "") if m.get("wirkstoff") else None
    info = info or wissen.wirkstoff_finden(m.get("name") or "")
    if info:
        key = "w:" + info["wirkstoff"].lower()
    else:
        woerter = (m.get("wirkstoff") or m.get("name") or "").split()
        erstes = next((w for w in woerter if re.search(r"[A-Za-zÄÖÜäöü]{2}", w)), "")
        key = "n:" + wissen.normalisieren(erstes) if erstes else "p:" + (m.get("pzn") or "?")
        # nachgeschlagen: Handelsname gehört zu einem Wirkstoff der Liste → mit dessen Mitteln zusammen
        ziel = (eingaben.get("zuordnung") or {}).get(key)
        bekannt = wissen.wirkstoff_finden(ziel) if ziel else None
        if bekannt:
            info, key = bekannt, "w:" + bekannt["wirkstoff"].lower()
    eigen = (eingaben.get("medikamente") or {}).get(key) or {}
    return {"key": key, "info": info, "eigen": eigen}


def medikamente_bilden(zeilen: list[dict[str, Any]], eingaben: dict[str, Any], datenstand: str
                       ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    gruppen: dict[str, dict[str, Any]] = {}
    for z in zeilen:
        if z["bereich"] != "arznei":
            continue
        tag = z.get("verordnet") or z.get("abgabe") or z.get("datum")
        for m in z.get("arzneimittel") or []:
            mi = _mittel_info(m, eingaben)
            g = gruppen.setdefault(mi["key"], {"key": mi["key"], "info": mi["info"], "eigen": mi["eigen"],
                                               "eintraege": []})
            einheit = (mi["info"] or {}).get("einheit", "")
            st = zellen.staerke(m.get("staerke_text") or "", einheit) if m.get("staerke_text") else None
            st = st or zellen.staerke(m.get("name") or "", einheit)
            dos = zellen.dosierung(m.get("dosierung")) if m.get("dosierung") else None
            g["eintraege"].append({
                "datum": tag, "abgabe": z.get("abgabe"), "name": m.get("name") or "", "pzn": m.get("pzn") or "",
                "n": m.get("n") or 1, "staerke": st, "dosierung": m.get("dosierung") or "", "tag_einheiten": dos,
                "verordner": (z.get("verordner") or {}).get("key"), "apotheke": (z.get("erbringer") or {}).get("key"),
                "betrag": m.get("betrag"), "zeile": z.get("id")})
    ende = _d(datenstand) or date.today()
    aus, alle_aenderungen = [], []
    for key, g in gruppen.items():
        e = sorted(g["eintraege"], key=lambda x: x["datum"] or "")
        info, eigen = g["info"] or {}, g["eigen"]
        tage = sorted({x["datum"] for x in e if x["datum"]})
        abstaende = [(_d(b) - _d(a)).days for a, b in zip(tage, tage[1:]) if _d(a) and _d(b)]
        intervall = round(statistics.median(abstaende)) if len(abstaende) >= 2 else None
        letztes = tage[-1] if tage else None
        erstes = tage[0] if tage else None
        dauer = len(tage) >= 4 and (_d(letztes) - _d(erstes)).days >= 180 if tage else False
        fenster = max(180, 2 * (intervall or 0))
        aktuell = bool(letztes and (ende - _d(letztes)).days <= fenster)
        naechstes = None
        if aktuell and intervall and len(tage) >= 3:
            naechstes = (_d(letztes) + timedelta(days=intervall)).isoformat()
        produkte = Counter(x["name"] for x in e)
        name = (eigen.get("name") or info.get("wirkstoff") or produkte.most_common(1)[0][0].title())
        aenderungen = dosis_aenderungen(e, info)
        for a in aenderungen:
            alle_aenderungen.append({**a, "medikament": name, "key": key})
        jahre = Counter()
        for x in e:
            if x["datum"]:
                jahre[x["datum"][:4]] += x["n"]
        staerken = []
        for wert in sorted({(x["staerke"]["wert"], x["staerke"]["einheit"]) for x in e if x["staerke"]}):
            dabei = [x["datum"] for x in e if x["staerke"] and (x["staerke"]["wert"], x["staerke"]["einheit"]) == wert]
            staerken.append({"text": zellen.staerke_text({"wert": wert[0], "einheit": wert[1]}), "wert": wert[0],
                             "einheit": wert[1], "erstes": min(dabei), "letztes": max(dabei), "anzahl": len(dabei)})
        aus.append({
            "key": key, "name": name, "wirkstoff": info.get("wirkstoff") or "", "atc": info.get("atc") or "",
            "atc_gruppe": info.get("atc_gruppe") or "-", "gruppe": info.get("gruppe") or "",
            "gruppe_name": eigen.get("gruppe_name") or info.get("gruppe_name") or "nicht zugeordnet",
            "anwendung": eigen.get("anwendung") or info.get("anwendung") or "",
            "anwendung_eigen": bool(eigen.get("anwendung")) and eigen.get("quelle") not in ("ki", "wikipedia"),
            "anwendung_quelle": (eigen["quelle"] if eigen.get("quelle") in ("ki", "wikipedia") and eigen.get("anwendung")
                                 else "eigen" if eigen.get("anwendung") else "wissen" if info.get("anwendung") else ""),
            "anwendung_url": eigen.get("url") or "" if eigen.get("quelle") == "wikipedia" else "",
            "icd": eigen.get("icd") or info.get("icd") or [],
            "notiz": eigen.get("notiz") or "", "ausgeblendet": bool(eigen.get("ausgeblendet")),
            "rezepte": len({(x["zeile"]) for x in e}), "packungen": round(sum(x["n"] for x in e), 1),
            "erstes": erstes, "letztes": letztes, "intervall": intervall, "naechstes": naechstes, "aktuell": aktuell,
            "dauer": dauer or bool(info.get("dauer") and len(tage) >= 3),
            "produkte": [{"name": n, "anzahl": c} for n, c in produkte.most_common(8)],
            "pzn": sorted({x["pzn"] for x in e if x["pzn"]})[:10],
            "verordner": [{"key": k, "anzahl": c} for k, c in Counter(x["verordner"] for x in e if x["verordner"]
                                                                       ).most_common(6)],
            "apotheken": [{"key": k, "anzahl": c} for k, c in Counter(x["apotheke"] for x in e if x["apotheke"]
                                                                       ).most_common(4)],
            "jahre": dict(sorted(jahre.items())), "staerken": staerken, "aenderungen": aenderungen,
            "verlauf": [{"datum": x["datum"], "n": x["n"], "staerke": zellen.staerke_text(x["staerke"]),
                         "wert": x["staerke"]["wert"] if x["staerke"] else None, "dosierung": x["dosierung"],
                         "tagesdosis": _tagesdosis(x), "name": x["name"]} for x in e],
            "kosten": round(sum(x["betrag"] or 0 for x in e), 2) or None,
            "suche": wissen.suche_link((info.get("wirkstoff") or name) + " Anwendungsgebiet"),
        })
    aus.sort(key=lambda m: (not m["aktuell"], -(m["packungen"] or 0)))
    alle_aenderungen.sort(key=lambda a: a["datum"], reverse=True)
    return aus, alle_aenderungen


def _tagesdosis(x: dict[str, Any]) -> str:
    if x.get("tag_einheiten") is None or not x.get("staerke"):
        return ""
    wert = x["tag_einheiten"] * x["staerke"]["wert"]
    return zellen.staerke_text({"wert": wert, "einheit": x["staerke"]["einheit"]}) + "/Tag"


def dosis_aenderungen(eintraege: list[dict[str, Any]], info: dict[str, Any]) -> list[dict[str, Any]]:
    """Änderungen der Wirkstärke, der Tagesdosis (Dosierangabe) und des Verbrauchs (Rezeptabstände)."""
    aus: list[dict[str, Any]] = []
    # 1. Wirkstärke
    punkte = [(x["datum"], x["staerke"], x) for x in eintraege if x["datum"] and x["staerke"]]
    if punkte:
        einheiten = Counter(p[1]["einheit"] for p in punkte)
        haupt = einheiten.most_common(1)[0][0]
        werte = []
        for tag, st, x in punkte:
            w = zellen.in_einheit(st["wert"], st["einheit"], haupt)
            if w is not None:
                werte.append((tag, round(w, 4), x))
        aus += _phasen_wechsel(werte, haupt, "staerke")
    # 2. Tagesdosis aus der Dosierangabe (Medikationsliste)
    tdos = []
    for x in eintraege:
        if x["datum"] and x.get("tag_einheiten") is not None and x["staerke"]:
            tdos.append((x["datum"], round(x["tag_einheiten"] * x["staerke"]["wert"], 4), x))
    if len(tdos) >= 2:
        einheit = tdos[0][2]["staerke"]["einheit"] + "/Tag"
        aus += _phasen_wechsel(tdos, einheit, "tagesdosis")
    # 3. Verbrauch: Rezeptabstände deutlich kürzer oder länger (bei gleicher Packungszahl)
    tage = sorted({x["datum"] for x in eintraege if x["datum"]})
    if len(tage) >= 7:
        abst = [(_d(b) - _d(a)).days for a, b in zip(tage, tage[1:])]
        vorher = statistics.median(abst[-8:-3]) if len(abst) >= 6 else None
        nachher = statistics.median(abst[-3:])
        if vorher and nachher and vorher > 0 and nachher > 0:
            verhaeltnis = vorher / nachher
            if verhaeltnis >= 1.6 or verhaeltnis <= 0.6:
                aus.append({"datum": tage[-3], "art": "verbrauch", "von": round(vorher), "nach": round(nachher),
                            "einheit": "Tage zwischen Rezepten", "prozent": round((verhaeltnis - 1) * 100),
                            "richtung": "erhöht" if verhaeltnis > 1 else "verringert",
                            "text": f"Rezepte statt etwa alle {round(vorher)} jetzt alle {round(nachher)} Tage – "
                                    f"Verbrauch etwa {'+' if verhaeltnis > 1 else ''}{round((verhaeltnis - 1) * 100)} %",
                            "geschaetzt": True})
    aus.sort(key=lambda a: a["datum"])
    return aus


def _phasen_wechsel(werte: list[tuple[str, float, dict[str, Any]]], einheit: str, art: str) -> list[dict[str, Any]]:
    werte = sorted(werte, key=lambda w: w[0])
    phasen: list[dict[str, Any]] = []
    for tag, w, x in werte:
        if phasen and phasen[-1]["wert"] == w:
            phasen[-1]["bis"] = tag
            phasen[-1]["anzahl"] += 1
        else:
            phasen.append({"wert": w, "von": tag, "bis": tag, "anzahl": 1, "x": x})
    if len(phasen) < 2:
        return []
    # Abwechselnd verordnete Stärken (z. B. 5 mg und 10 mg parallel) sind keine Änderung
    paare = Counter(frozenset((a["wert"], b["wert"])) for a, b in zip(phasen, phasen[1:]))
    parallel = {p for p, n in paare.items() if n >= 3}
    aus = []
    for a, b in zip(phasen, phasen[1:]):
        if frozenset((a["wert"], b["wert"])) in parallel:
            continue
        prozent = round((b["wert"] - a["wert"]) / a["wert"] * 100) if a["wert"] else None
        x = b["x"]
        if art == "staerke" and x.get("tag_einheiten") and abs(x["tag_einheiten"] * b["wert"] - a["wert"]) < 1e-6:
            # z. B. 150 mg 1-0-0 → 75 mg 1-0-1: andere Tablettenstärke, gleiche Tagesdosis
            st = {"wert": a["wert"], "einheit": einheit}
            aus.append({"datum": b["von"], "art": "packung", "von": a["wert"], "nach": b["wert"], "einheit": einheit,
                        "prozent": 0, "richtung": "gleich", "vorher_bis": a["bis"], "verordner": x.get("verordner"),
                        "name": x.get("name"),
                        "text": f"{zellen.staerke_text(st)} → {zellen.staerke_text({'wert': b['wert'], 'einheit': einheit})}"
                                f" je Einheit, Tagesdosis laut Dosierung gleich ({zellen.staerke_text(st)}/Tag)"})
            continue
        aus.append({
            "datum": b["von"], "art": art, "von": a["wert"], "nach": b["wert"], "einheit": einheit,
            "prozent": prozent, "faktor": round(b["wert"] / a["wert"], 2) if a["wert"] else None,
            "richtung": "erhöht" if b["wert"] > a["wert"] else "verringert", "vorher_bis": a["bis"],
            "verordner": b["x"].get("verordner"), "name": b["x"].get("name"),
            "text": (f"{zellen.staerke_text({'wert': a['wert'], 'einheit': einheit})} → "
                     f"{zellen.staerke_text({'wert': b['wert'], 'einheit': einheit})}"
                     + (f" ({'+' if (prozent or 0) > 0 else ''}{prozent} %)" if prozent is not None else "")),
        })
    if parallel:
        werte_txt = sorted({w for p in parallel for w in p})
        aus.append({"datum": phasen[-1]["von"], "art": "parallel", "werte": werte_txt, "einheit": einheit,
                    "text": "mehrere Stärken abwechselnd verordnet: " + ", ".join(
                        zellen.staerke_text({"wert": w, "einheit": einheit}) for w in werte_txt)})
    return aus


# ---------------------------------------------------------------- Erkrankungen

def _kategorie_name(texte: list[str], icd3: str) -> str:
    vorne = Counter(t.split(":")[0].strip() for t in texte if t and t.strip())
    if not vorne:
        return icd3  # nur Codes ohne Text
    name, _n = vorne.most_common(1)[0]
    return name or icd3


def erkrankungen_bilden(zeilen: list[dict[str, Any]], medikamente: list[dict[str, Any]], datenstand: str,
                        daten_beginn: str | None, eingaben: dict[str, Any], person: str
                        ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    gruppen: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for z in zeilen:
        if z["bereich"] not in ("ambulant", "krankenhaus"):
            continue
        for d in z.get("diagnosen") or []:
            icd = d.get("icd") or ""
            if not icd or icd.startswith("UUU"):
                continue
            gruppen[icd[:3]].append({"datum": z.get("von") or z.get("datum"), "bis": z.get("bis"), "icd": icd,
                                     "s": d.get("s") or ("" if z["bereich"] == "krankenhaus" else ""),
                                     "seite": d.get("seite") or "", "t": d.get("t") or "", "bereich": z["bereich"],
                                     "erbringer": (z.get("erbringer") or {}).get("key")})
    ende = _d(datenstand) or date.today()
    beginn = _d(daten_beginn) if daten_beginn else None
    eigen_alle = eingaben.get("erkrankungen") or {}
    aus, ausgeschlossen = [], []
    verknuepft: set[str] = set()
    for icd3, eintraege in gruppen.items():
        eigen = eigen_alle.get(f"{person}|{icd3}") or eigen_alle.get(icd3) or {}
        best = [e for e in eintraege if e["s"] in ("G", "Z", "")]
        verdacht = [e for e in eintraege if e["s"] == "V"]
        aus_ = [e for e in eintraege if e["s"] == "A"]
        basis = best or verdacht
        if not basis:
            ausgeschlossen.append({"icd": icd3, "name": _kategorie_name([e["t"] for e in aus_], icd3),
                                   "datum": min(e["datum"] for e in aus_), "anzahl": len(aus_),
                                   "link": wissen.icd_link(icd3)})
            continue
        tage = sorted(e["datum"] for e in basis if e["datum"])
        erstmals, zuletzt = tage[0], max(e.get("bis") or e["datum"] for e in basis)
        quartale = sorted({_quartal(t) for t in tage})
        jahre = sorted({t[:4] for t in tage})
        dauerhaft = (len(quartale) >= 4 and (_d(zuletzt) - _d(erstmals)).days >= 365) or len(jahre) >= 3
        aktuell = (ende - _d(zuletzt)).days <= 365
        status = ("verdacht" if not best else "dauerhaft" if dauerhaft else "einmalig" if len(quartale) == 1
                  else "mehrfach")
        codes = Counter(e["icd"] for e in basis)
        texte = {}
        for e in basis:
            if e["t"] and len(e["t"]) > len(texte.get(e["icd"], "")):
                texte[e["icd"]] = e["t"]
        meds = []
        for m in medikamente:
            if not m["icd"] or not any(wissen.icd_passt(c, m["icd"]) for c in codes):
                continue
            if m["letztes"] and m["erstes"] and (m["letztes"] < (_d(erstmals) - timedelta(days=365)).isoformat() or
                                                   m["erstes"] > (_d(zuletzt) + timedelta(days=365)).isoformat()):
                continue
            meds.append({"key": m["key"], "name": m["name"], "erstes": m["erstes"], "letztes": m["letztes"],
                         "rezepte": m["rezepte"]})
            verknuepft.add(m["key"])
        kap = wissen.kapitel(icd3)
        aus.append({
            "icd": icd3, "name": eigen.get("name") or _kategorie_name([e["t"] for e in basis], icd3),
            "codes": [{"icd": c, "anzahl": n, "t": texte.get(c, ""), "link": wissen.icd_link(c)}
                      for c, n in codes.most_common()],
            "erstmals": erstmals, "zuletzt": zuletzt, "erste_erwaehnung": min(e["datum"] for e in eintraege),
            "seit_datenbeginn": bool(beginn and (_d(erstmals) - beginn).days <= 92),
            "quartale": quartale, "anzahl_quartale": len(quartale), "jahre": jahre, "status": status,
            "aktuell": aktuell, "verdacht_vorher": bool(verdacht and best and min(e["datum"] for e in verdacht) <
                                                       erstmals),
            "seiten": sorted({e["seite"] for e in basis if e["seite"]}),
            "krankenhaus": any(e["bereich"] == "krankenhaus" for e in basis),
            "aerzte": [{"key": k, "anzahl": n} for k, n in Counter(e["erbringer"] for e in basis if e["erbringer"]
                                                                   ).most_common(6)],
            "kapitel": kap[0], "kapitel_name": kap[1], "link": wissen.icd_link(icd3), "medikamente": meds,
            "notiz": eigen.get("notiz") or "", "ausgeblendet": bool(eigen.get("ausgeblendet")),
        })
    aus.sort(key=lambda e: (not e["aktuell"], e["status"] != "dauerhaft", e["erstmals"]))
    for m in medikamente:
        m["erkrankungen"] = [e["icd"] for e in aus if any(x["key"] == m["key"] for x in e["medikamente"])]
    abgeleitet = []
    for m in medikamente:
        if m["key"] in verknuepft or m["gruppe"] in ("verband", "impfung", "lokalanaesthetikum", "") or \
                m["ausgeblendet"]:
            continue
        abgeleitet.append({"key": m["key"], "name": m["name"], "gruppe_name": m["gruppe_name"],
                           "anwendung": m["anwendung"], "erstes": m["erstes"], "letztes": m["letztes"],
                           "rezepte": m["rezepte"], "aktuell": m["aktuell"], "icd": m["icd"][:6]})
    abgeleitet.sort(key=lambda a: (not a["aktuell"], -(a["rezepte"] or 0)))
    ausgeschlossen.sort(key=lambda a: a["datum"], reverse=True)
    return aus, abgeleitet, ausgeschlossen


# ---------------------------------------------------------------- Ärzte und Einrichtungen

_TYP = {"ambulant": "Arztpraxis", "zahn": "Zahnarztpraxis", "krankenhaus": "Krankenhaus/Reha",
        "arznei": "Apotheke", "hilfsmittel": "Hilfsmittellieferant", "heilmittel": "Heilmittelpraxis",
        "sonstige": "Leistungserbringer"}


def erbringer_verzeichnis(zeilen: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    verz: dict[str, dict[str, Any]] = {}
    namen: dict[str, Counter] = defaultdict(Counter)
    for z in zeilen:
        for rolle in ("erbringer", "verordner"):
            e = z.get(rolle)
            if not e or not e.get("key"):
                continue
            k = e["key"]
            v = verz.setdefault(k, {"key": k, "name": "", "typ": "", "fach": None, "fach_name": None, "ort": "",
                                    "adresse": "", "lanr": None, "nr": None, "zusatz": ""})
            namen[k][e.get("name") or ""] += 1
            typ = "Arztpraxis" if rolle == "verordner" else _TYP.get(z["bereich"], "Leistungserbringer")
            if not v["typ"] or (v["typ"] == "Leistungserbringer"):
                v["typ"] = typ
            for f in ("fach", "fach_name", "ort", "adresse", "lanr", "nr", "zusatz"):
                if e.get(f) and not v.get(f):
                    v[f] = e[f]
    for k, v in verz.items():
        v["name"] = namen[k].most_common(1)[0][0] if namen[k] else k
    return verz


def aerzte_bilden(zeilen: list[dict[str, Any]], verz: dict[str, dict[str, Any]], datenstand: str
                  ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    st: dict[str, dict[str, Any]] = {}
    for z in zeilen:
        tag = z.get("datum")
        for rolle in ("erbringer", "verordner"):
            e = z.get(rolle)
            if not e or not e.get("key"):
                continue
            s = st.setdefault(e["key"], {"key": e["key"], "kontakte": 0, "faelle": 0, "rezepte": 0, "erster": tag,
                                         "letzter": tag, "bereiche": Counter(), "diagnosen": Counter(),
                                         "medikamente": Counter()})
            s["kontakte"] += 1
            s["bereiche"][z["bereich"]] += 1
            if tag:
                s["erster"] = min(s["erster"] or tag, tag)
                s["letzter"] = max(s["letzter"] or tag, tag)
            if rolle == "erbringer" and z["bereich"] in ("ambulant", "zahn", "krankenhaus", "heilmittel"):
                s["faelle"] += 1
                for d in z.get("diagnosen") or []:
                    s["diagnosen"][d["icd"][:3]] += 1
            if rolle == "verordner":
                s["rezepte"] += 1
                for m in z.get("arzneimittel") or []:
                    s["medikamente"][(m.get("name") or "").split(" ")[0].title()] += 1
    aus = []
    for k, s in st.items():
        v = verz.get(k, {})
        aus.append({**{f: v.get(f) for f in ("name", "typ", "fach", "fach_name", "ort", "zusatz")}, "key": k,
                    "kontakte": s["kontakte"], "faelle": s["faelle"], "rezepte": s["rezepte"],
                    "erster": s["erster"], "letzter": s["letzter"], "bereiche": dict(s["bereiche"]),
                    "diagnosen": [{"icd": i, "anzahl": n} for i, n in s["diagnosen"].most_common(8)],
                    "medikamente": [{"name": n, "anzahl": c} for n, c in s["medikamente"].most_common(8)]})
    aus.sort(key=lambda a: (a["letzter"] or ""), reverse=True)
    fach: dict[str, dict[str, Any]] = {}
    for a in aus:
        if a["typ"] not in ("Arztpraxis", "Zahnarztpraxis"):
            continue
        name = a["fach_name"] or ("Zahnmedizin" if a["typ"] == "Zahnarztpraxis" else "Fachrichtung unbekannt")
        f = fach.setdefault(name, {"name": name, "faelle": 0, "aerzte": 0, "letzter": None, "rezepte": 0})
        f["faelle"] += a["faelle"]
        f["rezepte"] += a["rezepte"]
        f["aerzte"] += 1
        if a["letzter"] and (not f["letzter"] or a["letzter"] > f["letzter"]):
            f["letzter"] = a["letzter"]
    return aus, sorted(fach.values(), key=lambda f: -f["faelle"])


# ---------------------------------------------------------------- Zahnarzt und Bonusheft

def zahn_bilden(zeilen: list[dict[str, Any]], heute: str, daten_beginn: str | None) -> dict[str, Any]:
    zz = [z for z in zeilen if z["bereich"] == "zahn"]
    jahre: Counter = Counter()
    kontrollen: dict[str, str] = {}
    behandlungen: Counter = Counter()
    for z in zz:
        tag = z.get("von") or z.get("datum")
        if not tag:
            continue
        jahre[tag[:4]] += 1
        for lst in z.get("leistungen") or []:
            behandlungen[lst.get("t") or lst.get("code")] += int(lst.get("n") or 1)
            if wissen.BEMA_KONTROLLE.match(lst.get("code") or "") or (lst.get("t") or "").startswith(
                    "Eingehende Untersuchung"):
                if tag[:4] not in kontrollen or tag < kontrollen[tag[:4]]:
                    kontrollen[tag[:4]] = tag
    jahr = int(heute[:4])
    beginn = int(daten_beginn[:4]) if daten_beginn else None
    kette = []
    for j in range(jahr - 10, jahr + 1):
        s = str(j)
        if s in kontrollen:
            zustand = "ja"
        elif beginn and j < beginn:
            zustand = "unbekannt"
        elif j == jahr:
            zustand = "offen"
        else:
            zustand = "nein"
        kette.append({"jahr": j, "zustand": zustand, "datum": kontrollen.get(s)})
    vorjahre = [k for k in kette if k["jahr"] < jahr]
    fuenf = all(k["zustand"] == "ja" for k in vorjahre[-5:])
    zehn_luecken = sum(1 for k in vorjahre[-10:] if k["zustand"] == "nein")
    zehn_unbekannt = sum(1 for k in vorjahre[-10:] if k["zustand"] == "unbekannt")
    zehn = zehn_luecken == 0 and zehn_unbekannt == 0
    lueckenlos_seit = None
    for k in reversed(vorjahre):
        if k["zustand"] != "ja":
            break
        lueckenlos_seit = k["jahr"]
    regeln = wissen.BONUSHEFT
    stufe = "zehn" if zehn else ("fuenf" if fuenf else "ohne")
    letzte = max(kontrollen.values()) if kontrollen else None
    return {
        "termine_jahre": dict(sorted(jahre.items())), "kontrollen": dict(sorted(kontrollen.items())),
        "kette": kette, "lueckenlos_seit": lueckenlos_seit, "stufe": stufe,
        "prozent_2026": regeln["bis_2026"][stufe], "prozent_2027": regeln["ab_2027"][stufe],
        "zehn_mit_einer_luecke": zehn_luecken == 1 and zehn_unbekannt == 0, "letzte_kontrolle": letzte,
        "dieses_jahr_offen": str(jahr) not in kontrollen,
        "behandlungen": [{"t": t, "anzahl": n} for t, n in behandlungen.most_common(15)],
        "termine": len(zz),
    }


# ---------------------------------------------------------------- Krankenhaus, Hilfsmittel, Kosten

def krankenhaus_bilden(zeilen: list[dict[str, Any]]) -> list[dict[str, Any]]:
    aus = []
    for z in zeilen:
        if z["bereich"] != "krankenhaus":
            continue
        von, bis = _d(z.get("von")), _d(z.get("bis") or z.get("von"))
        tage = (bis - von).days + 1 if von and bis else None
        aus.append({"id": z.get("id"), "von": z.get("von"), "bis": z.get("bis"), "tage": tage,
                    "erbringer": (z.get("erbringer") or {}).get("key"),
                    "diagnosen": [d["icd"] for d in z.get("diagnosen") or []],
                    "leistungen": [lst for lst in z.get("leistungen") or [] if lst.get("code")],
                    "betrag": z.get("betrag"), "eigenanteil": z.get("eigenanteil")})
    return sorted(aus, key=lambda k: k["von"] or "", reverse=True)


def hilfsmittel_bilden(zeilen: list[dict[str, Any]]) -> dict[str, Any]:
    gruppen: dict[str, dict[str, Any]] = {}
    lieferungen = []
    jahre: Counter = Counter()
    for z in zeilen:
        if z["bereich"] != "hilfsmittel":
            continue
        tag = z.get("von") or z.get("verordnet") or z.get("datum")
        if tag:
            jahre[tag[:4]] += 1
        for lst in z.get("leistungen") or [{"gruppe": None, "gruppe_name": None, "n": 1}]:
            g = lst.get("gruppe") or "?"
            name = lst.get("gruppe_name") or "ohne Produktgruppe"
            e = gruppen.setdefault(g, {"gruppe": g, "name": name, "lieferungen": 0, "menge": 0, "letzte": None,
                                       "erbringer": Counter()})
            e["lieferungen"] += 1
            e["menge"] += lst.get("n") or 1
            if tag and (not e["letzte"] or tag > e["letzte"]):
                e["letzte"] = tag
            if (z.get("erbringer") or {}).get("key"):
                e["erbringer"][z["erbringer"]["key"]] += 1
        lieferungen.append({"datum": tag, "verordnet": z.get("verordnet"), "id": z.get("id"),
                            "erbringer": (z.get("erbringer") or {}).get("key"),
                            "verordner": (z.get("verordner") or {}).get("key"),
                            "gruppen": [lst.get("gruppe_name") for lst in z.get("leistungen") or []]})
    for g in gruppen.values():
        g["erbringer"] = [{"key": k, "anzahl": n} for k, n in g["erbringer"].most_common(3)]
    return {"gruppen": sorted(gruppen.values(), key=lambda g: -g["lieferungen"]), "jahre": dict(sorted(jahre.items())),
            "lieferungen": sorted(lieferungen, key=lambda x: x["datum"] or "", reverse=True)}


def kosten_bilden(zeilen: list[dict[str, Any]], summen: list[dict[str, Any]]) -> dict[str, Any]:
    jahre: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    zuzahlung: dict[str, float] = defaultdict(float)
    for z in zeilen:
        tag = z.get("datum")
        if not tag:
            continue
        if z.get("betrag") is not None:
            jahre[tag[:4]][z["bereich"]] += z["betrag"]
        for f in ("zuzahlung", "eigenanteil"):
            if z.get(f):
                zuzahlung[tag[:4]] += z[f]
    return {"jahre": {j: {b: round(v, 2) for b, v in w.items()} for j, w in sorted(jahre.items())},
            "zuzahlung": {j: round(v, 2) for j, v in sorted(zuzahlung.items())}, "dokumente": summen,
            "vorhanden": bool(jahre)}


# ---------------------------------------------------------------- Krankmeldungen

def _beleg(k: dict[str, Any]) -> dict[str, Any]:
    b = {"id": k.get("id"), "dok": k.get("dok"), "titel": k.get("titel"), "url": k.get("url"),
         "quelle": k.get("quelle"), "manuell": bool(k.get("manuell"))}
    return {s: v for s, v in b.items() if v not in (None, "", False)}


def _beleg_rang(k: dict[str, Any]) -> tuple:
    """Welche Kopie die Angaben liefert: sicher gelesen, mit Person, eigener Eintrag, mit Diagnosen, mit Art."""
    return (bool(k.get("unsicher")), not k.get("person"), not k.get("manuell"), not k.get("diagnosen"),
            not k.get("art"), str(k.get("id") or ""))


def krankmeldungen_zusammenfassen(km: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Dieselbe Krankmeldung aus mehreren Dokumenten nur einmal: gleiche Person und gleicher Zeitraum (z. B. in
    Synology Drive und Paperless abgelegt oder die Ausfertigungen für Arbeitgeber und Versicherte). Eine Krankmeldung
    ohne Person mit genau dem Zeitraum der Krankmeldung von genau einer Person zählt zu dieser. Die Kopien stehen als
    `belege` an der Krankmeldung, `doppelt` zählt die zusätzlichen. Mehrfach aufgerufen ändert sich nichts."""
    def zeitraum(k: dict[str, Any]) -> tuple[str, str]:
        return str(k["von"])[:10], str(k.get("bis") or k["von"])[:10]

    gueltig = [k for k in km if _d(k.get("von"))]
    personen_je_zeitraum: dict[tuple[str, str], set[str]] = defaultdict(set)
    for k in gueltig:
        if k.get("person"):
            personen_je_zeitraum[zeitraum(k)].add(k["person"])
    gruppen: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for k in gueltig:
        p = k.get("person") or ""
        kandidaten = personen_je_zeitraum.get(zeitraum(k)) or set()
        if not p and len(kandidaten) == 1:
            p = next(iter(kandidaten))
        gruppen.setdefault((p, *zeitraum(k)), []).append(k)
    aus = []
    for (p, _von, _bis), gruppe in gruppen.items():
        gruppe = sorted(gruppe, key=_beleg_rang)
        haupt = {**gruppe[0], "person": p}
        belege: list[dict[str, Any]] = []
        for k in gruppe:
            for b in k.get("belege") or [_beleg(k)]:
                if b not in belege:
                    belege.append(b)
        if len(belege) > 1:
            haupt["belege"], haupt["doppelt"] = belege, len(belege) - 1
            diagnosen = list(haupt.get("diagnosen") or [])
            for k in gruppe[1:]:
                diagnosen += [d for d in k.get("diagnosen") or [] if d.get("icd") not in {x.get("icd") for x in
                                                                                        diagnosen}]
            if diagnosen:
                haupt["diagnosen"] = diagnosen[:6]
            for feld in ("art", "festgestellt", "notiz"):
                if not haupt.get(feld):
                    wert = next((k.get(feld) for k in gruppe if k.get(feld)), None)
                    if wert:
                        haupt[feld] = wert
            haupt["arbeitsunfall"] = any(k.get("arbeitsunfall") for k in gruppe)
        aus.append(haupt)
    return aus


def krankmeldungen_bilden(km: list[dict[str, Any]], land: str, heute: str) -> dict[str, Any]:
    km = krankmeldungen_zusammenfassen(km)
    liste = []
    for k in sorted(km, key=lambda k: k.get("von") or ""):
        von, bis = _d(k.get("von")), _d(k.get("bis") or k.get("von"))
        if not von or not bis:
            continue
        je_jahr = kalender.tage(von, bis, land)
        liste.append({**k, "tage": sum(t[0] for t in je_jahr.values()), "arbeitstage": sum(t[1] for t in
                                                                                         je_jahr.values()),
                      "je_jahr": {str(j): {"tage": t[0], "arbeitstage": t[1]} for j, t in je_jahr.items()}})
    # Krankheitsfälle: aneinander anschließende Bescheinigungen (auch über Wochenenden/Feiertage) zusammenfassen
    faelle: list[dict[str, Any]] = []
    letzter_je_person: dict[str, dict[str, Any]] = {}
    for k in liste:
        von, bis = _d(k["von"]), _d(k["bis"])
        person = k.get("person") or ""
        letzter = letzter_je_person.get(person)  # nur Krankmeldungen derselben Person zusammenfassen
        if letzter:
            l_bis = _d(letzter["bis"])
            if von <= l_bis + timedelta(days=1) or kalender.nur_freie_tage_dazwischen(l_bis, von, land):
                letzter["bis"] = max(letzter["bis"], k["bis"])
                letzter["bescheinigungen"].append(k.get("id"))
                letzter["diagnosen"] |= {d["icd"][:3] for d in k.get("diagnosen") or []}
                continue
        fall = {"von": k["von"], "bis": k["bis"], "person": person, "bescheinigungen": [k.get("id")],
                "diagnosen": {d["icd"][:3] for d in k.get("diagnosen") or []}}
        faelle.append(fall)
        letzter_je_person[person] = fall
    for f in faelle:
        je = kalender.tage(_d(f["von"]), _d(f["bis"]), land)
        f["tage"] = sum(t[0] for t in je.values())
        f["arbeitstage"] = sum(t[1] for t in je.values())
        f["diagnosen"] = sorted(f["diagnosen"])
        f["ueber_6_wochen"] = f["tage"] > 42
        f["nahe_6_wochen"] = 35 <= f["tage"] <= 42
    # Krankheitstage: jeder Tag zählt je Person nur einmal, auch wenn sich Bescheinigungen überschneiden
    tage_je_person: dict[str, set[date]] = defaultdict(set)
    for k in liste:
        a, b = _d(k["von"]), _d(k.get("bis") or k["von"])
        tag, ende = min(a, b), max(a, b)
        while tag <= ende:
            tage_je_person[k.get("person") or ""].add(tag)
            tag += timedelta(days=1)
    jahre: dict[str, dict[str, Any]] = {}
    monate = Counter()
    gesamt_tage = gesamt_arbeitstage = 0
    for tage_set in tage_je_person.values():
        for tag in tage_set:
            e = jahre.setdefault(str(tag.year), {"jahr": str(tag.year), "bescheinigungen": 0, "tage": 0,
                                                 "arbeitstage": 0, "faelle": 0})
            e["tage"] += 1
            gesamt_tage += 1
            if kalender.ist_arbeitstag(tag, land):
                e["arbeitstage"] += 1
                gesamt_arbeitstage += 1
            monate[tag.month] += 1
    for k in liste:
        jahre.setdefault(k["von"][:4], {"jahr": k["von"][:4], "bescheinigungen": 0, "tage": 0, "arbeitstage": 0,
                                        "faelle": 0})["bescheinigungen"] += 1
    for f in faelle:
        jahre.setdefault(f["von"][:4], {"jahr": f["von"][:4], "bescheinigungen": 0, "tage": 0, "arbeitstage": 0,
                                        "faelle": 0})["faelle"] += 1
    j_heute = heute[:4]
    j_vor = str(int(j_heute) - 1)
    # Gleiche Diagnose in den letzten 12 Monaten (für die Hinweise zur Lohnfortzahlung)
    grenze = (_d(heute) - timedelta(days=365)).isoformat()
    gleiche = Counter()
    for f in faelle:
        if f["bis"] >= grenze:
            for d in f["diagnosen"]:
                gleiche[d] += f["tage"]
    return {
        "liste": list(reversed(liste)), "faelle": list(reversed(faelle)),
        "jahre": [jahre[j] for j in sorted(jahre)], "monate": {str(m): monate.get(m, 0) for m in range(1, 13)},
        "gesamt": {"bescheinigungen": len(liste), "faelle": len(faelle), "tage": gesamt_tage,
                   "arbeitstage": gesamt_arbeitstage,
                   "doppelte_belege": sum(k.get("doppelt") or 0 for k in liste),
                   "ueberlappende_tage": sum(k["tage"] for k in liste) - gesamt_tage,
                   "ohne_person": sum(1 for k in liste if not k.get("person")),
                   "zeitraum_aus_dateiname": sum(1 for k in liste if k.get("zeitraum_aus") == "dateiname"),
                   "dieses_jahr": jahre.get(j_heute, {}).get("tage", 0),
                   "dieses_jahr_arbeitstage": jahre.get(j_heute, {}).get("arbeitstage", 0),
                   "letztes_jahr": jahre.get(j_vor, {}).get("tage", 0),
                   "letztes_jahr_arbeitstage": jahre.get(j_vor, {}).get("arbeitstage", 0),
                   "schnitt_tage_fall": round(gesamt_tage / len(faelle), 1) if faelle else None,
                   "laengster_fall": max((f["tage"] for f in faelle), default=0),
                   "letzte": liste[-1]["von"] if liste else None},
        "gleiche_diagnose_12m": [{"icd": i, "tage": t} for i, t in gleiche.most_common() if t >= 21],
    }


# ---------------------------------------------------------------- Hauptfunktion

def auswerten(zeilen: list[dict[str, Any]], krankmeldungen: list[dict[str, Any]], kommunikation: list[dict[str, Any]],
              personen: dict[str, dict[str, Any]], datenstaende: dict[str, str], summen: list[dict[str, Any]],
              eingaben: dict[str, Any], heute: str, land: str = "BW") -> dict[str, Any]:
    zeilen = zusammenfuehren(zeilen)
    # vor dem Aufteilen je Person: eine Kopie ohne Person kann so der Person ihres Originals zugeordnet werden
    krankmeldungen = krankmeldungen_zusammenfassen(krankmeldungen)
    verz = erbringer_verzeichnis(zeilen)
    icd_texte: dict[str, str] = {}
    for z in zeilen:
        for d in z.get("diagnosen") or []:
            if d.get("t") and len(d["t"]) > len(icd_texte.get(d["icd"], "")):
                icd_texte[d["icd"]] = d["t"]
    je_person: dict[str, Any] = {}
    schluessel = sorted({z.get("person") or "" for z in zeilen} | {k.get("person") or "" for k in krankmeldungen} |
                        set(personen))
    for p in [ALLE, *[s for s in schluessel if s]]:
        zp = zeilen if p == ALLE else [z for z in zeilen if z.get("person") == p]
        kp = krankmeldungen if p == ALLE else [k for k in krankmeldungen if k.get("person") == p]
        komm = kommunikation if p == ALLE else [c for c in kommunikation if c.get("person") in (p, "")]
        stand = max(datenstaende.values(), default=heute) if p == ALLE else datenstaende.get(p) or heute
        je_person[p] = _person(zp, kp, komm, verz, stand, summen if p == ALLE else
                               [s for s in summen if s.get("person") == p], eingaben, heute, land, p)
    return {"zeilen": zeilen, "erbringer": verz, "icd": icd_texte, "personen": je_person}


def _person(zeilen: list[dict[str, Any]], km: list[dict[str, Any]], komm: list[dict[str, Any]],
            verz: dict[str, dict[str, Any]], datenstand: str, summen: list[dict[str, Any]], eingaben: dict[str, Any],
            heute: str, land: str, person: str) -> dict[str, Any]:
    tage = sorted(z["datum"] for z in zeilen if z.get("datum"))
    beginn = tage[0] if tage else None
    medikamente, aenderungen = medikamente_bilden(zeilen, eingaben, datenstand)
    erkrankungen, abgeleitet, ausgeschlossen = erkrankungen_bilden(zeilen, medikamente, datenstand, beginn, eingaben,
                                                                   person)
    aerzte, fachrichtungen = aerzte_bilden(zeilen, verz, datenstand)
    zahn = zahn_bilden(zeilen, heute, beginn)
    kh = krankenhaus_bilden(zeilen)
    himi = hilfsmittel_bilden(zeilen)
    kosten = kosten_bilden(zeilen, summen)
    au = krankmeldungen_bilden(km, land, heute)

    jahre: dict[str, dict[str, Any]] = {}

    def j(jahr: str) -> dict[str, Any]:
        return jahre.setdefault(jahr, {"jahr": jahr, **{b: 0 for b in wissen.BEREICH_REIHE}, "packungen": 0,
                                       "kh_tage": 0, "au_tage": 0, "kosten": 0.0, "zuzahlung": 0.0, "komm": 0,
                                       "diagnosen": 0})

    quartale: Counter = Counter()
    monate: Counter = Counter()
    saison: Counter = Counter()
    for z in zeilen:
        tag = z.get("datum")
        if not tag:
            continue
        e = j(tag[:4])
        e[z["bereich"]] = e.get(z["bereich"], 0) + 1
        monate[tag[:7]] += 1
        if z["bereich"] == "ambulant":
            quartale[_quartal(tag)] += 1
            saison[int(tag[5:7])] += 1
        if z["bereich"] == "arznei":
            e["packungen"] += sum(m.get("n") or 1 for m in z.get("arzneimittel") or [])
        if z.get("betrag"):
            e["kosten"] = round(e["kosten"] + z["betrag"], 2)
        for f in ("zuzahlung", "eigenanteil"):
            if z.get(f):
                e["zuzahlung"] = round(e["zuzahlung"] + z[f], 2)
        e["diagnosen"] += len(z.get("diagnosen") or [])
    for k in kh:
        if k["von"] and k["tage"]:
            j(k["von"][:4])["kh_tage"] += k["tage"]
    for e in au["jahre"]:
        j(e["jahr"])["au_tage"] += e["tage"]
    for c in komm:
        if c.get("datum"):
            j(c["datum"][:4])["komm"] += 1
    kap = Counter()
    for e in erkrankungen:
        if not e["ausgeblendet"]:
            kap[(e["kapitel"], e["kapitel_name"])] += 1
    atc = defaultdict(lambda: {"rezepte": 0, "packungen": 0})
    for m in medikamente:
        a = atc[m["atc_gruppe"]]
        a["rezepte"] += m["rezepte"]
        a["packungen"] += m["packungen"]
    letztes_rezept = next((z for z in zeilen if z["bereich"] == "arznei"), None)
    letzter_besuch = next((z for z in zeilen if z["bereich"] == "ambulant"), None)
    komm_grund = Counter(c["grund"] for c in komm)
    komm_jahre: dict[str, Counter] = defaultdict(Counter)
    for c in komm:
        if c.get("datum"):
            komm_jahre[c["datum"][:4]][c["grund"]] += 1
    kpi = {
        "datenstand": datenstand, "beginn": beginn, "ende": tage[-1] if tage else None,
        "leistungen": len(zeilen), "faelle": sum(1 for z in zeilen if z["bereich"] == "ambulant"),
        "aerzte": sum(1 for a in aerzte if a["typ"] == "Arztpraxis" and a["faelle"]),
        "rezepte": sum(1 for z in zeilen if z["bereich"] == "arznei"),
        "packungen": round(sum(m["packungen"] for m in medikamente), 1),
        "medikamente": len(medikamente), "medikamente_aktuell": sum(1 for m in medikamente if m["aktuell"]),
        "dauermedikamente": sum(1 for m in medikamente if m["dauer"] and m["aktuell"]),
        "erkrankungen": len(erkrankungen), "erkrankungen_dauerhaft": sum(1 for e in erkrankungen
                                                                         if e["status"] == "dauerhaft"),
        "erkrankungen_aktuell": sum(1 for e in erkrankungen if e["aktuell"] and e["status"] != "verdacht"),
        "krankenhaus": len(kh), "kh_tage": sum(k["tage"] or 0 for k in kh),
        "zahn": zahn["termine"], "hilfsmittel": sum(1 for z in zeilen if z["bereich"] == "hilfsmittel"),
        "dosis_aenderungen": sum(1 for a in aenderungen if a["art"] in ("staerke", "tagesdosis")),
        "au_tage": au["gesamt"]["tage"], "au_faelle": au["gesamt"]["faelle"], "kommunikation": len(komm),
        "letztes_rezept": letztes_rezept.get("datum") if letztes_rezept else None,
        "letztes_rezept_mittel": [m.get("name") for m in (letztes_rezept or {}).get("arzneimittel") or []][:6],
        "letzter_besuch": letzter_besuch.get("datum") if letzter_besuch else None,
        "letzter_besuch_bei": (letzter_besuch or {}).get("erbringer", {}).get("key") if letzter_besuch else None,
        "naechstes_rezept": min((m["naechstes"] for m in medikamente if m["naechstes"] and not m["ausgeblendet"]
                                 and m["naechstes"] >= heute), default=None),
    }
    return {
        "kpi": kpi, "jahre": [jahre[k] for k in sorted(jahre)],
        "quartale": [{"q": q, "faelle": n} for q, n in sorted(quartale.items())],
        "monate": dict(sorted(monate.items())), "saison": {str(m): saison.get(m, 0) for m in range(1, 13)},
        "erkrankungen": erkrankungen, "abgeleitet": abgeleitet, "ausgeschlossen": ausgeschlossen,
        "medikamente": medikamente, "dosis_aenderungen": aenderungen, "aerzte": aerzte,
        "fachrichtungen": fachrichtungen, "zahn": zahn, "krankenhaus": kh, "hilfsmittel": himi, "kosten": kosten,
        "krankmeldungen": au,
        "kapitel": [{"nr": k[0], "name": k[1], "anzahl": n} for k, n in sorted(kap.items(), key=lambda x: -x[1])],
        "atc": [{"gruppe": g, "name": wissen.ATC_GRUPPEN.get(g, g), **w} for g, w in
                sorted(atc.items(), key=lambda x: -x[1]["packungen"])],
        "kommunikation": {"gruende": [{"grund": g, "name": GRUND_NAMEN.get(g, g), "anzahl": n}
                                      for g, n in komm_grund.most_common()],
                          "jahre": {jr: dict(c) for jr, c in sorted(komm_jahre.items())}},
        "hinweise": hinweise_bilden(kpi, medikamente, aenderungen, zahn, au, kosten, heute, datenstand),
    }


def hinweise_bilden(kpi: dict[str, Any], medikamente: list[dict[str, Any]], aenderungen: list[dict[str, Any]],
                    zahn: dict[str, Any], au: dict[str, Any], kosten: dict[str, Any], heute: str, datenstand: str
                    ) -> list[dict[str, Any]]:
    h: list[dict[str, Any]] = []
    stand = _d(datenstand)
    if kpi["leistungen"] and stand:
        alter = (_d(heute) - stand).days
        naechste = (stand + timedelta(days=365)).isoformat()
        # ab 1.14.0 feste Kennungen (zum Abhaken): nach elf Monaten ein neuer Hinweis – die nächste Auskunft ist fällig
        h.append({"id": f"datenstand:{datenstand[:10]}" + ("" if alter < 330 else ":faellig"),
                  "art": "info" if alter < 330 else "pruefen", "icon": "mdi:calendar-sync",
                  "titel": f"Datenstand {datenstand[8:10]}.{datenstand[5:7]}.{datenstand[:4]}",
                  "text": wissen.LEISTUNGSAUSKUNFT_TEXT + (
                      f" Die nächste Auskunft ist etwa ab {naechste[8:10]}.{naechste[5:7]}.{naechste[:4]} zu "
                      "erwarten – dann in der ePA-App herunterladen und hochladen oder in Paperless ablegen."),
                  "quelle": "dak_la"})
    jahr = int(heute[:4])
    if zahn["termine"]:
        vorjahr = next((k for k in zahn["kette"] if k["jahr"] == jahr - 1), None)
        if vorjahr and vorjahr["zustand"] == "nein":
            h.append({"id": f"zahn:kontrolle:{jahr - 1}:fehlt", "art": "pruefen", "icon": "mdi:tooth-outline",
                      "titel": f"Keine Zahnarzt-Kontrolle {jahr - 1}",
                      "text": "In den Daten fehlt für das Vorjahr die Kontrolluntersuchung. Das kann am Datenstand "
                              "liegen – sonst unterbricht es die Bonusheft-Kette (Zuschuss zum Zahnersatz).",
                      "quelle": "bonus"})
        if zahn["dieses_jahr_offen"] and int(heute[5:7]) >= 9:
            h.append({"id": f"zahn:kontrolle:{jahr}:offen", "art": "info", "icon": "mdi:calendar-check",
                      "titel": f"Zahnarzt-Kontrolle {jahr}",
                      "text": "Für dieses Jahr ist noch keine Kontrolle in den Daten (die Daten können Monate "
                              "verzögert sein). Für das Bonusheft zählt eine Kontrolle je Kalenderjahr.",
                      "quelle": "bonus"})
        h.append({"id": f"zahn:bonus:{zahn['prozent_2026']}:{zahn['prozent_2027']}:{zahn['lueckenlos_seit'] or ''}",
                  "art": "info", "icon": "mdi:trophy-outline",
                  "titel": f"Bonusheft: {zahn['prozent_2026']} % (2026), ab 2027 {zahn['prozent_2027']} %",
                  "text": ("Lückenlos seit " + str(zahn["lueckenlos_seit"]) + ". " if zahn["lueckenlos_seit"]
                           else "") + "Zuschuss zum Zahnersatz bis Ende 2026: 60 %, mit 5 Jahren Bonusheft 70 %, "
                                      "mit 10 Jahren 75 %; ab 2027: 50 % / 60 % / 65 %.",
                  "quelle": "bstabg"})
    neu = [a for a in aenderungen if a["art"] in ("staerke", "tagesdosis") and stand and
           (stand - _d(a["datum"])).days <= 365]
    if neu:
        h.append({"id": "dosis:" + kennung(*sorted(f"{a['medikament']}|{a['datum']}|{a['text']}" for a in neu)),
                  "art": "info", "icon": "mdi:swap-vertical", "titel": f"{len(neu)} Dosisänderung(en) im letzten Jahr",
                  "text": "; ".join(f"{a['medikament']}: {a['text']}" for a in neu[:4]), "quelle": ""})
    faellig = [m for m in medikamente if m["naechstes"] and not m["ausgeblendet"] and m["dauer"] and
               heute <= m["naechstes"] <= (_d(heute) + timedelta(days=21)).isoformat()]
    if faellig:
        h.append({"id": "rezept:" + kennung(*sorted(f"{m.get('key') or m['name']}|{m['naechstes']}" for m in faellig)),
                  "art": "info", "icon": "mdi:prescription",
                  "titel": "Rezept bald fällig (geschätzt)",
                  "text": "; ".join(f"{m['name']}: etwa {m['naechstes'][8:10]}.{m['naechstes'][5:7]}."
                                    f"{m['naechstes'][:4]}" for m in faellig[:5]) +
                          " – geschätzt aus den bisherigen Abständen; neuere E-Rezepte fehlen in den Daten oft noch.",
                  "quelle": ""})
    for f in au["faelle"][:3]:
        if f["nahe_6_wochen"] or f["ueber_6_wochen"]:
            # Kennung je Fall und Stufe: über 6 Wochen (Krankengeld) kommt der Hinweis neu, auch wenn er abgehakt war
            h.append({"id": f"au:fall:{f['von']}:{f.get('person') or ''}:{'ueber' if f['ueber_6_wochen'] else 'nahe'}",
                      "art": "pruefen", "icon": "mdi:bed-outline", "von": f["von"], "bis": f["bis"],
                      "belege": sorted({str(b).split("#")[0] for b in f.get("bescheinigungen") or []
                                        if b and "#" in str(b)}),
                      "titel": f"Krankheitsfall mit {f['tage']} Tagen",
                      "text": "Die Lohnfortzahlung läuft je Krankheit bis zu 6 Wochen (42 Tage); danach zahlt die "
                              "Krankenkasse Krankengeld. Wiederholte Krankmeldungen wegen derselben Krankheit "
                              "werden zusammengerechnet.", "quelle": "efzg"})
            break
    for g in au["gleiche_diagnose_12m"][:1]:
        stufe = "ueber" if g["tage"] > 42 else "nahe" if g["tage"] >= 35 else "drei"
        h.append({"id": f"au:diagnose:{kennung(g['icd'])}:{stufe}", "art": "info", "icon": "mdi:counter",
                  "titel": f"{g['tage']} Krankheitstage mit {g['icd']} (12 Monate)",
                  "text": "Bei derselben Krankheit zählen die Tage für die 6-Wochen-Grenze zusammen, außer es lagen "
                          "6 Monate ohne Krankmeldung wegen dieser Krankheit dazwischen oder seit Beginn der ersten "
                          "Krankmeldung sind 12 Monate vergangen.", "quelle": "efzg"})
    letztes = max(kosten["zuzahlung"], default=None)
    if letztes and kosten["zuzahlung"][letztes] >= 100:
        h.append({"id": f"zz:{letztes}:summe", "art": "info", "icon": "mdi:cash-refund", "tab": "zuzahlung",
                  "jahr": int(letztes) if str(letztes).isdigit() else letztes,
                  "titel": f"Zuzahlungen {letztes}: {kosten['zuzahlung'][letztes]:.2f} €".replace(".", ","),
                  "text": wissen.ZUZAHLUNG_TEXT, "quelle": "zuzahlung"})
    return h
