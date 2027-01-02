"""Hinweise für „Zu entscheiden“ im peBs Assistenten (ab 1.21.0).

Wunsch des Nutzers vom 31.12.2026: Fragen und Entscheidungen stehen nur noch im Persönlichen Berater (peBs
Assistent). Diese Integration liefert ihre Hinweise über ``assistent_offen`` und nimmt die Antwort über
``assistent_entscheiden`` an; in der eigenen Karte bleibt je Hinweis eine Zeile mit Sprung direkt zum Eintrag.
„Dokument zuordnen“ und die Zuzahlungsbelege sind Korrekturen bzw. Eintragen und bleiben in der Karte.

Gesundheitsdaten: Es gehen nur Titel und Text der Hinweise hinaus, so wie die Karte sie zeigt – keine Dokumente.
Jeder Hinweis steht nur einmal da, auch wenn er bei „Alle“ und bei einer Person vorkommt (gleiche Kennung).

Reine Logik ohne Home Assistant (testbar mit ``python -m pytest tests``). Vorlage: peBs Strom & Wasser 2.3.0.
"""

from __future__ import annotations

from typing import Any

from . import hinweise as hinw
from .const import DOKUMENT_URL

GRUPPE_HINWEISE = "hinweise"
GRUPPE_PERSON = "person"  # ab 1.22.0: Dokumente, bei denen keine Person erkannt wurde

ART_NAME = {"info": "Info", "pruefen": "Prüfen", "warnung": "Wichtig"}
SCHWERE_NAME = {"hoch": "Wichtig", "mittel": "Prüfen", "niedrig": "Tipp", "info": "Info"}

# Zustände, die das Formular „Anders beantworten …“ anbietet (Reihenfolge wie in der Karte)
FORM_ZUSTAND = ("zu_pruefen", "zu_klaeren", "wartet", "spaeter", "falsch", "abgelehnt", "ignoriert")

AKTION_ERLEDIGT = {"key": "erledigt", "name": "Erledigt", "icon": "mdi:check", "haupt": True}
AKTION_NICHTS = {"key": "hat_sich_erledigt", "name": "Nichts zu tun", "icon": "mdi:check-circle-outline"}
AKTION_ANDERS = {"key": "anders", "name": "Anders beantworten …", "icon": "mdi:dots-horizontal-circle-outline",
                 "formular": True}
AKTION_OFFEN = {"key": "offen", "name": "Wieder öffnen", "icon": "mdi:restore"}


def _eur(wert: Any) -> str:
    try:
        return f"{float(wert):,.0f} €".replace(",", ".")
    except (TypeError, ValueError):
        return ""


def _datum(iso: Any) -> str:
    s = str(iso or "")[:10]
    return f"{s[8:10]}.{s[5:7]}.{s[0:4]}" if len(s) == 10 else ""


def datei_felder(d: dict[str, Any]) -> dict[str, Any]:
    """Womit der Assistent ein Dokument im Eintrag zeigt (ab 1.26.0): Paperless-Kennung, sonst die eigene Ansicht
    (hochgeladen oder Synology Drive)."""
    k = str(d.get("key") or "")
    if k.startswith("paperless:") and k[10:].isdigit():
        return {"paperless_id": int(k[10:])}
    return {"datei": f"{DOKUMENT_URL}/{d['ansicht']}"} if d.get("ansicht") else {}


