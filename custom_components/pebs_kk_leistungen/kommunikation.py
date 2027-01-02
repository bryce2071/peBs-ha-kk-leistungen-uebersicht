"""Kommunikation mit der Krankenkasse: Mails und Schreiben einordnen (Richtung, Kanal, Grund)."""

from __future__ import annotations

import re
from typing import Any

from . import zellen

# (Schlüssel, Name, Symbol, Suchwörter) – Reihenfolge: genaue Gründe zuerst
GRUENDE: list[tuple[str, str, str, tuple[str, ...]]] = [
    ("newsletter", "Newsletter & Werbung", "mdi:newspaper-variant-outline",
     ("newsletter", "nl-service", "news.dak", "gewinnspiel", "angebot für sie")),
    ("postfach", "Nachricht im Online-Postfach", "mdi:mailbox-up-outline",
     ("sie haben post", "neue nachricht", "postfach", "meine dak")),
    ("epa", "ePA, App & Sicherheit", "mdi:cellphone-key",
     ("epa", "patientenakte", "neues gerät", "gerät wurde", "app verknüpft", "app verbunden", "dak id", "dak-id",
      "bitmarck", "zu ihrer information", "anmeldung", "zugangsdaten", "registrierung")),
    ("leistungsauskunft", "Leistungsauskunft & Patientenquittung", "mdi:file-document-outline",
     ("leistungsauskunft", "patientenquittung", "erhaltene leistungen", "leistungsdaten", "leistungsübersicht",
      "abrechnungsdaten")),
    ("au", "Krankmeldung & Krankengeld", "mdi:bed-outline",
     ("arbeitsunfähig", "au-bescheinigung", "krankengeld", "krankmeldung", "krankschreibung", "kinderkrankengeld")),
    ("hilfsmittel", "Hilfsmittel", "mdi:medical-bag",
     ("hilfsmittel", "himibew", "himi", "insulinpumpe", "sensor", "rollstuhl", "hörgerät", "kostenvoranschlag")),
    ("medikation", "Rezepte & Medikation", "mdi:pill",
     ("medikationsliste", "rezept", "e-rezept", "arzneimittel", "medikament")),
    ("bescheinigung", "Bescheinigung", "mdi:certificate-outline",
     ("bescheinigung", "nachweis", "mitgliedsbescheinigung", "beitragsbescheinigung")),
    ("karte", "Gesundheitskarte", "mdi:card-account-details-outline",
     ("gesundheitskarte", "egk", " pin", "puk", "versichertenkarte", "lichtbild", "foto für")),
    ("beitrag", "Beitrag & Mitgliedschaft", "mdi:cash-multiple",
     ("beitrag", "zusatzbeitrag", "mitgliedschaft", "familienversicherung", "beitragssatz", "einkommensfragebogen")),
    ("stammdaten", "Adresse & persönliche Daten", "mdi:home-edit-outline",
     ("adresse", "anschrift", "adresseingabe", "bankverbindung", "stammdaten", "namensänderung", "kontaktdaten")),
    ("erstattung", "Erstattung & Zuzahlung", "mdi:cash-refund",
     ("erstattung", "zuzahlung", "befreiung", "kostenübernahme", "kostenerstattung", "rechnung")),
    ("antrag", "Antrag & Bescheid", "mdi:file-sign",
     ("antrag", "bescheid", "genehmigung", "bewilligung", "ablehnung", "widerspruch", "entscheidung")),
    ("bonus", "Bonusprogramm & Vorsorge", "mdi:trophy-outline",
     ("bonus", "prämie", "präventionskurs", "gesundheitskurs", "vorsorge", "impfung", "check-up")),
    ("beratung", "Beratung & Termin", "mdi:account-voice",
     ("termin", "beratung", "rückruf", "chat", "videoberatung", "telefonat")),
    ("umfrage", "Umfrage", "mdi:poll", ("umfrage", "befragung", "feedback", "zufriedenheit")),
    ("sonstiges", "Sonstiges", "mdi:email-outline", ()),
]
GRUND_NAMEN = {g[0]: g[1] for g in GRUENDE}
GRUND_ICONS = {g[0]: g[2] for g in GRUENDE}
KANAELE = {"email": "E-Mail", "brief": "Brief/Dokument", "telefon": "Telefon", "app": "App/Online-Postfach",
           "persoenlich": "Persönlich", "sonstiges": "Sonstiges"}
RICHTUNGEN = {"eingang": "von der Kasse", "ausgang": "an die Kasse", "dokument": "Dokument"}


def grund(*texte: str) -> str:
    t = " " + " ".join(x or "" for x in texte).lower() + " "
    for schluessel, _name, _icon, woerter in GRUENDE:
        if any(w in t for w in woerter):
            return schluessel
    return "sonstiges"


def domains(text: str) -> list[str]:
    return [d.strip().lower().lstrip("@") for d in re.split(r"[,;\s]+", text or "") if d.strip()]


def adresse_passt(adresse: str, liste: list[str]) -> bool:
    a = (adresse or "").lower()
    m = re.search(r"@([\w.\-]+)", a)
    dom = m.group(1) if m else a
    return any(dom == d or dom.endswith("." + d) for d in liste)


