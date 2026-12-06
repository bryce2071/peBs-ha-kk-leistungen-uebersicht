"""Dokument erkennen und auslesen: Leistungsauskunft, Medikationsliste, Patientenquittung, Krankmeldung, sonstiges."""

from __future__ import annotations

import logging
from collections import Counter
from typing import Any

from . import krankmeldung, leistungsauskunft, medikationsliste, patientenquittung, pdf_lesen, zellen

_LOGGER = logging.getLogger(__name__)
ARTEN = {
    "leistungsauskunft": "Leistungsauskunft",
    "medikationsliste": "Medikationsliste",
    "patientenquittung": "Patientenquittung",
    "krankmeldung": "Krankmeldung",
    "sonstiges": "Schreiben/Dokument",
    "leer": "ohne Text",
}


def lesen(pdf: bytes | None, text: str | None, meta: dict[str, Any], heute: str) -> dict[str, Any]:
    """PDF (bevorzugt, wegen der Spaltenpositionen) und/oder Text eines Dokuments auswerten."""
    hinweise: list[str] = []
    seiten = None
    pos_text = ""
    if pdf and pdf_lesen.ist_pdf(pdf):
        try:
            seiten = pdf_lesen.seiten(pdf)
            pos_text = "\n".join(z["text"] for s in seiten for z in pdf_lesen.zeilen(s["teile"]))
        except Exception as err:  # noqa: BLE001 – unlesbare PDFs: mit dem Text weitermachen
            hinweise.append(f"PDF nicht lesbar ({err}) – es wird nur der Text genutzt.")
            seiten = None
    voll = pos_text if len(pos_text.strip()) > 50 else (text or "")
    if not voll.strip() and pdf and seiten is not None:
        try:
            voll = pdf_lesen.text(pdf)
        except Exception as err:  # noqa: BLE001 – beschädigte PDF: ohne Text weiter
            hinweise.append(f"PDF nicht lesbar ({err}).")
    titel = meta.get("titel") or ""
    ergebnis: dict[str, Any] = {"art": "sonstiges", "kopf": {}, "zeilen": [], "krankmeldungen": [], "statistik": {},
                                "hinweise": hinweise, "text_kopf": voll[:1500]}
    if not voll.strip():
        ergebnis["art"] = "leer"
        hinweise.append("Kein Text gefunden (Scan ohne Texterkennung?). Über Paperless wird der Text erkannt.")
        return ergebnis

    if leistungsauskunft.ist_leistungsauskunft(voll):
        ergebnis["art"] = "leistungsauskunft"
        ergebnis["kopf"] = leistungsauskunft.kopf_lesen(voll)
        zeilen, stat = [], {}
        info = None
        text_zeilen, text_stat = leistungsauskunft.aus_text(text if (text or "").strip() else voll)
        abgleich = None
        if seiten:
            zeilen, stat = leistungsauskunft.aus_seiten(seiten)
            if stat.get("zusammengezogen", 0) > 3 and len(zeilen) < 3:
                zeilen = []
            info = leistungsauskunft.positionen_info(seiten)
            abgleich = leistungsauskunft.abgleich(zeilen, text_zeilen) if zeilen else None
            if _zellen_fliessen(zeilen, stat, abgleich):
                # zweiter Versuch: Text an jeder neu gesetzten Position trennen; das bessere Ergebnis gilt
                try:
                    g_zeilen, g_stat = leistungsauskunft.aus_seiten(pdf_lesen.seiten(pdf, trennen=True))
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug("Getrenntes Lesen fehlgeschlagen: %s", err)
                    g_zeilen, g_stat = [], {}
                g_abgleich = leistungsauskunft.abgleich(g_zeilen, text_zeilen) if g_zeilen else None
                stat["getrennt_versucht"] = len(g_zeilen)
                if _besser(g_zeilen, g_stat, g_abgleich, zeilen, stat, abgleich):
                    zeilen, stat, abgleich = g_zeilen, {**g_stat, "getrennt_versucht": len(g_zeilen),
                                                        "getrennt_gewaehlt": True}, g_abgleich
        if not zeilen or (abgleich and not abgleich["passt"]):
            pos_stat = stat
            zeilen, stat = text_zeilen, text_stat
            if pos_stat.get("datensaetze"):
                stat["positionen_verworfen"] = pos_stat.get("datensaetze")
            for schluessel in ("aufbau", "koepfe", "kopf_ergaenzt", "kopf_ausgerichtet"):
                if pos_stat.get(schluessel):
                    stat[schluessel] = pos_stat[schluessel]
            if zeilen:
                hinweise.append("Spalten ohne Positionen gelesen – Namen und Diagnosetexte können ungenau sein.")
        if info:
            stat["positionen_info"] = info
        if abgleich:
            stat["abgleich"] = abgleich
        ergebnis["zeilen"], ergebnis["statistik"] = zeilen, stat
    elif medikationsliste.ist_medikationsliste(voll):
        ergebnis["art"] = "medikationsliste"
        ergebnis["kopf"] = medikationsliste.kopf_lesen(voll)
        zeilen, stat = (medikationsliste.aus_seiten(seiten) if seiten else ([], {}))
        if not zeilen:
            zeilen, stat = medikationsliste.aus_text(text if (text or "").strip() else voll)
        ergebnis["zeilen"], ergebnis["statistik"] = zeilen, stat
    elif patientenquittung.ist_patientenquittung(voll):
        ergebnis["art"] = "patientenquittung"
        quelle_text = text if (text or "").strip() else voll
        ergebnis["kopf"] = patientenquittung.kopf_lesen(quelle_text)
        ergebnis["zeilen"], ergebnis["statistik"] = patientenquittung.aus_text(quelle_text)
        hinweise.append("Patientenquittung aus der Texterkennung gelesen – Beträge und Namen ohne Gewähr.")
    elif krankmeldung.ist_krankmeldung(voll, titel):
        ergebnis["art"] = "krankmeldung"
        ergebnis["krankmeldungen"] = krankmeldung.lesen(voll, titel, heute)
        ergebnis["kopf"] = {"kvnr": zellen.kvnr(voll)}
        if not ergebnis["krankmeldungen"]:
            hinweise.append("Krankmeldung erkannt, aber kein Zeitraum gefunden – bitte von Hand eintragen.")
    else:
        ergebnis["kopf"] = {"kvnr": zellen.kvnr(voll)}

    kopf = ergebnis["kopf"]
    if kopf.get("kvnr") or kopf.get("name"):
        kopf["person"] = zellen.person_schluessel(kopf.get("kvnr"), kopf.get("name"))
        kopf["kvnr_maske"] = zellen.kvnr_maske(kopf.get("kvnr"))
    ergebnis["statistik"]["bereiche"] = dict(Counter(z["bereich"] for z in ergebnis["zeilen"]))
    ergebnis["statistik"]["unsicher"] = sum(1 for z in ergebnis["zeilen"] if z.get("unsicher"))
    ergebnis["statistik"]["zeilen"] = len(ergebnis["zeilen"])
    return ergebnis


