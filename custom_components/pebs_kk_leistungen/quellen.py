"""Datenquellen: Ordner für hochgeladene Dateien, Paperless-ngx, Synology Drive (WebDAV), Mailpostfach (IMAP).

Es werden keine eigenen Zugangsdaten gespeichert – genutzt werden die Zugänge der Integrationen Paperless-ngx,
WebDAV und IMAP. Gelesen wird nur (Mails mit BODY.PEEK und ``readonly``); einzige Ausnahme ist das ausdrückliche
Senden einer Datei an Paperless auf Knopfdruck.
"""

from __future__ import annotations

import asyncio
import email
import html as html_mod
import logging
import os
import re
import xml.etree.ElementTree as ET
from email.header import decode_header, make_header
from email.utils import getaddresses, parsedate_to_datetime
from typing import Any
from urllib.parse import quote, unquote, urlsplit

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    DRIVE_MAX_DATEIEN,
    DRIVE_TIEFE,
    IMAP_DOMAIN,
    IMAP_MAX_NEU,
    KEIN,
    MAX_DATEI_BYTES,
    PAPERLESS_DOMAIN,
    PAPERLESS_MAX,
    PAPERLESS_SEITE,
    WEBDAV_DOMAIN,
    ZEITLIMIT_S,
)
from .verbindung import nochmal

_LOGGER = logging.getLogger(__name__)


class QuellenFehler(Exception):
    """Eine Quelle ist nicht erreichbar oder liefert Unerwartetes."""


async def _ganz_lesen(antwort: Any) -> bytes | None:
    """Ganzen Inhalt lesen (``content.read(n)`` liefert nur, was gerade da ist); zu groß → None."""
    if antwort.content_length and antwort.content_length > MAX_DATEI_BYTES:
        return None
    daten = bytearray()
    async for stueck in antwort.content.iter_chunked(1 << 16):
        daten += stueck
        if len(daten) > MAX_DATEI_BYTES:
            return None
    return bytes(daten)


def _eintrag(hass: HomeAssistant, domain: str, wahl: str | None) -> Any:
    """Gewählter Eintrag einer Integration, sonst der erste geladene."""
    if wahl == KEIN:
        return None
    eintraege = [e for e in hass.config_entries.async_entries(domain) if not getattr(e, "disabled_by", None)]
    if wahl:
        return next((e for e in eintraege if e.entry_id == wahl), None)
    eintraege.sort(key=lambda e: getattr(e, "state", None) is not ConfigEntryState.LOADED)
    return eintraege[0] if eintraege else None


# ---------------------------------------------------------------- Ordner im Konfigurationsverzeichnis

def ordner_liste(pfad: str) -> list[dict[str, Any]]:
    """PDF- und Textdateien im Ordner (blockierend)."""
    os.makedirs(pfad, exist_ok=True)
    aus = []
    for name in sorted(os.listdir(pfad)):
        voll = os.path.join(pfad, name)
        if not os.path.isfile(voll) or name.startswith("."):
            continue
        if not name.lower().endswith((".pdf", ".txt")):
            continue
        st = os.stat(voll)
        aus.append({"name": name, "pfad": voll, "groesse": st.st_size, "stand": f"{int(st.st_mtime)}:{st.st_size}"})
    return aus


def datei_lesen(pfad: str) -> bytes:
    with open(pfad, "rb") as f:
        return f.read(MAX_DATEI_BYTES + 1)


def sicherer_name(name: str) -> str:
    basis = os.path.basename(name or "datei.pdf")
    basis = re.sub(r"[^\w.\- ]+", "_", basis).strip(" .") or "datei.pdf"
    return basis[:120]


def datei_schreiben(ordner: str, name: str, daten: bytes) -> str:
    os.makedirs(ordner, exist_ok=True)
    ziel = os.path.join(ordner, sicherer_name(name))
    stamm, endung = os.path.splitext(ziel)
    nr = 1
    while os.path.exists(ziel):
        ziel = f"{stamm}_{nr}{endung}"
        nr += 1
    with open(ziel, "wb") as f:
        f.write(daten)
    return ziel


# ---------------------------------------------------------------- Paperless-ngx

def paperless_zugang(hass: HomeAssistant, wahl: str | None) -> dict[str, Any] | None:
    e = _eintrag(hass, PAPERLESS_DOMAIN, wahl)
    if not e:
        return None
    d = dict(e.data or {})
    url = str(d.get("url") or "").strip().rstrip("/")
    token = str(d.get("api_key") or d.get("token") or "").strip()
    if not url or not token:
        return None
    return {"url": url, "token": token, "ssl": bool(d.get("verify_ssl", True)), "titel": e.title}


