"""Hinweise abhaken (ab 1.14.0) – mit denselben Zuständen wie „Zu tun“ im peBs Assistenten.

Reine Logik ohne Home Assistant (testbar mit ``python -m pytest tests``):

- Zustände: offen, zu prüfen, zu klären, wartet auf Antwort, später (bis zu einem Tag) – abgeschlossen: erledigt und
  ohne Tun nichts zu tun, nein – mache ich nicht, ignoriert. Schlüssel wie im Assistenten (``hat_sich_erledigt`` heißt
  in der Anzeige „nichts zu tun“, ``abgelehnt`` „nein – mache ich nicht“).
- Antworten stehen je Hinweis-Kennung im Speicher der Integration (``daten["antworten"]``) und werden nach jeder
  Auswertung an die Hinweise gehängt (``h["antwort"]``) – ohne neu auszuwerten, wenn sich nur eine Antwort ändert.
- Details je Hinweis: Dokumente (zum Ansehen in der Karte), ein Filter für Buchungen in peBs Kontoauszüge und ob
  offene Zahlungen aus „Zu überweisen“ (peBs Assistent) passen könnten.
- An die Zentrale im peBs Assistenten (peBs-Verbund) geht nur der Stand mit einer Prüfsumme als Kennung und einem
  neutralen Titel – keine Gesundheitsdaten.
"""

from __future__ import annotations

import hashlib
from datetime import date, timedelta
from typing import Any

STATUS = ("offen", "zu_pruefen", "zu_klaeren", "wartet", "erledigt", "hat_sich_erledigt", "abgelehnt", "ignoriert", "falsch")
ABSCHLUSS = ("erledigt", "hat_sich_erledigt", "abgelehnt", "ignoriert", "falsch")
OHNE_TUN = ("hat_sich_erledigt", "abgelehnt", "ignoriert", "falsch")
STATUS_TEXT = {
    "offen": "offen", "zu_pruefen": "zu prüfen", "zu_klaeren": "zu klären", "wartet": "wartet auf Antwort",
    "spaeter": "später", "erledigt": "erledigt", "hat_sich_erledigt": "nichts zu tun",
    "abgelehnt": "nein – mache ich nicht", "ignoriert": "ignoriert", "falsch": "stimmt nicht",
}
# andere Schreibweisen (Dienst von Hand, ältere Karten, Claude)
ALIAS = {"stimmt_nicht": "falsch", "nichts_zu_tun": "hat_sich_erledigt", "nein": "abgelehnt", "ignorieren": "ignoriert",
         "wieder_offen": "offen", "zuruecksetzen": "offen", "pruefen": "zu_pruefen", "klaeren": "zu_klaeren"}
SPAETER_MAX_TAGE = 730
# Stand im peBs-Verbund (offen | erledigt | ignoriert | spaeter)
VERBUND = {"erledigt": "erledigt", "hat_sich_erledigt": "erledigt", "abgelehnt": "ignoriert", "ignoriert": "ignoriert", "falsch": "ignoriert",
           "spaeter": "spaeter"}
ZENTRALE_TITEL = "Hinweis in peBs Krankenkassenleistungen"
# Antworten zu Hinweisen, die es nicht mehr gibt (etwa ein alter Datenstand), so lange behalten
VERGESSEN_TAGE = 400
ANTWORTEN_MAX = 600
# offene Zahlungen aus „Zu überweisen“ nur bei Hinweisen zu Zuzahlungen dieses und des Vorjahres
ZAHLUNGEN_JAHRE = 1


def kennung(*teile: Any) -> str:
    """Kurze Prüfsumme für Kennungen, in denen sonst Namen von Mitteln oder Diagnosen stünden."""
    roh = "|".join(str(t) for t in teile)
    return hashlib.sha1(roh.encode("utf-8")).hexdigest()[:10]  # noqa: S324 – Kennung, keine Sicherheit


def zentrale_id(hid: str) -> str:
    """Kennung eines Hinweises für die Zentrale im peBs Assistenten – nur eine Prüfsumme (ohne Datum oder Art)."""
    return "kk" + hashlib.sha1(f"pebs_kk_leistungen|{hid}".encode()).hexdigest()[:14]  # noqa: S324


def _d(iso: Any) -> date | None:
    try:
        return date.fromisoformat(str(iso)[:10]) if iso else None
    except ValueError:
        return None