def _ueberlang_anteil(stat: dict[str, Any]) -> float:
    aufbau = (stat or {}).get("aufbau") or {}
    teile = sum(a.get("teile", 0) for a in aufbau.values())
    return sum(a.get("ueberlang", 0) for a in aufbau.values()) / teile if teile else 0.0


def _zellen_fliessen(zeilen: list[dict[str, Any]], stat: dict[str, Any], abgleich: dict[str, Any] | None) -> bool:
    """Hinweise darauf, dass Zellen über Spaltengrenzen hinweg in einem Stück stehen."""
    return (not zeilen or (abgleich is not None and not abgleich["passt"]) or stat.get("zusammengezogen", 0) > 0
            or _ueberlang_anteil(stat) > 0.03)


def _besser(neu: list[dict[str, Any]], neu_stat: dict[str, Any], neu_abgleich: dict[str, Any] | None,
            alt: list[dict[str, Any]], alt_stat: dict[str, Any], alt_abgleich: dict[str, Any] | None) -> bool:
    if not neu:
        return False
    if not alt:
        return True
    if (neu_abgleich or {}).get("passt") != (alt_abgleich or {}).get("passt"):
        return bool((neu_abgleich or {}).get("passt"))
    g_neu, g_alt = (neu_abgleich or {}).get("gemeinsam", 0), (alt_abgleich or {}).get("gemeinsam", 0)
    if g_neu != g_alt:
        return g_neu > g_alt
    return _ueberlang_anteil(neu_stat) < _ueberlang_anteil(alt_stat) - 0.01