def _kopf(zugang: dict[str, Any], json: bool = True) -> dict[str, str]:
    k = {"Authorization": f"Token {zugang['token']}"}
    if json:
        k["Accept"] = "application/json"
    return k


@nochmal
async def _json(session: Any, url: str, kopf: dict[str, str], params: dict[str, Any] | None = None) -> Any:
    async with asyncio.timeout(ZEITLIMIT_S):
        async with session.get(url, headers=kopf, params=params) as antwort:
            if antwort.status in (401, 403):
                raise QuellenFehler(f"Paperless lehnt den Zugang ab ({antwort.status}) – Token prüfen.")
            if antwort.status >= 400:
                raise QuellenFehler(f"Paperless antwortet mit Fehler {antwort.status}.")
            return await antwort.json(content_type=None)


_FELDER = "id,title,created,modified,added,correspondent,document_type,tags,mime_type,original_file_name"
_AU_SUCHE = "arbeitsunfähigkeitsbescheinigung OR krankmeldung OR arbeitsunfähig OR \"au-bescheinigung\""
_AU_TITEL = re.compile(r"(?<![A-Za-zÄÖÜäöü])(AU|Krankmeldung|Arbeitsunfähig\w*)(?![a-zäöü])", re.IGNORECASE)


async def paperless_kandidaten(hass: HomeAssistant, zugang: dict[str, Any], suche: str,
                               kassen_muster: list[str]) -> list[dict[str, Any]]:
    """Dokumente mit Leistungen (Volltextsuche), Krankmeldungen und alle Dokumente der Krankenkasse."""
    session = async_get_clientsession(hass, verify_ssl=zugang["ssl"])
    kopf = _kopf(zugang)
    namen: dict[str, dict[int, str]] = {}
    for art in ("correspondents", "document_types", "tags"):
        try:
            daten = await _json(session, f"{zugang['url']}/api/{art}/", kopf, {"page_size": 1000})
        except QuellenFehler:
            if art == "correspondents":
                raise
            daten = {}
        namen[art] = {int(x["id"]): str(x.get("name") or "") for x in (daten or {}).get("results") or []}
    kassen_ids = [i for i, n in namen["correspondents"].items()
                  if any(m.lower() in n.lower() for m in kassen_muster if m)]

    def eintrag(x: dict[str, Any], grund: str) -> dict[str, Any]:
        return {
            "id": int(x["id"]), "titel": str(x.get("title") or ""), "datum": str(x.get("created") or "")[:10],
            "hinzugefuegt": str(x.get("added") or "")[:10], "geaendert": str(x.get("modified") or ""),
            "korrespondent": namen["correspondents"].get(x.get("correspondent") or -1),
            "kasse": (x.get("correspondent") in kassen_ids),
            "typ": namen["document_types"].get(x.get("document_type") or -1),
            "tags": [namen["tags"].get(t, "") for t in x.get("tags") or []],
            "mime": str(x.get("mime_type") or ""), "datei": str(x.get("original_file_name") or ""),
            "url": f"{zugang['url']}/documents/{x['id']}/details", "gruende": [grund],
        }

    async def seiten(params: dict[str, Any], grund: str) -> list[dict[str, Any]]:
        aus: list[dict[str, Any]] = []
        url: str | None = f"{zugang['url']}/api/documents/"
        p: dict[str, Any] | None = {**params, "page_size": PAPERLESS_SEITE, "fields": _FELDER}
        while url and len(aus) < PAPERLESS_MAX:
            daten = await _json(session, url, kopf, p)
            aus += [eintrag(x, grund) for x in (daten or {}).get("results") or []]
            url = (daten or {}).get("next")
            p = None
        return aus

    gefunden: dict[int, dict[str, Any]] = {}

    def merken(liste: list[dict[str, Any]]) -> None:
        for d in liste:
            if d["id"] in gefunden:
                gefunden[d["id"]]["gruende"] += d["gruende"]
            else:
                gefunden[d["id"]] = d

    if suche.strip():
        try:
            merken(await seiten({"query": suche}, "leistungen"))
        except QuellenFehler as err:
            if "Zugang" in str(err):
                raise
            _LOGGER.warning("Paperless-Suche fehlgeschlagen: %s", err)
    try:
        merken([d for d in await seiten({"query": _AU_SUCHE}, "krankmeldung")])
    except QuellenFehler as err:
        _LOGGER.debug("Paperless-Suche nach Krankmeldungen fehlgeschlagen: %s", err)
    if kassen_ids:
        merken(await seiten({"correspondent__id__in": ",".join(str(i) for i in kassen_ids)}, "kasse"))
    # Krankmeldungen ohne Text (Titel „AU …“)
    merken([d for d in await seiten({"title__icontains": "AU"}, "krankmeldung") if _AU_TITEL.search(d["titel"])])
    return sorted(gefunden.values(), key=lambda d: d["geaendert"], reverse=True)[:PAPERLESS_MAX]