# ---------------------------------------------------------------- „stimmt nicht“ und eigene Antworten
#
# - „stimmt nicht“ (``falsch``): Der Hinweis war falsch. Abgeschlossen ohne Tun; im peBs-Verbund zählt er als ignoriert.
# - Eigene Antwort: freier Text statt eines Zustands, im Dienst als ``eigen:<Text>``. ``deuten`` liest daraus einen
#   Zustand; gelingt das nicht, steht der Hinweis auf „zu klären“. Der Text bleibt an der Antwort (Feld ``eigen``).
#   Gleich in allen peBs-Integrationen mit dieser Datei (Vorlage: peBs Hausanalyse Live 1.28.0).
EIGEN = "eigen:"
EIGEN_MAX = 60
EIGEN_SPAETER_TAGE = 30
# Reihenfolge zählt: „war gar nicht so“ vor „nicht“, „mache ich nicht“ vor „mache“
DEUTUNG: tuple[tuple[str, str], ...] = (
    ("falsch", r"stimmt\s+(so\s+)?nicht|falsch|fehlalarm|fehlmeldung|irrtum|unsinn|quatsch|war\s+(gar\s+|ja\s+)?nicht\s+so"
               r"|gar\s+nicht\s+(so|wahr)|trifft\s+nicht\s+zu|gibt\s+es\s+nicht"),
    ("abgelehnt", r"(mache|mach|will|möchte)\s+ich\s+nicht|kommt\s+nicht\s+in\s*frage|\bnein\b"),
    ("ignoriert", r"ignor|egal|interessiert\s+(mich\s+)?nicht|nicht\s+wichtig|unwichtig"),
    ("spaeter", r"später|spaeter|morgen|nächste\s+woche|irgendwann|keine\s+zeit"),
    ("wartet", r"\bwarte|angefragt|bestellt|unterwegs|beantragt|termin\s+(ist\s+)?(gemacht|vereinbart)"),
    ("zu_klaeren", r"klär|klaer|nachfragen|\bfrage\b|weiß\s+(ich\s+)?nicht|unklar"),
    ("zu_pruefen", r"prüf|pruef|schau|nachsehen|kontrollier|beobacht"),
    ("erledigt", r"erledigt|gemacht|behoben|bezahlt|überwiesen|gekündigt|getauscht|gewechselt|umgestellt|geändert|geaendert|\bfertig\b"),
    ("hat_sich_erledigt", r"gewollt|absicht|passt(\s+so)?|in\s+ordnung|\bok\b|okay|nichts\s+zu\s+tun|so\s+richtig|bleibt\s+so|normal"),
)


def eigen_text(status: Any) -> str:
    """Der Text einer eigenen Antwort (``eigen:<Text>``), sonst „“."""
    s = str(status or "").strip()
    return " ".join(s[len(EIGEN):].split())[:EIGEN_MAX] if s.lower().startswith(EIGEN) else ""


GELERNT: dict[str, str] = {}  # eigene Antwort (klein) → Zustand: was du unter „Zu entscheiden“ gesagt hast (lernen.py)


def deuten(text: Any) -> str:
    """Eigene Antwort → Zustand oder „“, wenn der Text nichts davon erkennen lässt."""
    import re

    t = " ".join(str(text or "").split()).casefold()
    if not t:
        return ""
    if t[:EIGEN_MAX] in GELERNT:
        return GELERNT[t[:EIGEN_MAX]]
    for bedeutung, muster in DEUTUNG:
        if re.search(muster, t):
            return bedeutung
    return ""


def eigen_spaeter(status: Any, spaeter: Any, heute: str) -> Any:
    """Tag für „später“ aus einer eigenen Antwort ohne Tag: in EIGEN_SPAETER_TAGE Tagen."""
    if spaeter or not eigen_text(status):
        return spaeter
    h = _d(heute) or date.today()
    return (h + timedelta(days=EIGEN_SPAETER_TAGE)).isoformat()


def status_sauber(status: Any) -> str:
    if eigen_text(status):  # eigene Antwort: gedeutet, sonst „zu klären“
        return deuten(eigen_text(status)) or "zu_klaeren"
    s = str(status or "").strip().lower()
    s = ALIAS.get(s, s)
    if s != "spaeter" and s not in STATUS:
        raise ValueError(f"Unbekannter Zustand „{status}“.")
    return s


def spaeter_sauber(wert: Any, heute: str) -> str:
    """Tag für „später“: ab morgen, höchstens SPAETER_MAX_TAGE voraus."""
    tag, h = _d(wert), _d(heute)
    if not tag or not h:
        raise ValueError("Für „später“ einen Tag angeben (JJJJ-MM-TT).")
    if tag <= h:
        raise ValueError("„Später“ geht ab morgen.")
    if tag > h + timedelta(days=SPAETER_MAX_TAGE):
        raise ValueError(f"„Später“ höchstens {SPAETER_MAX_TAGE} Tage voraus.")
    return tag.isoformat()