def statistik_ohne_inhalt(ergebnis: dict[str, Any]) -> dict[str, Any]:
    """Zählwerte zum Prüfen des Auslesens – ohne Namen, Diagnosen oder Medikamente."""
    zeilen = ergebnis.get("zeilen") or []
    bereiche = Counter(z["bereich"] for z in zeilen)
    mit = Counter()
    for z in zeilen:
        b = z["bereich"]
        if z.get("erbringer", {}).get("name"):
            mit[f"{b}:mit_erbringer"] += 1
        if (z.get("erbringer") or {}).get("lanr") or (z.get("verordner") or {}).get("lanr"):
            mit[f"{b}:mit_lanr"] += 1
        if z.get("diagnosen"):
            mit[f"{b}:mit_diagnosen"] += 1
            mit[f"{b}:diagnosen"] += len(z["diagnosen"])
            mit[f"{b}:diagnosen_ohne_text"] += sum(1 for d in z["diagnosen"] if not d.get("t"))
        if z.get("arzneimittel"):
            mit[f"{b}:arzneimittel"] += len(z["arzneimittel"])
        if z.get("leistungen"):
            mit[f"{b}:leistungen"] += len(z["leistungen"])
        if z.get("bis") is None and b in ("ambulant", "zahn", "krankenhaus"):
            mit[f"{b}:ohne_bis"] += 1
        if z.get("betrag") is not None:
            mit[f"{b}:mit_betrag"] += 1
    return {"art": ergebnis.get("art"), "weg": (ergebnis.get("statistik") or {}).get("weg"),
            "datensaetze": (ergebnis.get("statistik") or {}).get("datensaetze"),
            "ohne_spalte": (ergebnis.get("statistik") or {}).get("ohne_spalte"),
            "zusammengezogen": (ergebnis.get("statistik") or {}).get("zusammengezogen"),
            "seiten": (ergebnis.get("statistik") or {}).get("seiten"), "bereiche": dict(bereiche),
            "felder": dict(sorted(mit.items())), "unsicher": sum(1 for z in zeilen if z.get("unsicher")),
            "krankmeldungen": len(ergebnis.get("krankmeldungen") or []), "hinweise": ergebnis.get("hinweise") or [],
            "datenstand": (ergebnis.get("kopf") or {}).get("datenstand"),
            "positionen_info": (ergebnis.get("statistik") or {}).get("positionen_info"),
            "abgleich": (ergebnis.get("statistik") or {}).get("abgleich"),
            "koepfe": (ergebnis.get("statistik") or {}).get("koepfe"),
            "kopf_ergaenzt": (ergebnis.get("statistik") or {}).get("kopf_ergaenzt"),
            "positionen_verworfen": (ergebnis.get("statistik") or {}).get("positionen_verworfen"),
            "kopf_ausgerichtet": (ergebnis.get("statistik") or {}).get("kopf_ausgerichtet"),
            "getrennt_versucht": (ergebnis.get("statistik") or {}).get("getrennt_versucht"),
            "getrennt_gewaehlt": (ergebnis.get("statistik") or {}).get("getrennt_gewaehlt"),
            "aufbau": (ergebnis.get("statistik") or {}).get("aufbau"),
            "zeitraum": (ergebnis.get("kopf") or {}).get("zeitraum")}