async def paperless_inhalt(hass: HomeAssistant, zugang: dict[str, Any], dok_id: int) -> str:
    session = async_get_clientsession(hass, verify_ssl=zugang["ssl"])
    daten = await _json(session, f"{zugang['url']}/api/documents/{dok_id}/", _kopf(zugang))
    return str((daten or {}).get("content") or "")


@nochmal
async def paperless_pdf(hass: HomeAssistant, zugang: dict[str, Any], dok_id: int, original: bool = True
                        ) -> bytes | None:
    """Original-PDF (mit Textpositionen); bei Scans die archivierte PDF mit Texterkennung."""
    session = async_get_clientsession(hass, verify_ssl=zugang["ssl"])
    url = f"{zugang['url']}/api/documents/{dok_id}/download/" + ("?original=true" if original else "")
    async with asyncio.timeout(ZEITLIMIT_S * 2):
        async with session.get(url, headers=_kopf(zugang, json=False)) as antwort:
            if antwort.status >= 400:
                raise QuellenFehler(f"Paperless: Datei {dok_id} nicht abrufbar ({antwort.status}).")
            daten = await _ganz_lesen(antwort)
    if not daten or b"%PDF" not in daten[:1024]:
        return None
    return daten


async def paperless_senden(hass: HomeAssistant, zugang: dict[str, Any], daten: bytes, dateiname: str,
                           titel: str) -> str:
    """Datei an Paperless schicken (dort mit Texterkennung); Antwort ist die Aufgaben-Kennung."""
    import aiohttp  # noqa: PLC0415

    session = async_get_clientsession(hass, verify_ssl=zugang["ssl"])
    form = aiohttp.FormData()
    form.add_field("document", daten, filename=sicherer_name(dateiname), content_type="application/pdf")
    if titel:
        form.add_field("title", titel[:120])
    async with asyncio.timeout(ZEITLIMIT_S * 2):
        async with session.post(f"{zugang['url']}/api/documents/post_document/", headers=_kopf(zugang, json=False),
                                data=form) as antwort:
            text = await antwort.text()
            if antwort.status >= 400:
                raise QuellenFehler(f"Paperless nimmt die Datei nicht an ({antwort.status}): {text[:200]}")
    return text.strip().strip('"')


# ---------------------------------------------------------------- Synology Drive über WebDAV

def webdav_zugang(hass: HomeAssistant, wahl: str | None) -> dict[str, Any] | None:
    e = _eintrag(hass, WEBDAV_DOMAIN, wahl)
    if not e:
        return None
    d = dict(e.data or {})
    url = str(d.get("url") or "").strip().rstrip("/")
    if not url:
        return None
    return {"url": url, "user": d.get("username") or "", "pw": d.get("password") or "",
            "ssl": bool(d.get("verify_ssl", True)), "titel": e.title}


_DAV = "{DAV:}"
_PROPFIND = ('<?xml version="1.0"?><d:propfind xmlns:d="DAV:"><d:prop><d:resourcetype/><d:getetag/>'
             '<d:getlastmodified/><d:getcontentlength/></d:prop></d:propfind>')


def _propfind_lesen(xml_text: str) -> list[dict[str, Any]]:
    aus = []
    try:
        wurzel = ET.fromstring(xml_text)
    except ET.ParseError as err:
        raise QuellenFehler(f"WebDAV-Antwort nicht lesbar: {err}") from err
    for r in wurzel.findall(f"{_DAV}response"):
        href = unquote(r.findtext(f"{_DAV}href") or "")
        prop = r.find(f"{_DAV}propstat/{_DAV}prop")
        if prop is None:
            continue
        aus.append({"pfad": urlsplit(href).path if "://" in href else href,
                    "ordner": prop.find(f"{_DAV}resourcetype/{_DAV}collection") is not None,
                    "etag": (prop.findtext(f"{_DAV}getetag") or "").strip('"'),
                    "geaendert": prop.findtext(f"{_DAV}getlastmodified") or "",
                    "groesse": int(prop.findtext(f"{_DAV}getcontentlength") or 0)})
    return aus