def antwort_neu(status: Any, spaeter: Any, heute: str, zeit: str, von: str = "hand") -> dict[str, Any] | None:
    """Neue Antwort aus dem Dienst. None = wieder offen (die gespeicherte Antwort fällt weg)."""
    s = status_sauber(status)
    if s == "offen":
        return None
    a: dict[str, Any] = {"status": s, "zeit": zeit, "von": von}
    if eigen_text(status):
        a["eigen"] = eigen_text(status)
    if s == "spaeter":
        a["status"] = "offen"
        a["spaeter"] = spaeter_sauber(eigen_spaeter(status, spaeter, heute), heute)
    return a


def stand(antwort: dict[str, Any] | None, heute: str) -> dict[str, Any]:
    """Was die Karte zu einem Hinweis zeigt: status (mit „spaeter“, solange zurückgestellt), offen (steht unter den
    Hinweisen), zu (abgeschlossen), spaeter (Tag), wieder (zurückgestellt gewesen, der Tag ist da), zeit, von, notiz,
    verbund (in einer anderen peBs-Integration erledigt)."""
    a = antwort if isinstance(antwort, dict) else {}
    s = a.get("status") if a.get("status") in STATUS else "offen"
    tag = str(a.get("spaeter") or "")
    aus: dict[str, Any] = {"status": s, "offen": s not in ABSCHLUSS, "zu": s in ABSCHLUSS}
    if tag and s not in ABSCHLUSS:
        if tag > heute:
            aus.update(status="spaeter", offen=False, spaeter=tag)
        else:
            aus["wieder"] = tag
    for f in ("zeit", "von", "notiz", "auftrag", "eigen"):
        if a.get(f):
            aus[f] = a[f]
    if isinstance(a.get("verbund"), dict):
        aus["verbund"] = dict(a["verbund"])
    return aus


def verbund_status(antwort: dict[str, Any] | None, heute: str) -> str:
    """Stand für den peBs-Verbund: offen | erledigt | ignoriert | spaeter."""
    return VERBUND.get(stand(antwort, heute)["status"], "offen")


def alle_hinweise(ergebnis: dict[str, Any]) -> list[dict[str, Any]]:
    """Jeder Hinweis des Ergebnisses einmal (je Person, „alle“ und die Zuzahlungs-Hinweise des Haushalts)."""
    gesehen: set[int] = set()
    aus: list[dict[str, Any]] = []
    listen = [a.get("hinweise") or [] for a in (ergebnis.get("auswertung") or {}).values() if isinstance(a, dict)]
    listen.append((ergebnis.get("zuzahlung") or {}).get("hinweise") or [])
    for liste in listen:
        for h in liste:
            if isinstance(h, dict) and id(h) not in gesehen:
                gesehen.add(id(h))
                aus.append(h)
    return aus


def finden(ergebnis: dict[str, Any], hid: str) -> dict[str, Any] | None:
    return next((h for h in alle_hinweise(ergebnis) if h.get("id") == hid), None)


def anwenden(ergebnis: dict[str, Any], antworten: dict[str, dict[str, Any]], heute: str) -> int:
    """Antworten an alle Hinweise hängen; merkt sich, wann ein Hinweis zuletzt da war (gesehen). Antwort: Zahl der
    offenen Hinweise bei „alle“."""
    for h in alle_hinweise(ergebnis):
        a = antworten.get(str(h.get("id") or ""))
        if isinstance(a, dict) and a.get("gesehen") != heute:
            a["gesehen"] = heute
        h["antwort"] = stand(a, heute)
    alle = ((ergebnis.get("auswertung") or {}).get("alle") or {}).get("hinweise") or []
    return sum(1 for h in alle if (h.get("antwort") or {}).get("offen", True))


def aufraeumen(antworten: dict[str, dict[str, Any]], heute: str) -> int:
    """Antworten zu Hinweisen, die lange nicht mehr da waren, vergessen; höchstens ANTWORTEN_MAX behalten."""
    h = _d(heute)
    weg = 0
    if h:
        grenze = (h - timedelta(days=VERGESSEN_TAGE)).isoformat()
        for k in [k for k, a in antworten.items() if str((a or {}).get("gesehen") or (a or {}).get("zeit") or "")[:10]
                  < grenze]:
            antworten.pop(k)
            weg += 1
    if len(antworten) > ANTWORTEN_MAX:
        alt = sorted(antworten, key=lambda k: str(antworten[k].get("gesehen") or antworten[k].get("zeit") or ""))
        for k in alt[:len(antworten) - ANTWORTEN_MAX]:
            antworten.pop(k)
            weg += 1
    return weg