def aus_mail(mail: dict[str, Any], kassen_domains: list[str], personen_vornamen: dict[str, str]) -> dict[str, Any]:
    """Mail (Betreff, Absender, Empfänger, Datum, Auszug) → Eintrag."""
    von = mail.get("von") or ""
    an = mail.get("an") or ""
    richtung = "eingang" if adresse_passt(von, kassen_domains) else ("ausgang" if adresse_passt(an, kassen_domains)
                                                                      else "eingang")
    betreff = (mail.get("betreff") or "").strip()
    g = grund(betreff, von, (mail.get("auszug") or "")[:400])
    kanal = "app" if g == "postfach" else "email"
    return {
        "id": "mail:" + str(mail.get("uid")), "datum": (mail.get("datum") or "")[:10], "zeit": mail.get("datum"),
        "richtung": richtung, "kanal": kanal, "grund": g, "betreff": betreff or "(ohne Betreff)",
        "von": von, "an": an, "auszug": (mail.get("auszug") or "")[:300], "anhaenge": mail.get("anhaenge") or [],
        "person": person_erkennen(betreff + " " + (mail.get("auszug") or ""), personen_vornamen),
        "link": mail.get("link"), "quelle": "mail",
    }


_KVNR = re.compile(r"\b([A-Z])(\d{9})\b")
_BRIEFKOPF_KASSE = re.compile(r"(Postzentrum|\bIhre\s+(?:DAK|TK|AOK|Barmer|IKK|BKK|KKH|hkk|Techniker)\b|"
                              r"Freundliche Grüße\s*\n\s*Ihre )", re.I)


def von_kasse(kopf: str, kassen_muster: list[str]) -> bool:
    """Schreiben der Krankenkasse selbst (nicht nur ein Arztbrief, in dem die Kasse genannt ist)."""
    t = kopf or ""
    if _BRIEFKOPF_KASSE.search(t[:1500]):
        return True
    if re.search(r"Krankenkasse\s+bzw\.?\s+Kostenträger", t[:400], re.I):
        return False  # Vordruck aus der Praxis (AU, Rezept, Überweisung) – kein Schreiben der Kasse
    for m in kassen_muster:
        if not m:
            continue
        if re.search(r"\b" + re.escape(m), t[:80], re.I) or re.search(r"\bIhre\s+" + re.escape(m) + r"\b", t, re.I):
            return True
    return False


def aus_dokument(meta: dict[str, Any], text: str, kassen_muster: list[str], personen_vornamen: dict[str, str],
                 art: str = "") -> dict[str, Any]:
    """Schreiben/Dokument (Paperless, Synology Drive, hochgeladen) → Eintrag."""
    titel = meta.get("titel") or ""
    kopf = (text or "")[:1500]
    datum = _briefdatum(kopf) or meta.get("datum") or ""
    if art in ("leistungsauskunft", "patientenquittung", "medikationsliste") and meta.get("datenstand"):
        datum = meta["datenstand"]
    richtung = "eingang" if (_BRIEFKOPF_KASSE.search(kopf) or any(
        re.search(r"\b" + re.escape(k) + r"\b", kopf[:400], re.I) for k in kassen_muster)) else "dokument"
    if re.search(r"\b(Widerspruch|Antrag auf|meinen Antrag|bitte ich)\b", kopf, re.I) and richtung == "dokument":
        richtung = "ausgang"
    g = {"leistungsauskunft": "leistungsauskunft", "patientenquittung": "leistungsauskunft",
         "medikationsliste": "medikation", "krankmeldung": "au"}.get(art) or grund(
        titel, meta.get("typ") or "", " ".join(meta.get("tags") or []), kopf[:600])
    return {
        "id": f"{meta.get('quelle', 'dok')}:{meta.get('id')}", "datum": (datum or "")[:10], "richtung": richtung,
        "kanal": "brief", "grund": g, "betreff": titel or "(ohne Titel)", "von": meta.get("korrespondent") or "",
        "an": "", "auszug": "" if art in ("leistungsauskunft", "patientenquittung", "medikationsliste") else
        _KVNR.sub(lambda m: m.group(1) + "…" + m.group(2)[-3:], re.sub(r"\s+", " ", kopf[:300]).strip()),
        "anhaenge": [],
        "person": person_erkennen(titel + " " + kopf, personen_vornamen), "link": meta.get("url"),
        "quelle": meta.get("quelle") or "dokument", "typ": meta.get("typ") or "",
    }


def _briefdatum(kopf: str) -> str | None:
    m = re.search(r"\bDatum:?\s+(\d{1,2}\.\d{1,2}\.\d{4})", kopf)
    if m:
        return zellen.datum(m.group(1))
    m = re.search(r"\b[A-ZÄÖÜ][a-zäöüß\-]+,\s*(?:den\s+)?(\d{1,2}\.\d{1,2}\.\d{4})", kopf)
    if m:
        return zellen.datum(m.group(1))
    return None


def person_erkennen(text: str, vornamen: dict[str, str]) -> str:
    """Personenschlüssel, wenn genau ein bekannter Vorname im Text vorkommt."""
    # ab 1.26.0: „Dr. med. Vorname …“ ist der Arzt, nicht die Person
    t = re.sub(r"\b(?:Prof\.?|Dr\.?)(?:\s+(?:Dr\.?|med\.?|dent\.?|univ\.?|habil\.?|rer\.?|nat\.?))*\s+[A-ZÄÖÜ][\w.-]*", " ", text or "")
    gefunden = {p for v, p in vornamen.items() if len(v) >= 3 and re.search(r"\b" + re.escape(v) + r"\b", t, re.I)}
    return next(iter(gefunden)) if len(gefunden) == 1 else ""