@nochmal
async def _propfind(hass: HomeAssistant, zugang: dict[str, Any], pfad: str) -> list[dict[str, Any]] | None:
    import aiohttp  # noqa: PLC0415

    session = async_get_clientsession(hass, verify_ssl=zugang["ssl"])
    basis = urlsplit(zugang["url"])
    url = f"{basis.scheme}://{basis.netloc}{quote(pfad.rstrip('/') + '/')}"
    async with asyncio.timeout(ZEITLIMIT_S):
        async with session.request("PROPFIND", url, auth=aiohttp.BasicAuth(zugang["user"], zugang["pw"]),
                                   data=_PROPFIND, headers={"Depth": "1", "Content-Type": "application/xml"}
                                   ) as antwort:
            if antwort.status in (401, 403):
                raise QuellenFehler("WebDAV lehnt den Zugang ab – Benutzer/Passwort der WebDAV-Integration prüfen.")
            if antwort.status == 404:
                return None
            if antwort.status >= 400:
                raise QuellenFehler(f"WebDAV antwortet mit Fehler {antwort.status} für „{pfad}“.")
            return _propfind_lesen(await antwort.text())


async def webdav_liste(hass: HomeAssistant, zugang: dict[str, Any], ordner: list[str],
                       fehlend: list[str] | None = None) -> list[dict[str, Any]]:
    """PDF-Dateien unter den Ordnern (bis DRIVE_TIEFE Ebenen). Ordner, die es nicht (mehr) gibt, kommen nach
    ``fehlend`` – ein Fehler ist es erst, wenn keiner der Ordner da ist."""
    wurzel = urlsplit(zugang["url"]).path.rstrip("/")
    dateien: list[dict[str, Any]] = []
    gesehen: set[str] = set()
    weg: list[str] = []
    offen = [(("/" + o.strip().strip("/")) if o.strip() else "", 0) for o in ordner]
    while offen and len(dateien) < DRIVE_MAX_DATEIEN:
        pfad, tiefe = offen.pop(0)
        voll = pfad if wurzel and pfad.startswith(wurzel) else wurzel + pfad
        if voll in gesehen:
            continue
        gesehen.add(voll)
        eintraege = await _propfind(hass, zugang, voll)
        if eintraege is None:
            if tiefe == 0:
                weg.append(pfad)
            continue
        for e in eintraege:
            if e["pfad"].rstrip("/") == voll.rstrip("/"):
                continue
            if e["ordner"]:
                if tiefe + 1 < DRIVE_TIEFE:
                    offen.append((e["pfad"].rstrip("/"), tiefe + 1))
            elif e["pfad"].lower().endswith(".pdf") and 0 < e["groesse"] <= MAX_DATEI_BYTES:
                dateien.append(e)
    if fehlend is not None:
        fehlend.extend(weg)
    if weg and len(weg) >= len([o for o in ordner if o.strip()]):
        raise QuellenFehler(f"Ordner „{weg[0]}“ gibt es auf dem WebDAV-Server nicht."
                            + (f" (auch {len(weg) - 1} weitere nicht)" if len(weg) > 1 else ""))
    return dateien


# Wortanfang beachten: „Kochrezepte“ ist kein Ordner mit Rezepten vom Arzt
ORDNER_MUSTER = re.compile(r"\bkrankenkass|\bkrankenversicher|\bdak\b|\btk\b|\baok\b|\bbarmer|\bgesundheit|\barzt|\bärzt|"
                           r"\bmedizin|\bepa\b|\bpatientenakte|\bleistungsauskunft|\bkrankmeld|\barbeitsunf|\bau\b|"
                           r"\b(?:e-)?rezepte?\b|\bmedikament", re.IGNORECASE)
ORDNER_SUCHE_VERSION = 2
ORDNER_START = ("/home/Drive", "/home", "")