# ---------------------------------------------------------------- Details: Dokumente, Buchungen, Zahlungen

def _dok_kurz(d: dict[str, Any]) -> dict[str, Any]:
    return {"key": d.get("key"), "titel": d.get("titel") or d.get("art_name") or "Dokument",
            "art_name": d.get("art_name") or "", "datum": d.get("datenstand") or d.get("datum") or "",
            "quelle": d.get("quelle") or "", "ansicht": d.get("ansicht") or "", "url": d.get("url") or ""}


def _jahr_von(d: dict[str, Any]) -> str:
    zr = d.get("zeitraum") or {}
    return str(zr.get("bis") or zr.get("von") or d.get("datenstand") or d.get("datum") or "")[:4]


def ergaenzen(hinweise: list[dict[str, Any]], person: str, dokumente: list[dict[str, Any]], kasse: str,
              heute: str) -> None:
    """Details an die Hinweise einer Person hängen (person = Schlüssel oder „alle“):

    - ``dokumente``: Leistungsauskunft zum Datenstand, Krankmeldungen eines Krankheitsfalls, Patientenquittungen des
      Jahres einer Zuzahlung – je {key, titel, art_name, datum, quelle, ansicht, url}.
    - ``buchungen``: {titel, filter} für den Dienst ``pebs_kontoauszuege.buchungen`` – Eingänge von der Kasse
      (Erstattung, Krankengeld), Zahlungen an die Kasse (Vorauszahlung), Zahlungen an Apotheken eines Jahres.
    - ``zahlungen``: true, wenn offene Zahlungen aus „Zu überweisen“ dazugehören können (Zuzahlungen).
    """
    eigene = [d for d in dokumente if not d.get("ausgeblendet") and (person == "alle" or d.get("person") in (person, "",
                                                                                                          None))]
    nach_key = {d.get("key"): d for d in dokumente}
    j_heute = int(heute[:4])
    for h in hinweise:
        hid = str(h.get("id") or "")
        teile = hid.split(":")
        doks: list[dict[str, Any]] = []
        buchungen = None
        if teile[0] == "datenstand" and len(teile) > 1:
            doks = [d for d in eigene if d.get("art") == "leistungsauskunft" and d.get("datenstand") == teile[1]]
        elif hid.startswith("au:fall:"):
            doks = [nach_key[k] for k in h.get("belege") or [] if k in nach_key]
            if hid.endswith(":ueber") and kasse and h.get("von"):
                buchungen = {"titel": "Eingänge von der Krankenkasse seit Beginn (Krankengeld)",
                             "filter": {"suche": kasse, "richtung": "ein", "von": str(h["von"])[:10]}}
        elif teile[0] == "zz" and len(teile) > 2 and teile[1].isdigit():
            jahr, fall = int(teile[1]), teile[2]
            doks = [d for d in eigene if d.get("art") == "patientenquittung" and _jahr_von(d) == str(jahr)]
            if fall in ("zurueck", "erreicht") and kasse:
                buchungen = {"titel": f"Eingänge von der Krankenkasse seit {jahr} (Erstattung)",
                             "filter": {"suche": kasse, "richtung": "ein", "von": f"{jahr}-01-01"}}
            elif fall == "voraus" and kasse:
                buchungen = {"titel": f"Zahlungen an die Krankenkasse (Vorauszahlung für {jahr})",
                             "filter": {"suche": kasse, "richtung": "aus", "von": f"{jahr - 1}-09-01",
                                        "bis": f"{jahr}-01-31"}}
            elif fall in ("einnahmen", "prognose", "summe"):
                buchungen = {"titel": f"Zahlungen an Apotheken {jahr} (auch Selbstgekauftes)",
                             "filter": {"suche": "apotheke", "richtung": "aus", "von": f"{jahr}-01-01",
                                        "bis": f"{jahr}-12-31"}}
            if jahr >= j_heute - ZAHLUNGEN_JAHRE:
                h["zahlungen"] = True
        if doks:
            gesehen: set[str] = set()
            h["dokumente"] = [_dok_kurz(d) for d in doks if not (d.get("key") in gesehen or gesehen.add(d.get("key")))]
        if buchungen:
            h["buchungen"] = buchungen