def belege(h: dict[str, Any], dokumente: list[dict[str, Any]] | None,
           buchungen: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Worauf der Hinweis beruht: seine Dokumente, sonst die neueste Leistungsauskunft; dazu Buchungen aus peBs
    Kontoauszüge und anklickbare Quellen."""
    docs = [d for d in h.get("dokumente") or [] if datei_felder(d)]
    if not docs:
        la = [d for d in dokumente or [] if d.get("art") == "leistungsauskunft" and not d.get("ausgeblendet")
              and datei_felder(d) and (not h.get("person") or d.get("person") in (h["person"], "", None))]
        docs = sorted(la, key=lambda d: str(d.get("datenstand") or d.get("datum") or ""), reverse=True)[:1]
    zeilen = [{"id": f"dok:{kennung(d.get('key'))}", "datum": str(d.get("datenstand") or d.get("datum") or "")[:10],
               "titel": str(d.get("titel") or "Dokument"), "text": str(d.get("art_name") or ""), **datei_felder(d)}
              for d in docs[:10]]
    zeilen += [{"id": f"b:{b.get('id')}", "datum": str(b.get("datum") or "")[:10],
                "titel": str(b.get("gegenpartei") or "Buchung"), "text": str(b.get("zweck") or ""),
                "betrag": b.get("betrag"), "angaben": [["Konto", str(b.get("konto") or "")]]} for b in buchungen or []]
    aus: dict[str, Any] = {}
    if len(zeilen) == 1 and docs:
        aus.update(datei_felder(docs[0]))
    elif zeilen:
        aus.update(details=zeilen, details_titel=" und ".join(x for x in (
            f"{len(docs[:10])} Dokument{'e' if len(docs[:10]) != 1 else ''}" if docs else "",
            str((h.get("buchungen") or {}).get("titel") or "Buchungen") if buchungen else "") if x))
    if q := [{"titel": str(x.get("titel") or x["url"]), "url": str(x["url"])} for x in h.get("quellen") or []
             if isinstance(x, dict) and x.get("url")]:
        aus["quellen"] = q
    return aus


def einnahmen_jahr(hid: str) -> int | None:
    """„zz:2024:einnahmen“ → 2024: Die Bruttoeinnahmen werden gleich in der Frage eingetragen."""
    t = str(hid).split(":")
    return int(t[1]) if len(t) == 3 and t[0] == "zz" and t[2] == "einnahmen" and t[1].isdigit() else None


def _quellen(quellen: Any) -> str:
    teile = []
    for q in quellen or []:
        if isinstance(q, dict):
            titel, url = str(q.get("titel") or "").strip(), str(q.get("url") or "").strip()
            if titel or url:
                teile.append("" if url else titel)  # mit Adresse: anklickbar im Feld „quellen“
        elif q:
            teile.append(str(q))
    teile = [t for t in teile if t]
    return "Quellen: " + " · ".join(teile) if teile else ""


def _felder(status: str, spaeter: str, notiz: str) -> list[dict[str, Any]]:
    return [
        {"key": "zustand", "name": "Zustand", "typ": "auswahl", "pflicht": True,
         "wert": status if status in FORM_ZUSTAND else "",
         "optionen": [{"wert": k, "name": hinw.STATUS_TEXT[k]} for k in FORM_ZUSTAND]},
        {"key": "wieder_am", "name": "Bei „später“: wieder zeigen ab", "typ": "datum", "wert": spaeter or "",
         "hinweis": "Leer lassen = in 30 Tagen."},
        {"key": "eigene_antwort", "name": "Eigene Antwort (statt Zustand)", "typ": "text", "wert": "",
         "hinweis": "Freier Text, z. B. „ist längst bezahlt“. Er wird gedeutet (erledigt, stimmt nicht …); "
                    "gelingt das nicht, steht der Hinweis auf „zu klären“."},
    ]


def hinweis_eintrag(h: dict[str, Any], heute: str) -> tuple[dict[str, Any], bool]:
    """Ein Hinweis als Eintrag für „Zu entscheiden“ – (eintrag, offen)."""
    a = h.get("antwort") or {}
    st = str(a.get("status") or "offen")
    unter = [str(h.get("person_name") or ""), ART_NAME.get(h.get("art"), "")]
    if h.get("ersparnis"):
        unter.append(f"bis {_eur(h['ersparnis'])}/Jahr")
    if h.get("frist"):
        unter.append(f"Frist {_datum(h['frist'])}")
    if st != "offen":
        unter.append(hinw.STATUS_TEXT.get(st, st) + (f" bis {_datum(a.get('spaeter'))}" if st == "spaeter" else ""))
    text = [str(h.get("text") or "").strip(), _quellen(h.get("quellen"))]
    if a.get("notiz"):
        text.append(f"Notiz: {a['notiz']}")
    offen = bool(h.get("offen", True))
    e: dict[str, Any] = {
        "id": str(h["id"]), "datum": str(h.get("datum") or h.get("seit") or heute)[:10], "titel": str(h.get("titel") or ""),
        "unter": " · ".join(x for x in unter if x), "hinweis": "\n".join(x for x in text if x),
    }
    if h.get("betrag"):
        e["betrag"] = h["betrag"]
    if offen:
        e["aktionen"] = [dict(AKTION_ERLEDIGT), dict(AKTION_NICHTS), dict(AKTION_ANDERS)]
        e["felder"] = _felder(st, str(a.get("spaeter") or ""), str(a.get("notiz") or ""))
    else:
        e["aktionen"] = [dict(AKTION_OFFEN)]
    return e, offen


def hinweis_antwort(aktion: str, werte: dict[str, Any] | None) -> dict[str, Any]:
    """Aktion aus „Zu entscheiden“ → {antwort, spaeter, notiz} für ``async_beantworten`` – ValueError mit Text für
    den Nutzer, wenn etwas fehlt."""
    werte = werte or {}
    notiz = str(werte.get("notiz") or "").strip() or None
    if aktion in ("erledigt", "hat_sich_erledigt", "offen"):
        return {"antwort": aktion, "spaeter": None, "notiz": None}
    if aktion != "anders":
        raise ValueError(f"Unbekannte Aktion „{aktion}“.")
    zustand = str(werte.get("zustand") or "").strip()
    eigen = " ".join(str(werte.get("eigene_antwort") or "").split())[:60]
    if eigen:  # eigene Antwort geht vor dem Zustand
        return {"antwort": "eigen:" + eigen, "spaeter": str(werte.get("wieder_am") or "").strip()[:10] or None,
                "notiz": str(werte.get("notiz") or "").strip() or None}
    if zustand not in FORM_ZUSTAND:
        raise ValueError("Bitte einen Zustand wählen.")
    spaeter = str(werte.get("wieder_am") or "").strip()[:10] or None
    return {"antwort": zustand, "spaeter": spaeter if zustand == "spaeter" else None, "notiz": notiz}


def gruppen(alle_hinweise: list[dict[str, Any]], heute: str, mit_verworfen: bool = False,
            dokumente: list[dict[str, Any]] | None = None,
            buchungen: dict[str, list[dict[str, Any]]] | None = None) -> list[dict[str, Any]]:
    """Gruppe für ``assistent_offen`` aus ``hinweise.alle_hinweise(ergebnis)`` – jede Kennung nur einmal."""
    offen_h: list[dict[str, Any]] = []
    zu_h: list[dict[str, Any]] = []
    gesehen: set[str] = set()
    for h in alle_hinweise or []:
        hid = str(h.get("id") or "")
        if not hid or hid in gesehen:
            continue
        gesehen.add(hid)
        e, offen = hinweis_eintrag({**h, "offen": (h.get("antwort") or {}).get("offen", True)}, heute)
        if offen:  # ab 1.26.0: Dokumente und Buchungen stehen in der Frage
            e.update(belege(h, dokumente, (buchungen or {}).get(hid)))
            if jahr := einnahmen_jahr(hid):
                e["felder"] = [{"key": "einnahmen", "name": f"Bruttoeinnahmen des Haushalts {jahr}", "typ": "zahl",
                                "einheit": "€", "schritt": 0.01, "min": 0, "pflicht": True,
                                "hinweis": "Alle im Haushalt zusammen; steht auf den Lohnsteuerbescheinigungen."}]
                e["aktionen"] = [{"key": "einnahmen", "name": "Einnahmen eintragen …", "icon": "mdi:cash-edit",
                                  "haupt": True, "formular": True}, dict(AKTION_NICHTS)]
        (offen_h if offen else zu_h).append(e)
    return [
        {"key": GRUPPE_HINWEISE, "titel": "Krankenkasse: Hinweise", "icon": "mdi:hospital-box-outline",
         "text": "Hinweise aus peBs Krankenkassenleistungen.\n"
                 "„Erledigt“ und „Nichts zu tun“ schließen ab; „Anders beantworten …“ bietet zu prüfen, zu klären, "
                 "wartet auf Antwort, später, nein – mache ich nicht und ignoriert.\n"
                 "Abgeschlossenes verschwindet hier und in der Karte; „Wieder öffnen“ holt es zurück.\n"
                 "Unter jedem Hinweis stehen die Dokumente zum Öffnen und, wo es passt, die Buchungen vom Konto.",
         "leer": "Keine offenen Hinweise.", "eintraege": offen_h, "verworfen": zu_h if mit_verworfen else []},
    ]


# ---------------------------------------------------------------- „Für wen ist das Dokument?“ (ab 1.22.0)

def kennung(schluessel: Any) -> str:
    """Kurze Kennung eines Dokuments (FNV-1a über UTF-8, wie ``_dokKennung`` in der Karte) – die Schlüssel
    („datei:langer Name …“) sind für den Sprung zu lang."""
    h = 0x811C9DC5
    for b in str(schluessel or "").encode("utf-8"):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return f"d{h:08x}"


def ohne_person(dokumente: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Dokumente, die ausgewertet werden, bei denen aber niemand erkannt wurde (auch nicht aus Titel oder Betreff) –
    ab 1.22.1 nur die mit Leistungen oder Krankmeldungen: Nur dort ändert die Person etwas an der Auswertung. Ein
    Schreiben ohne beides (PIN-Brief, Überweisung …) ist keine Frage wert; zuordnen geht weiter im Reiter „Dokumente“."""
    return [x for x in dokumente or [] if not x.get("person") and not x.get("ausgeblendet")
            and (x.get("zeilen") or x.get("krankmeldungen"))]


def person_gruppe(dokumente: list[dict[str, Any]] | None, personen: list[dict[str, Any]] | None,
                  heute: str) -> dict[str, Any]:
    """Gruppe „Für wen ist das Dokument?“ (vom Nutzer am 1.1.2027 bestätigt; Vorbild: peBs Laborwerte). „Dokument
    zuordnen“ im Reiter „Dokumente“ bleibt für nachträgliche Änderungen."""
    wahl = [{"wert": str(p["key"]), "name": str(p.get("name") or p["key"])} for p in personen or []
            if p.get("key") and not p.get("ziel")]
    eintraege = []
    for x in ohne_person(dokumente):
        inhalt = [f"{x['zeilen']} Leistungen" if x.get("zeilen") else "",
                  f"{x['krankmeldungen']} Krankmeldungen" if x.get("krankmeldungen") else ""]
        e: dict[str, Any] = {
            "id": kennung(x.get("key")), "datum": str(x.get("datenstand") or x.get("datum") or heute)[:10],
            "titel": f"Für wen ist das Dokument „{x.get('titel') or x.get('key')}“?",
            "unter": " · ".join(t for t in (str(x.get("art_name") or ""), *inhalt) if t),
            "hinweis": "Auf dem Dokument ließ sich kein Name aus dem Haushalt lesen – es zählt bisher nur bei „Alle“.",
            **datei_felder(x),
            "aktionen": [{"key": "nicht_auswerten", "name": "Nicht auswerten", "icon": "mdi:eye-off-outline"}],
        }
        if wahl:
            e["aktionen"].insert(0, {"key": "zuordnen", "name": "Person wählen …", "icon": "mdi:account-outline",
                                     "haupt": True, "formular": True})
            e["felder"] = [{"key": "person", "name": "Person", "typ": "auswahl", "pflicht": True, "wert": "",
                            "optionen": wahl}]
        eintraege.append(e)
    return {"key": GRUPPE_PERSON, "titel": "Krankenkasse: Für wen ist das Dokument?", "icon": "mdi:account-question-outline",
            "text": "Dokumente, auf denen keine Person erkannt wurde.\n"
                    "„Person wählen …“ ordnet das Dokument zu – seine Leistungen und Krankmeldungen zählen dann bei "
                    "dieser Person. „Nicht auswerten“ blendet es aus (rückgängig im Reiter „Dokumente“).",
            "leer": "Bei allen Dokumenten ist klar, für wen sie sind.", "eintraege": eintraege, "verworfen": []}


def dokument_zu_kennung(dokumente: list[dict[str, Any]] | None, eid: str) -> dict[str, Any] | None:
    return next((x for x in dokumente or [] if kennung(x.get("key")) == eid), None)