async def webdav_ordner_finden(hass: HomeAssistant, zugang: dict[str, Any], max_abfragen: int = 80) -> list[str]:
    """Ordner mit passenden Namen suchen (Synology Drive: „Meine Dateien“ liegt unter /home/Drive)."""
    wurzel = urlsplit(zugang["url"]).path.rstrip("/")
    gefunden: list[str] = []
    gesehen: set[str] = set()
    abfragen = 0
    for start in ORDNER_START:
        offen = [(wurzel + start, 0)]
        while offen and abfragen < max_abfragen:
            pfad, tiefe = offen.pop(0)
            if pfad in gesehen:
                continue
            gesehen.add(pfad)
            abfragen += 1
            try:
                eintraege = await _propfind(hass, zugang, pfad) or []
            except (TimeoutError, QuellenFehler):
                continue
            for e in eintraege:
                kind = e["pfad"].rstrip("/")
                if not e["ordner"] or kind == pfad.rstrip("/") or kind in gesehen:
                    continue
                name = kind.rsplit("/", 1)[-1]
                if name.startswith(("#", ".", "@")):
                    continue
                if ORDNER_MUSTER.search(name):
                    if not any(kind == g or kind.startswith(g + "/") for g in gefunden):
                        gefunden.append(kind[len(wurzel):] if wurzel and kind.startswith(wurzel) else kind)
                elif tiefe + 1 < 3:
                    offen.append((kind, tiefe + 1))
        if gefunden:
            break
    return gefunden[:12]


@nochmal
async def webdav_laden(hass: HomeAssistant, zugang: dict[str, Any], pfad: str) -> bytes | None:
    import aiohttp  # noqa: PLC0415

    session = async_get_clientsession(hass, verify_ssl=zugang["ssl"])
    basis = urlsplit(zugang["url"])
    url = f"{basis.scheme}://{basis.netloc}{quote(pfad)}"
    async with asyncio.timeout(ZEITLIMIT_S * 2):
        async with session.get(url, auth=aiohttp.BasicAuth(zugang["user"], zugang["pw"])) as antwort:
            if antwort.status >= 400:
                raise QuellenFehler(f"WebDAV: {pfad} nicht lesbar ({antwort.status}).")
            return await _ganz_lesen(antwort)


# ---------------------------------------------------------------- Mails (IMAP)

def imap_zugang(hass: HomeAssistant, wahl: str | None) -> dict[str, Any] | None:
    if wahl == KEIN:
        return None
    for e in hass.config_entries.async_entries(IMAP_DOMAIN):
        d = e.data
        if (wahl and e.entry_id == wahl) or not wahl:
            return {"server": d.get("server"), "port": int(d.get("port", 993)), "user": d.get("username"),
                    "pw": d.get("password"), "titel": e.title}
    return None


def _dek(x: Any) -> str:
    try:
        return str(make_header(decode_header(x or "")))
    except Exception:  # noqa: BLE001
        return str(x or "")


def _text(nachricht: Any) -> str:
    texte = []
    for teil in nachricht.walk():
        if teil.is_multipart() or teil.get_filename():
            continue
        art = teil.get_content_type()
        if art not in ("text/plain", "text/html"):
            continue
        t = (teil.get_payload(decode=True) or b"").decode(teil.get_content_charset() or "utf-8", errors="replace")
        if art == "text/html":
            t = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
            t = re.sub(r"(?is)<br\s*/?>|</p>|</tr>|</div>|</li>|</td>", "\n", t)
            t = html_mod.unescape(re.sub(r"(?s)<[^>]+>", " ", t))
        texte.append(t)
        if art == "text/plain":
            break
    return re.sub(r"[ \t]+", " ", "\n".join(texte)).strip()


def _gmail_suche(verbindung: Any, ausdruck: str) -> tuple[Any, Any]:
    """Gmail-Suche (X-GM-RAW); Umlaute gehen als UTF-8-Literal, sonst lehnt imaplib sie ab."""
    try:
        ausdruck.encode("ascii")
    except UnicodeEncodeError:
        verbindung.literal = ausdruck.encode("utf-8")
        return verbindung.uid("SEARCH", "CHARSET", "UTF-8", "X-GM-RAW")
    return verbindung.uid("SEARCH", "X-GM-RAW", '"' + ausdruck + '"')


def _oder(schluessel: list[list[str]]) -> list[str]:
    """IMAP-Suche: Schlüssel mit OR verbinden (Präfixschreibweise)."""
    if not schluessel:
        return []
    if len(schluessel) == 1:
        return list(schluessel[0])
    return ["OR", *schluessel[0], *_oder(schluessel[1:])]


def mails_holen(zugang: dict[str, Any], domains: list[str], bekannte: list[str], art: str) -> dict[str, Any]:
    """Mails lesen (blockierend, nur lesend).

    art „kommunikation“: Mails von/an die Domains der Krankenkasse; art „dokumente“: Mails mit PDF-Anhängen, deren
    Anhang oder Betreff nach Leistungsauskunft, Patientenquittung, Medikationsliste oder Krankmeldung klingt.
    Rückgabe {"uids": alle Treffer, "neu": {uid: {betreff, von, an, datum, auszug, anhaenge, pdfs, link}}}.
    """
    import imaplib  # noqa: PLC0415

    bek = set(bekannte or [])
    verbindung = imaplib.IMAP4_SSL(zugang["server"], zugang["port"], timeout=60)
    try:
        verbindung.login(zugang["user"], zugang["pw"])
        ordner = "INBOX"
        gmail = "gmail" in str(zugang["server"]).lower()
        if gmail:
            _typ, liste = verbindung.list()
            for z in liste or []:
                zs = z.decode("utf-8", errors="replace") if isinstance(z, bytes) else str(z)
                if "\\All" in zs:
                    m = re.search(r'"([^"]+)"\s*$', zs)
                    if m:
                        ordner = m.group(1)
        verbindung.select('"' + ordner + '"', readonly=True)
        if art == "kommunikation":
            if gmail:
                teile = " ".join(f"from:{d} to:{d}" for d in domains)
                _typ, daten = _gmail_suche(verbindung, "{" + teile + "}")
            else:
                schluessel = [[feld, f'"{d}"'] for d in domains for feld in ("FROM", "TO")]
                ausdruck = _oder(schluessel)
                _typ, daten = verbindung.uid("SEARCH", None, *ausdruck) if ausdruck else ("OK", [b""])
        else:
            if gmail:
                _typ, daten = _gmail_suche(
                    verbindung, "has:attachment filename:pdf {leistungsauskunft patientenquittung medikationsliste "
                    "leistungsdaten arbeitsunfähigkeitsbescheinigung krankmeldung filename:erhaltene "
                    "filename:leistungsdaten filename:medikationsliste}")
            else:
                _typ, daten = verbindung.uid("SEARCH", None, "OR", "SUBJECT", '"Leistungsauskunft"', "SUBJECT",
                                             '"Krankmeldung"')
        uids = [u.decode() for u in ((daten[0] or b"").split() if daten else [])]
        neu: dict[str, dict[str, Any]] = {}
        for uid in reversed(uids):
            if uid in bek or len(neu) >= IMAP_MAX_NEU:
                continue
            _typ, d = verbindung.uid("FETCH", uid, "(BODY.PEEK[] X-GM-MSGID)" if gmail else "(BODY.PEEK[])")
            roh = next((teil[1] for teil in d or [] if isinstance(teil, tuple) and len(teil) > 1), None)
            if roh is None:
                continue
            msgid = None
            for teil in d or []:
                kopf = teil[0] if isinstance(teil, tuple) else teil
                if isinstance(kopf, bytes):
                    m = re.search(rb"X-GM-MSGID (\d+)", kopf)
                    if m:
                        msgid = int(m.group(1))
            nachricht = email.message_from_bytes(roh)
            try:
                datum = parsedate_to_datetime(nachricht.get("Date")).astimezone().isoformat(timespec="minutes")
            except Exception:  # noqa: BLE001
                datum = ""
            anhaenge, pdfs = [], []
            for teil in nachricht.walk():
                name = teil.get_filename()
                if not name:
                    continue
                name = _dek(name)
                anhaenge.append(name)
                if name.lower().endswith(".pdf") and art == "dokumente":
                    inhalt = teil.get_payload(decode=True) or b""
                    if 0 < len(inhalt) <= MAX_DATEI_BYTES:
                        pdfs.append((name, inhalt))
            von = ", ".join(a for _n, a in getaddresses([nachricht.get("From", "")]))
            an = ", ".join(a for _n, a in getaddresses([nachricht.get("To", ""), nachricht.get("Cc", "")]))
            neu[uid] = {"uid": uid, "betreff": _dek(nachricht.get("Subject")), "von": von, "an": an, "datum": datum,
                        "auszug": _text(nachricht)[:600], "anhaenge": anhaenge, "pdfs": pdfs,
                        "link": f"https://mail.google.com/mail/u/0/#all/{msgid:x}" if msgid else None}
        return {"uids": uids, "neu": neu}
    finally:
        try:
            verbindung.logout()
        except Exception:  # noqa: BLE001
            pass
