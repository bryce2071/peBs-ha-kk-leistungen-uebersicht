"""Ablauf in Home Assistant: Dokumente holen und lesen, Personen zuordnen, auswerten, speichern, Entitäten melden."""

from __future__ import annotations

import asyncio
import copy
import datetime as dt
import logging
import os
import re
import time
import uuid
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import assistent as assi
from . import lernen as ln
from . import (
    ablageorte,
    auswertung,
    erkennen,
    hinweise,
    kalender,
    kommunikation,
    leistungsauskunft,
    medikationsliste,
    nachschlagen,
    orte,
    quellen,
    verbindung,
    wissen,
    zuzahlung,
)
from .const import (
    DRIVE_THEMEN,
    ZWISCHENSPEICHERN_JE,
    CONF_DRIVE_ORDNER,
    CONF_IMAP,
    CONF_INTERVALL,
    CONF_KASSE,
    CONF_KASSE_MUSTER,
    CONF_KI,
    CONF_KI_MAX,
    CONF_LAND,
    CONF_MAIL_DOMAINS,
    CONF_NUR_ADMINS,
    CONF_PAPERLESS,
    CONF_PAPERLESS_SUCHE,
    CONF_PERSONEN,
    CONF_RECHERCHE,
    CONF_WEBDAV,
    DOMAIN,
    HOCHLADEN_URL,
    LESER_VERSION,
    NAME,
    ORDNER,
    REPO,
    SIGNAL_NEU,
    SPEICHER_VERSION,
    STANDARD,
    START_VERZOEGERUNG_S,
    VERSION,
)
from .nach_start import async_call_later, async_track_time_interval

_LOGGER = logging.getLogger(__name__)

LEER: dict[str, Any] = {
    "dokumente": {},  # Quelle:ID → gelesenes Dokument (Fakten, keine Dokumenttexte)
    "kommunikation": {},  # Mails von/an die Kasse
    "kommunikation_eigen": {},  # eigene Einträge (z. B. Telefonat)
    "krankmeldungen": {},  # eigene Einträge
    "personen": {},  # eigene Angaben je Person (Name, HA-Person, zusammengeführt in …)
    "eingaben": {"medikamente": {}, "erkrankungen": {}, "dokument_person": {}, "dokumente_aus": []},
    "mail_uids": {"kommunikation": [], "dokumente": []},
    "drive_gefunden": {},
    "ki": {},
    "zuzahlung": {"jahre": {}, "belege": {}},  # Zuzahlungsbefreiung: Eingaben je Jahr und eigene Belege
    "antworten": {},  # ab 1.14.0: Hinweis-Kennung → Antwort (Zustand wie „Zu tun“ im peBs Assistenten)
    "lernen": {"wissen": [], "eigene": {}},  # was aus deinen Antworten gelernt wurde (lernen.py)
}
VERBUND_ZENTRALE = ("pebs_assistent", "verbund_status")
VERBUND_KARTE = "custom:pebs-kk-leistungen-karte"
ORTE_S = 15 * 60  # Fundstellen der Karten anderer peBs-Integrationen (Links unter Hinweisen) so lange merken
ANSEHEN = ("datei", "paperless", "drive")  # Dokumente aus diesen Quellen zeigt die Karte (Dienst Dokument ansehen)
_UNWICHTIG = ("irrelevant", "fehler")


def _leer() -> dict[str, Any]:
    return copy.deepcopy(LEER)


class KKLeistungen:
    """Hält Daten und Ergebnis der Integration und führt die Läufe aus."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.opt: dict[str, Any] = {**STANDARD, **(entry.data or {}), **(entry.options or {})}
        self.speicher: Store[dict[str, Any]] = Store(hass, SPEICHER_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self.daten: dict[str, Any] = _leer()
        self.ergebnis: dict[str, Any] = {}
        self.status: dict[str, Any] = {"zustand": "startet", "letzter_lauf": None, "letzter_abruf": None,
                                       "meldungen": [], "quellen": {}}
        self.ordner = hass.config.path(ORDNER)
        self._rechnen_sperre = asyncio.Lock()  # Auswerten (kurz)
        self._holen_sperre = asyncio.Lock()  # Paperless, Synology Drive, Mails (kann dauern)
        self._ordner_sperre = asyncio.Lock()  # hochgeladene Dateien
        self._abmelden: list[Any] = []
        self.lernen = ln.Lernen(hass, DOMAIN, NAME, lambda: self.daten, lambda hid, wert: self.async_hinweis_antwort(hid, wert),
                                lambda: self.async_speichern(), stufen={"art": {"pruefen": "info"}})
        self._nachholen_ab: Any = None  # Abruf nach einem Verbindungsabbruch (verbindung.py)
        self._nachgeholt = 0
        self.aenderung = 0  # ab 1.14.0: zählt Antworten auf Hinweise (die Karten laden dann neu, ohne neuen Lauf)
        self._orte: dict[str, str] = {}
        self._orte_zeit: float = 0.0

    # ------------------------------------------------------------------ Grundlagen

    def geraet_info(self) -> DeviceInfo:
        return DeviceInfo(identifiers={(DOMAIN, self.entry.entry_id)}, name=NAME, manufacturer="peBs",
                          model="Leistungen, Erkrankungen, Medikamente, Krankmeldungen", sw_version=VERSION,
                          entry_type=DeviceEntryType.SERVICE, configuration_url=REPO)

    def heute(self) -> str:
        return dt_util.now().date().isoformat()

    @property
    def land(self) -> str:
        land = str(self.opt.get(CONF_LAND) or "BW")
        return land if land in kalender.LAENDER else "BW"

    @property
    def kassen_muster(self) -> list[str]:
        return [m.strip() for m in re.split(r"[,;]", str(self.opt.get(CONF_KASSE_MUSTER) or "")) if m.strip()]

    @property
    def mail_domains(self) -> list[str]:
        return kommunikation.domains(str(self.opt.get(CONF_MAIL_DOMAINS) or ""))

    async def async_laden(self) -> None:
        gespeichert = await self.speicher.async_load() or {}
        daten = _leer()
        for k, v in gespeichert.items():
            if k in daten and isinstance(v, type(daten[k])):
                daten[k] = v
        for k, v in _leer()["eingaben"].items():
            daten["eingaben"].setdefault(k, v)
        for k, v in _leer()["mail_uids"].items():
            daten["mail_uids"].setdefault(k, v)
        for k, v in _leer()["zuzahlung"].items():
            if not isinstance(daten["zuzahlung"].get(k), dict):
                daten["zuzahlung"][k] = v
        self.daten = daten

    async def async_speichern(self) -> None:
        await self.speicher.async_save(self.daten)

    async def _zwischenspeichern(self, neu: int) -> None:
        """Lange Läufe (erstes Lesen vieler Dokumente): alle ZWISCHENSPEICHERN_JE neu gelesenen sichern – ein Neustart
        von Home Assistant mitten im Lauf verliert sonst alles bis dahin Gelesene und fängt von vorn an."""
        if neu and neu % ZWISCHENSPEICHERN_JE == 0:
            await self.async_speichern()

    async def async_start(self) -> None:
        self._abmelden.append(self.lernen.start())
        await self.hass.async_add_executor_job(quellen.ordner_liste, self.ordner)
        # Erste Auswertung im Hintergrund – der Start von Home Assistant wartet nicht darauf
        self.entry.async_create_background_task(self.hass, self.async_aktualisieren("Start", holen=False),
                                                name=f"{DOMAIN}_start")
        verzoegerung = START_VERZOEGERUNG_S if self.daten["dokumente"] else 15  # erster Start: gleich suchen
        self._abmelden.append(async_call_later(self.hass, verzoegerung, self._zeitplan))
        stunden = max(1, int(self.opt.get(CONF_INTERVALL) or 24))
        self._abmelden.append(async_track_time_interval(self.hass, self._zeitplan, dt.timedelta(hours=stunden)))

    async def async_stop(self) -> None:
        for ab in self._abmelden:
            ab()
        self._abmelden.clear()
        self._nachholen_weg()
        await self.async_speichern()

    async def _zeitplan(self, _jetzt: Any = None) -> None:
        self._nachholen_weg()
        self._nachgeholt = 0
        await self._alles_holen("Zeitplan")

    async def _alles_holen(self, grund: str) -> None:
        """Alle Quellen holen. War die NAS oder Paperless dabei nicht zu erreichen, in zehn Minuten noch einmal –
        sonst bliebe es bis zum nächsten Zeitplan beim alten Stand."""
        vorher = verbindung.ausfaelle()
        await self.async_aktualisieren(grund, holen=True)
        if verbindung.ausfaelle() == vorher or self._nachgeholt >= verbindung.NACHHOLEN_MAX:
            return
        if not self._abmelden:  # inzwischen beendet
            return
        self._nachgeholt += 1
        self._nachholen_weg()
        self._nachholen_ab = async_call_later(self.hass, verbindung.NACHHOLEN_S, self._nachholen)

    async def _nachholen(self, _jetzt: Any = None) -> None:
        self._nachholen_ab = None
        await self._alles_holen("Nachgeholt nach Verbindungsabbruch")

    def _nachholen_weg(self) -> None:
        if self._nachholen_ab:
            self._nachholen_ab()
            self._nachholen_ab = None

    # ------------------------------------------------------------------ Lauf

    async def async_aktualisieren(self, grund: str, holen: bool = True, nur_ordner: bool = False
                                  ) -> dict[str, Any]:
        """Quellen durchsuchen (holen) bzw. nur den Ordner lesen, danach auswerten.

        Das Durchsuchen der Quellen kann Minuten dauern; eigene Eingaben werten trotzdem sofort aus.
        """
        meldungen: list[str] = []
        if holen:
            if self._holen_sperre.locked():
                return {"status": "läuft", "meldungen": ["Die Quellen werden gerade durchsucht."]}
            async with self._holen_sperre:
                self.status["zustand"] = "holt"
                async_dispatcher_send(self.hass, SIGNAL_NEU)
                async with self._ordner_sperre:
                    await self._ordner(meldungen)
                for schritt in (self._paperless, self._drive, self._mails):
                    try:
                        await schritt(meldungen)
                    except Exception as err:  # noqa: BLE001 – eine Quelle soll die anderen nicht stoppen
                        _LOGGER.exception("Quelle fehlgeschlagen")
                        meldungen.append(f"{schritt.__name__.strip('_')}: {err}")
                self.status["letzter_abruf"] = dt_util.now().isoformat(timespec="seconds")
                self.status["meldungen_abruf"] = list(meldungen)
        elif nur_ordner:
            async with self._ordner_sperre:
                await self._ordner(meldungen)
            meldungen += list(self.status.get("meldungen_abruf") or [])
        else:
            meldungen = list(self.status.get("meldungen_abruf") or [])
        async with self._rechnen_sperre:
            try:
                await self._berechnen()
                if await self._ki_recherche(meldungen):
                    await self._berechnen()
            except Exception as err:  # noqa: BLE001
                _LOGGER.exception("Auswertung fehlgeschlagen")
                meldungen.append(f"Auswertung fehlgeschlagen: {err}")
                self.status.update({"zustand": "fehler", "meldungen": meldungen})
                async_dispatcher_send(self.hass, SIGNAL_NEU)
                return {"status": "fehler", "meldungen": meldungen}
            zustand = "holt" if self._holen_sperre.locked() and not holen else "ok"
            self.status.update({"zustand": zustand, "letzter_lauf": dt_util.now().isoformat(timespec="seconds"),
                                "grund": grund, "meldungen": meldungen})
            self.ergebnis["status"] = dict(self.status)
            await self.async_speichern()
            async_dispatcher_send(self.hass, SIGNAL_NEU)
            alle = (self.ergebnis.get("auswertung") or {}).get(auswertung.ALLE, {}).get("kpi", {})
            return {"status": "ok", "meldungen": meldungen, "dokumente": len(self.daten["dokumente"]),
                    "leistungen": alle.get("leistungen", 0), "personen": len(self.ergebnis.get("personen") or [])}

    # ------------------------------------------------------------------ Dokumente lesen und merken

    def _vornamen(self) -> dict[str, str]:
        aus = {}
        for p in self._personen().values():
            vorname = (p.get("name") or "").split(" ")[0]
            if len(vorname) >= 3:
                aus[vorname] = p["key"]
        return aus

    async def _dokument(self, schluessel: str, meta: dict[str, Any], pdf: bytes | None, text: str | None,
                        immer: bool = False) -> dict[str, Any]:
        try:
            ergebnis = await self.hass.async_add_executor_job(erkennen.lesen, pdf, text, meta, self.heute())
        except Exception as err:  # noqa: BLE001 – ein kaputtes Dokument soll den Lauf nicht stoppen
            _LOGGER.warning("Ein Dokument aus %s ist nicht lesbar (%s)", meta.get("quelle"), type(err).__name__)
            rec = {"key": schluessel, "stand": meta.get("stand"), "leser": LESER_VERSION, "art": "fehler",
                   "quelle": meta.get("quelle"), "titel": meta.get("titel"), "fehler": str(err)[:200]}
            self.daten["dokumente"][schluessel] = rec
            return rec
        art = ergebnis["art"]
        kasse_im_text = kommunikation.von_kasse(ergebnis.get("text_kopf") or "", self.kassen_muster)
        relevant = immer or art not in ("sonstiges", "leer") or meta.get("kasse") or kasse_im_text
        if not relevant:
            rec = {"key": schluessel, "stand": meta.get("stand"), "leser": LESER_VERSION, "art": "irrelevant",
                   "quelle": meta.get("quelle"), "titel": meta.get("titel")}
            self.daten["dokumente"][schluessel] = rec
            return rec
        kopf = {k: v for k, v in (ergebnis.get("kopf") or {}).items() if k not in ("kvnr",)}
        datum = meta.get("datum") or ""
        if datum and datum < "1990-01-01":  # Paperless nimmt manchmal das Geburtsdatum als Dokumentdatum
            datum = meta.get("hinzugefuegt") or ""
        komm = None
        # Kommunikation: Schreiben der Kasse, Leistungsauskunft, Patientenquittung – Krankmeldungen und die
        # Medikationsliste nur, wenn sie in Paperless der Kasse zugeordnet sind (sonst kommen sie vom Arzt bzw. der ePA)
        if meta.get("kasse") or (kasse_im_text and art not in ("krankmeldung", "medikationsliste")) or \
                art in ("leistungsauskunft", "patientenquittung"):
            komm = kommunikation.aus_dokument({**meta, "datum": datum, "datenstand": kopf.get("datenstand")},
                                              ergebnis.get("text_kopf") or "", self.kassen_muster, self._vornamen(),
                                              art)
        rec = {"key": schluessel, "quelle": meta.get("quelle"), "titel": meta.get("titel"), "datum": datum,
               # ab 1.26.0: Name im Text – erst selbst nachsehen, dann fragen
               "person_text": kommunikation.person_erkennen(ergebnis.get("text_kopf") or "", self._vornamen()),
               "stand": meta.get("stand"), "leser": LESER_VERSION, "art": art, "kopf": kopf,
               "zeilen": ergebnis["zeilen"], "krankmeldungen": ergebnis["krankmeldungen"],
               "statistik": erkennen.statistik_ohne_inhalt(ergebnis), "hinweise": ergebnis["hinweise"],
               "url": meta.get("url"), "kommunikation": komm,
               "meta": {k: meta.get(k) for k in ("korrespondent", "typ", "tags", "kasse", "datei", "pfad")},
               "gelesen": dt_util.now().isoformat(timespec="seconds")}
        self.daten["dokumente"][schluessel] = rec
        return rec

    def _aktuell(self, schluessel: str, stand: Any) -> bool:
        alt = self.daten["dokumente"].get(schluessel)
        return bool(alt and alt.get("stand") == stand and alt.get("leser") == LESER_VERSION)

    def _aufraeumen(self, praefix: str, gesehen: set[str]) -> None:
        for k in [k for k in self.daten["dokumente"] if k.startswith(praefix) and k not in gesehen]:
            self.daten["dokumente"].pop(k)

    async def _ordner(self, meldungen: list[str]) -> None:
        dateien = await self.hass.async_add_executor_job(quellen.ordner_liste, self.ordner)
        gesehen, neu = set(), 0
        for d in dateien:
            k = f"datei:{d['name']}"
            gesehen.add(k)
            if self._aktuell(k, d["stand"]):
                continue
            inhalt = await self.hass.async_add_executor_job(quellen.datei_lesen, d["pfad"])
            text = inhalt.decode("utf-8", errors="replace") if d["name"].lower().endswith(".txt") else None
            pdf = None if text is not None else inhalt
            meta = {"id": d["name"], "titel": d["name"], "quelle": "datei", "stand": d["stand"],
                    "datum": dt_util.now().date().isoformat(), "pfad": d["pfad"]}
            await self._dokument(k, meta, pdf, text, immer=True)
            neu += 1
        self._aufraeumen("datei:", gesehen)
        self.status["quellen"]["ordner"] = {"zustand": "ok", "dateien": len(dateien), "neu_gelesen": neu,
                                            "pfad": self.ordner}

    async def _paperless(self, meldungen: list[str]) -> None:
        zugang = quellen.paperless_zugang(self.hass, self.opt.get(CONF_PAPERLESS))
        if not zugang:
            self.status["quellen"]["paperless"] = {"zustand": "nicht eingerichtet"}
            return
        try:
            liste = await quellen.paperless_kandidaten(self.hass, zugang, self.opt.get(CONF_PAPERLESS_SUCHE) or "",
                                                       self.kassen_muster)
        except (quellen.QuellenFehler, TimeoutError, OSError) as err:
            meldungen.append(f"Paperless: {err}")
            self.status["quellen"]["paperless"] = {"zustand": "fehler", "text": str(err)}
            return
        gesehen, neu = set(), 0
        for meta in liste:
            k = f"paperless:{meta['id']}"
            gesehen.add(k)
            meta = {**meta, "quelle": "paperless", "stand": meta["geaendert"]}
            if self._aktuell(k, meta["stand"]):
                self.daten["dokumente"][k]["url"] = meta["url"]
                continue
            try:
                text = await quellen.paperless_inhalt(self.hass, zugang, meta["id"])
                pdf = None
                if (leistungsauskunft.ist_leistungsauskunft(text) or medikationsliste.ist_medikationsliste(text)) \
                        and "pdf" in (meta.get("mime") or "pdf"):
                    pdf = await quellen.paperless_pdf(self.hass, zugang, meta["id"], original=True)
            except Exception as err:  # noqa: BLE001 – nächstes Dokument versuchen
                meldungen.append(f"Paperless-Dokument {meta['id']}: {err or type(err).__name__}")
                continue
            await self._dokument(k, meta, pdf, text, immer="krankmeldung" in meta.get("gruende", []))
            neu += 1
            await self._zwischenspeichern(neu)
        self._aufraeumen("paperless:", gesehen)
        self.status["quellen"]["paperless"] = {
            "zustand": "ok", "treffer": len(liste), "neu_gelesen": neu, "name": zugang.get("titel"),
            "relevant": sum(1 for k, d in self.daten["dokumente"].items() if k.startswith("paperless:")
                            and d.get("art") not in _UNWICHTIG)}

    async def _drive(self, meldungen: list[str]) -> None:
        zugang = quellen.webdav_zugang(self.hass, self.opt.get(CONF_WEBDAV))
        if not zugang:
            self.status["quellen"]["drive"] = {"zustand": "nicht eingerichtet"}
            return
        eingetragen = [o.strip() for o in re.split(r"[,;\n]", str(self.opt.get(CONF_DRIVE_ORDNER) or ""))
                       if o.strip()]
        # Ordner zu den Themen aus peBs Ordnerstruktur (zentral), dazu die selbst eingetragenen
        zentral = await ablageorte.ordner_fuer(self.hass, DRIVE_THEMEN)
        ordner = list(dict.fromkeys([*eingetragen, *(zentral or [])]))
        automatisch = not ordner
        if automatisch:
            gemerkt = self.daten.get("drive_gefunden") or {}
            if gemerkt.get("zeit") and gemerkt.get("v") == quellen.ORDNER_SUCHE_VERSION and \
                    gemerkt["zeit"] > (dt_util.now() - dt.timedelta(days=7)).isoformat():
                ordner = list(gemerkt.get("ordner") or [])
            else:
                try:
                    ordner = await quellen.webdav_ordner_finden(self.hass, zugang)
                except Exception as err:  # noqa: BLE001 – Suche ist ein Komfort
                    meldungen.append(f"Synology Drive: Ordnersuche fehlgeschlagen ({err})")
                    ordner = list(gemerkt.get("ordner") or [])  # nicht merken – beim nächsten Abruf neu suchen
                else:
                    self.daten["drive_gefunden"] = {"zeit": dt_util.now().isoformat(timespec="seconds"),
                                                    "ordner": ordner, "v": quellen.ORDNER_SUCHE_VERSION}
            if not ordner:
                self.status["quellen"]["drive"] = {"zustand": "keine passenden Ordner gefunden",
                                                   "name": zugang.get("titel"), "ordnerstruktur": zentral is not None}
                return
        fehlend: list[str] = []
        try:
            dateien = await quellen.webdav_liste(self.hass, zugang, ordner, fehlend)
        except (quellen.QuellenFehler, TimeoutError, OSError) as err:
            meldungen.append(f"Synology Drive: {err}")
            self.status["quellen"]["drive"] = {"zustand": "fehler", "text": str(err)}
            return
        for o in fehlend:
            meldungen.append(f"Synology Drive: Ordner „{o}“ gibt es nicht (mehr)"
                             + (" – in den Einstellungen austragen." if o in eingetragen else "."))
        gesehen, neu = set(), 0
        for d in dateien:
            k = f"drive:{d['pfad']}"
            gesehen.add(k)
            stand = d.get("etag") or d.get("geaendert")
            if self._aktuell(k, stand):
                continue
            try:
                pdf = await quellen.webdav_laden(self.hass, zugang, d["pfad"])
            except Exception as err:  # noqa: BLE001 – nächste Datei versuchen
                meldungen.append(f"Synology Drive: eine Datei nicht abrufbar ({err or type(err).__name__})")
                continue
            if pdf is None:
                continue
            datum = _datum_aus_http(d.get("geaendert"))
            meta = {"id": d["pfad"], "titel": d["pfad"].rsplit("/", 1)[-1], "quelle": "drive", "stand": stand,
                    "datum": datum, "pfad": d["pfad"]}
            await self._dokument(k, meta, pdf, None)
            neu += 1
            await self._zwischenspeichern(neu)
        self._aufraeumen("drive:", gesehen)
        self.status["quellen"]["drive"] = {"zustand": "ok", "dateien": len(dateien), "neu_gelesen": neu,
                                           "name": zugang.get("titel"), "ordner": ordner, "automatisch": automatisch,
                                           "zentral": zentral or [], "ordnerstruktur": zentral is not None,
                                           "fehlend": fehlend}

    async def _mails(self, meldungen: list[str]) -> None:
        zugang = quellen.imap_zugang(self.hass, self.opt.get(CONF_IMAP))
        if not zugang:
            self.status["quellen"]["mail"] = {"zustand": "nicht eingerichtet"}
            return
        domains = self.mail_domains
        st: dict[str, Any] = {"zustand": "ok", "name": zugang.get("titel")}
        for art in ("kommunikation", "dokumente"):
            if art == "kommunikation" and not domains:
                continue
            bekannte = self.daten["mail_uids"][art]
            if art == "dokumente":  # Anhänge, die mit einer älteren Leser-Version gelesen wurden, neu holen
                veraltet = {k.split(":")[1] for k, d in self.daten["dokumente"].items()
                            if k.startswith("mail:") and d.get("leser") != LESER_VERSION}
                bekannte = [u for u in bekannte if u not in veraltet]
            try:
                erg = await self.hass.async_add_executor_job(quellen.mails_holen, zugang, domains, bekannte, art)
            except Exception as err:  # noqa: BLE001 – IMAP wirft viele Fehlerarten
                meldungen.append(f"Mails ({art}): {err}")
                st.update({"zustand": "fehler", "text": str(err)})
                st[art] = {"fehler": str(err)[:200]}
                continue
            for uid, m in erg["neu"].items():
                if art == "kommunikation":
                    eintrag = kommunikation.aus_mail(m, domains, self._vornamen())
                    self.daten["kommunikation"][eintrag["id"]] = eintrag
                else:
                    for name, inhalt in m.get("pdfs") or []:
                        meta = {"id": f"{uid}:{name}", "titel": name, "quelle": "mail", "stand": uid,
                                "datum": (m.get("datum") or "")[:10], "url": m.get("link")}
                        await self._dokument(f"mail:{uid}:{name}", meta, inhalt, None)
            bekannt = set(self.daten["mail_uids"][art]) | set(erg["neu"])
            self.daten["mail_uids"][art] = sorted(bekannt, key=lambda u: int(u) if str(u).isdigit() else 0)[-4000:]
            st[art] = {"treffer": len(erg["uids"]), "neu": len(erg["neu"])}
        self.status["quellen"]["mail"] = st

    # ------------------------------------------------------------------ Personen

    def _aufloesen(self, p: str) -> str:
        gesehen = set()
        while p and p not in gesehen:
            gesehen.add(p)
            ziel = (self.daten["personen"].get(p) or {}).get("ziel")
            if not ziel:
                break
            p = ziel
        return p

    def _personen(self) -> dict[str, dict[str, Any]]:
        """Erkannte (aus Dokumenten) und selbst angelegte Personen; zusammengeführte zeigen auf ihr Ziel."""
        aus: dict[str, dict[str, Any]] = {}
        for d in self.daten["dokumente"].values():
            kopf = d.get("kopf") or {}
            p = kopf.get("person")
            if not p:
                continue
            e = aus.setdefault(p, {"key": p, "name": "", "kvnr_maske": "", "dokumente": 0, "erkannt": True})
            e["dokumente"] += 1
            if kopf.get("name") and (not e["name"] or d.get("art") == "leistungsauskunft"):
                e["name"] = kopf["name"]
            if kopf.get("kvnr_maske"):
                e["kvnr_maske"] = kopf["kvnr_maske"]
        for p, eigen in self.daten["personen"].items():
            e = aus.setdefault(p, {"key": p, "name": "", "kvnr_maske": "", "dokumente": 0, "erkannt": False})
            for f in ("name", "person_entity", "kasse", "notiz", "farbe"):
                if eigen.get(f):
                    e[f] = eigen[f]
            if eigen.get("ziel"):
                e["ziel"] = eigen["ziel"]
            e["manuell"] = bool(eigen.get("manuell"))
        nr = 1
        for e in aus.values():
            if not e["name"]:
                e["name"] = f"Person {nr}"
                nr += 1
            if not e.get("person_entity"):
                e["person_entity_vorschlag"] = self._ha_person(e["name"])
        return aus

    def _ha_person(self, name: str) -> str | None:
        vorname = (name or "").split(" ")[0].lower()
        if len(vorname) < 3:
            return None
        kandidaten = list(self.opt.get(CONF_PERSONEN) or []) or self.hass.states.async_entity_ids("person")
        for pid in kandidaten:
            z = self.hass.states.get(pid)
            anzeige = str((z.attributes.get("friendly_name") if z else "") or pid.split(".")[-1]).lower()
            if anzeige.split(" ")[0] == vorname or pid.split(".")[-1].lower() == vorname:
                return pid
        return None

    def _person_fuer(self, schluessel: str, d: dict[str, Any], personen: dict[str, dict[str, Any]]) -> str:
        p = self.daten["eingaben"]["dokument_person"].get(schluessel) or (d.get("kopf") or {}).get("person") or ""
        if not p:
            text = f"{d.get('titel') or ''} {(d.get('kommunikation') or {}).get('betreff') or ''}"
            p = kommunikation.person_erkennen(text, {(e.get("name") or "").split(" ")[0]: k for k, e in
                                                     personen.items() if not e.get("ziel")})
        if not p:
            p = d.get("person_text") or (d.get("kommunikation") or {}).get("person") or ""
        if not p:
            aktive = [k for k, e in personen.items() if not e.get("ziel")]
            if len(aktive) == 1:
                p = aktive[0]
        return self._aufloesen(p)

    # ------------------------------------------------------------------ Auswerten

    async def _berechnen(self) -> None:
        personen = self._personen()
        aus_dok = set(self.daten["eingaben"].get("dokumente_aus") or [])
        zeilen: list[dict[str, Any]] = []
        km: list[dict[str, Any]] = []
        komm: list[dict[str, Any]] = []
        stand_la: dict[str, str] = {}
        stand_sonst: dict[str, str] = {}
        summen: list[dict[str, Any]] = []
        dokumente_liste = []
        for k, d in self.daten["dokumente"].items():
            if d.get("art") in _UNWICHTIG:
                continue
            p = self._person_fuer(k, d, personen)
            stand = (d.get("kopf") or {}).get("datenstand") or d.get("datum") or ""
            zr = ((d.get("kopf") or {}).get("zeitraum") or {}) if d.get("art") == "leistungsauskunft" else {}
            aus = k in aus_dok
            dokumente_liste.append({
                "key": k, "titel": d.get("titel"), "quelle": d.get("quelle"), "art": d.get("art"),
                "art_name": erkennen.ARTEN.get(d.get("art"), d.get("art")), "person": p, "datum": d.get("datum"),
                "datenstand": (d.get("kopf") or {}).get("datenstand"), "zeitraum": (d.get("kopf") or {}).get("zeitraum"),
                "zeilen": len(d.get("zeilen") or []), "krankmeldungen": len(d.get("krankmeldungen") or []),
                "bereiche": (d.get("statistik") or {}).get("bereiche") or {}, "weg": (d.get("statistik") or {}).get("weg"),
                "unsicher": (d.get("statistik") or {}).get("unsicher") or 0, "hinweise": d.get("hinweise") or [],
                "url": d.get("url"), "ausgeblendet": aus, "gelesen": d.get("gelesen"),
                "manuell_zugeordnet": k in self.daten["eingaben"]["dokument_person"],
                # ab 1.14.0: zum Ansehen in der Karte (/api/pebs_kk_leistungen/dokument/<ansicht>)
                "ansicht": dok_kennung(k) if d.get("quelle") in ANSEHEN else ""})
            if aus:
                continue
            for z in d.get("zeilen") or []:
                zeilen.append({**z, "person": p, "dok": k, "dok_stand": stand, "dok_von": zr.get("von"),
                               "dok_bis": zr.get("bis")})
            for i, kmel in enumerate(d.get("krankmeldungen") or []):
                km.append({**kmel, "person": p, "id": f"{k}#{i}", "dok": k, "url": d.get("url"),
                           "titel": d.get("titel"), "quelle": d.get("quelle")})
            if d.get("kommunikation"):
                komm.append({**d["kommunikation"], "person": d["kommunikation"].get("person") or p, "dok": k})
            if p and stand:
                ziel = stand_la if d.get("art") == "leistungsauskunft" else stand_sonst
                ziel[p] = max(ziel.get(p, ""), stand)
            if d.get("art") == "patientenquittung":
                summen.append({"person": p, "dok": k, "summen": (d.get("kopf") or {}).get("summen") or {},
                               "zeitraum": (d.get("kopf") or {}).get("zeitraum")})
        aktive_keys = [k for k, e in personen.items() if not e.get("ziel")]
        einzige = aktive_keys[0] if len(aktive_keys) == 1 else ""
        for k, kmel in self.daten["krankmeldungen"].items():
            km.append({**kmel, "id": k, "person": self._aufloesen(kmel.get("person") or "") or einzige,
                       "manuell": True})
        for c in self.daten["kommunikation"].values():
            komm.append({**c, "person": self._aufloesen(c.get("person") or "")})
        for k, c in self.daten["kommunikation_eigen"].items():
            komm.append({**c, "id": k, "person": self._aufloesen(c.get("person") or ""), "eigen": True,
                         "quelle": "eigen"})
        komm.sort(key=lambda c: c.get("zeit") or c.get("datum") or "", reverse=True)
        datenstaende = {p: stand_la.get(p) or stand_sonst.get(p) for p in set(stand_la) | set(stand_sonst)}
        eingaben = copy.deepcopy(self.daten["eingaben"])
        medis: dict[str, dict[str, Any]] = {}
        zuordnung: dict[str, str] = {}
        for k, v in self.daten["ki"].items():  # Ergebnisse der Recherche (Wikipedia oder KI-Aufgabe)
            if v.get("wirkstoff") and wissen.wirkstoff_finden(v["wirkstoff"]):
                zuordnung[k] = v["wirkstoff"]  # Handelsname → bekannter Wirkstoff: dessen Angaben gelten
            if v.get("anwendung"):
                medis[k] = {"anwendung": v["anwendung"], "gruppe_name": v.get("gruppe") or None,
                            "quelle": v.get("quelle") or nachschlagen.QUELLE_KI, "url": v.get("url") or ""}
        for k, v in (eingaben.get("medikamente") or {}).items():
            medis[k] = {**medis.get(k, {}), **v}
            if v.get("anwendung"):
                medis[k].pop("quelle", None)
                medis[k].pop("url", None)
        eingaben["medikamente"] = medis
        eingaben["zuordnung"] = zuordnung
        aktive = {k: v for k, v in personen.items() if not v.get("ziel")}
        ausw = await self.hass.async_add_executor_job(auswertung.auswerten, zeilen, km, komm, aktive, datenstaende,
                                                      summen, eingaben, self.heute(), self.land)
        zz = await self.hass.async_add_executor_job(zuzahlung.auswerten, ausw["zeilen"],
                                                    copy.deepcopy(self.daten["zuzahlung"]), self.heute())
        alle = ausw["personen"].get(auswertung.ALLE)
        if alle is not None and zz["hinweise"]:  # Hinweise zur Belastungsgrenze gelten für den ganzen Haushalt
            alle["hinweise"] = [h for h in alle.get("hinweise") or [] if h.get("quelle") != "zuzahlung"] + zz["hinweise"]
        orte_gefunden = await self._orte_holen()
        self.ergebnis = {**self._karten_daten(ausw, personen, komm, dokumente_liste), "zuzahlung": zz}
        self.ergebnis["einstellungen"]["orte"] = orte_gefunden
        self._hinweise_fertig(dokumente_liste)

    # ------------------------------------------------------------------ Hinweise abhaken (ab 1.14.0)

    def _hinweise_fertig(self, dokumente: list[dict[str, Any]]) -> None:
        """Details (Dokumente, Buchungen, Zahlungen) und Antworten an alle Hinweise des neuen Ergebnisses hängen."""
        kasse = (self.kassen_muster or [""])[0]
        heute = self.heute()
        for person, a in (self.ergebnis.get("auswertung") or {}).items():
            if isinstance(a, dict):
                hinweise.ergaenzen(a.get("hinweise") or [], person, dokumente, kasse, heute)
        hinweise.ergaenzen((self.ergebnis.get("zuzahlung") or {}).get("hinweise") or [], auswertung.ALLE, dokumente,
                           kasse, heute)
        self._antworten_anwenden()
        self.ergebnis["aenderung"] = self.aenderung

    def _antworten_anwenden(self) -> None:
        heute = self.heute()
        self.ergebnis["hinweise_offen"] = hinweise.anwenden(self.ergebnis, self.daten["antworten"], heute)
        hinweise.aufraeumen(self.daten["antworten"], heute)
        self.lernen.anwenden(hinweise.alle_hinweise(self.ergebnis))

    async def _orte_holen(self) -> dict[str, str]:
        if not self._orte_zeit or time.monotonic() - self._orte_zeit >= ORTE_S:
            self._orte = await orte.finden(self.hass)
            self._orte_zeit = time.monotonic()
        return dict(self._orte)

    async def _antworten_uebernehmen(self) -> None:
        """Antworten übernehmen, ohne neu auszuwerten: Sie ändern nur, ob ein Hinweis offen ist – danach speichern und
        die Karten benachrichtigen (sie laden neu, weil ``aenderung`` mitkommt)."""
        async with self._rechnen_sperre:  # läuft gerade eine Auswertung, erst danach (sie las die alten Antworten)
            if self.ergebnis.get("auswertung"):
                self._antworten_anwenden()
            self.aenderung += 1
            self.ergebnis["aenderung"] = self.aenderung
        await self.async_speichern()
        async_dispatcher_send(self.hass, SIGNAL_NEU)

    def _zeit(self) -> str:
        return dt_util.now().isoformat(timespec="seconds")

    async def assistent_offen(self, mit_verworfen: bool = False) -> dict[str, Any]:
        """Für „Zu entscheiden“ im peBs Assistenten (ab 1.21.0): die Hinweise als Gruppe, jede Kennung einmal."""
        alle = hinweise.alle_hinweise(self.ergebnis or {})
        buchungen: dict[str, list[dict[str, Any]]] = {}
        for h in alle:  # ab 1.26.0: Buchungen zum Hinweis aus peBs Kontoauszüge
            f = (h.get("buchungen") or {}).get("filter")
            if not f or not (h.get("antwort") or {}).get("offen", True) or \
                    not self.hass.services.has_service("pebs_kontoauszuege", "buchungen"):
                continue
            try:
                r = await self.hass.services.async_call("pebs_kontoauszuege", "buchungen", {**f, "pro_seite": 12},
                                                        blocking=True, return_response=True)
                buchungen[str(h["id"])] = list((r or {}).get("buchungen") or [])
            except Exception as err:  # noqa: BLE001 – Buchungen sind Zusatz, die Frage kommt trotzdem
                _LOGGER.debug("Buchungen zu %s nicht erreichbar: %s", h.get("id"), err)
        gruppen = [*assi.gruppen(alle, self.heute(), mit_verworfen, (self.ergebnis or {}).get("dokumente"), buchungen),
                   assi.person_gruppe((self.ergebnis or {}).get("dokumente"), (self.ergebnis or {}).get("personen"),
                                      self.heute())]
        return {"ok": True, "name": NAME, "gruppen": self.lernen.gruppen(gruppen, alle)}

    async def async_assistent_entscheiden(self, gruppe: str, eid: str, aktion: str,
                                          werte: dict[str, Any] | None) -> dict[str, Any]:
        """Antwort aus „Zu entscheiden“ (ab 1.21.0) – derselbe Weg wie die Karte (``async_hinweis_antwort``)."""
        if gruppe == ln.GRUPPE:  # „Was bedeutet deine Antwort …?“ (lernen.py)
            return await self.lernen.entscheiden(eid, aktion)
        if gruppe == assi.GRUPPE_PERSON:  # ab 1.22.0: „Für wen ist das Dokument?“
            dok = assi.dokument_zu_kennung((self.ergebnis or {}).get("dokumente"), eid)
            if dok is None:
                return {"ok": False, "fehler": "Dieses Dokument gibt es nicht mehr."}
            if aktion == "nicht_auswerten":
                await self.async_dokument_aus(dok["key"], True)
                return {"ok": True, "text": "Wird nicht ausgewertet – rückgängig im Reiter „Dokumente“."}
            person = str((werte or {}).get("person") or "").strip()
            if aktion != "zuordnen" or not any(p.get("key") == person for p in (self.ergebnis or {}).get("personen") or []):
                return {"ok": False, "fehler": "Bitte eine Person wählen."}
            await self.async_dokument_person(dok["key"], person)
            return {"ok": True, "text": "Zugeordnet."}
        if gruppe != assi.GRUPPE_HINWEISE:
            return {"ok": False, "fehler": f"Unbekannter Bereich „{gruppe}“."}
        if aktion == "einnahmen" and (jahr := assi.einnahmen_jahr(eid)):  # ab 1.26.0
            try:
                betrag = float(str((werte or {}).get("einnahmen") or "").replace(",", "."))
            except ValueError:
                betrag = 0
            if betrag <= 0:
                return {"ok": False, "fehler": "Bitte die Bruttoeinnahmen als Zahl eintragen."}
            r = await self.async_zuzahlung_jahr({"jahr": jahr, "einnahmen": [{"name": "Haushalt", "betrag": betrag}]})
            grenze = r.get("grenze")
            return {"ok": True, "text": f"Eingetragen. Belastungsgrenze {jahr}: {grenze} €." if grenze else "Eingetragen."}
        try:
            a = assi.hinweis_antwort(aktion, werte)
        except ValueError as err:
            return {"ok": False, "fehler": str(err)}
        r = await self.async_hinweis_antwort(eid, a["antwort"], a["spaeter"])
        if not r.get("ok", True):
            return {"ok": False, "fehler": r.get("fehler") or "Nicht gespeichert."}
        return {"ok": True, "text": r.get("text") or "Gespeichert."}

    @ln.lernend
    async def async_hinweis_antwort(self, hid: str, status: str, spaeter: str | None = None) -> dict[str, Any]:
        """Dienst ``hinweis_antwort``: Zustand eines Hinweises setzen (wie „Zu tun“ im peBs Assistenten); „offen“
        nimmt die Antwort zurück. Antwort {ok, id, status, spaeter, text, vorher} – vorher für „Rückgängig“."""
        hid = str(hid or "").strip()
        h = hinweise.finden(self.ergebnis, hid)
        if h is None:
            return {"ok": False, "fehler": "Diesen Hinweis gibt es nicht mehr – die Karte lädt neu."}
        heute = self.heute()
        alt = copy.deepcopy(self.daten["antworten"].get(hid))
        try:
            neu = hinweise.antwort_neu(status, spaeter, heute, self._zeit())
        except ValueError as err:
            return {"ok": False, "fehler": str(err)}
        if neu is None:
            self.daten["antworten"].pop(hid, None)
        else:
            self.daten["antworten"][hid] = {**neu, "gesehen": heute}
        await self._antworten_uebernehmen()
        self._verbund_melden_spaeter(hid, alt)
        st = hinweise.stand(self.daten["antworten"].get(hid), heute)
        vor = hinweise.stand(alt, heute)
        text = (f"Zurückgestellt – kommt am {st['spaeter'][8:10]}.{st['spaeter'][5:7]}.{st['spaeter'][:4]} wieder."
                if st["status"] == "spaeter" else
                f"Abgeschlossen: „{hinweise.STATUS_TEXT[st['status']]}“." if st["zu"] else
                f"Zustand: „{hinweise.STATUS_TEXT[st['status']]}“.")
        return {"ok": True, "id": hid, "status": st["status"], "spaeter": st.get("spaeter", ""), "text": text,
                "vorher": {"status": vor["status"], "spaeter": vor.get("spaeter", "")}}

    async def async_eintrag_erledigt(self, ziel: str, auftrag: str = "", grund: str = "", antwort: str = "",
                                     rueckgaengig: bool = False, ziele: list[str] | None = None) -> dict[str, Any]:
        """Für den peBs Assistenten (Dienst ``eintrag_erledigt``, ab 1.14.0): Claude hakt einen Hinweis ab, weil du in
        der Rückfrage („Claude fragen“) gesagt hast, dass es für dich erledigt ist. rueckgaengig: die damals abgehakten
        (ziele) wieder öffnen – nur, solange sie noch so stehen, wie Claude sie abgehakt hat.
        Antwort {ok, text, ziele}."""
        if not str(ziel or "").startswith("hinweis:"):
            return {"ok": False, "text": f"Diesen Eintrag gibt es in {NAME} nicht zum Abhaken.", "ziele": []}
        hid = ziel.split(":", 1)[1]
        heute = self.heute()
        antworten = self.daten["antworten"]
        h = hinweise.finden(self.ergebnis, hid)
        titel = (h or {}).get("titel") or "Hinweis"
        if rueckgaengig:
            ids = [z.split(":", 1)[1] for z in (ziele or [ziel]) if str(z).startswith("hinweis:")]
            offen = [i for i in ids if (antworten.get(i) or {}).get("von") == "claude"
                     and (not auftrag or antworten[i].get("auftrag") == auftrag)]
            if not offen:
                return {"ok": False, "ziele": [], "text": f"„{titel}“ wurde inzwischen von Hand geändert – nichts "
                                                          "zurückgenommen."}
            alt = {i: copy.deepcopy(antworten.get(i)) for i in offen}
            for i in offen:
                antworten.pop(i, None)
            await self._antworten_uebernehmen()
            for i in offen:
                self._verbund_melden_spaeter(i, alt[i])
            return {"ok": True, "ziele": [f"hinweis:{i}" for i in offen],
                    "text": f"Hinweis „{titel}“ steht wieder offen."}
        if h is None:
            return {"ok": False, "ziele": [], "text": "Den Hinweis gibt es nicht mehr (etwa nach einer neuen "
                                                      "Leistungsauskunft)."}
        st = hinweise.stand(antworten.get(hid), heute)
        if st["zu"]:
            return {"ok": True, "ziele": [],
                    "text": f"Hinweis „{titel}“ war schon „{hinweise.STATUS_TEXT[st['status']]}“."}
        alt = copy.deepcopy(antworten.get(hid))
        notiz = (f"Von Claude abgehakt – deine Antwort: {grund}" if grund else "Von Claude abgehakt")[:300]
        antworten[hid] = {"status": "erledigt", "zeit": self._zeit(), "von": "claude", "auftrag": str(auftrag)[:40],
                          "notiz": notiz, "gesehen": heute}
        await self._antworten_uebernehmen()
        self._verbund_melden_spaeter(hid, alt)
        return {"ok": True, "ziele": [ziel], "text": f"Hinweis „{titel}“ als erledigt markiert."}

    def _verbund_melden_spaeter(self, hid: str, alt: dict[str, Any] | None) -> None:
        """Hat sich der Stand für den peBs-Verbund geändert (offen, erledigt, ignoriert, später), im Hintergrund an die
        Zentrale melden – die schließt Claude-Fragen und Aufgaben, die aus dem Hinweis entstanden sind."""
        heute = self.heute()
        jetzt = hinweise.verbund_status(self.daten["antworten"].get(hid), heute)
        if jetzt == hinweise.verbund_status(alt, heute):
            return
        domain, dienst = VERBUND_ZENTRALE
        if not self.hass.services.has_service(domain, dienst):
            return
        self.hass.async_create_task(self._verbund_melden(hid, jetzt))

    async def _verbund_melden(self, hid: str, stand: str) -> None:
        """Gesundheitsdaten bleiben hier: an die Zentrale gehen nur eine Prüfsumme als Kennung, ein neutraler Titel und
        der Schlüssel aus „Weitergeben“ (selbst eine Prüfsumme) – keine Bezüge."""
        domain, dienst = VERBUND_ZENTRALE
        try:
            await self.hass.services.async_call(domain, dienst, {
                "herkunft": DOMAIN, "id": hinweise.zentrale_id(hid), "status": stand, "titel": hinweise.ZENTRALE_TITEL,
                "schluessel": wg_schluessel(NAME, f"hinweis:{hid}"), "bezuege": []}, blocking=True)
        except Exception as err:  # noqa: BLE001 – die Zentrale darf hier nichts kaputt machen
            _LOGGER.debug("peBs-Verbund: Melden an die Zentrale fehlgeschlagen: %s", err)

    def verbund_dokumente(self, bezuege: list[str]) -> dict[str, Any]:
        """Ab 1.15.0 für „Verarbeitet und weitergeleitet an“ im peBs Assistenten: ob und als was ein Dokument hier
        geführt wird – nur Bereich und Art, keine Gesundheitsdaten, keine Person."""
        aus = set(self.daten["eingaben"].get("dokumente_aus") or [])
        treffer = []
        for b in dict.fromkeys(bezuege):
            d = self.daten["dokumente"].get(b) if b.startswith("paperless:") else None
            if not d or d.get("art") in _UNWICHTIG:
                continue
            krank = d.get("art") == "krankmeldung"
            art = erkennen.ARTEN.get(d.get("art"), "Dokument")
            treffer.append({"art": "dokument", "id": b, "titel": "Krankmeldungen" if krank else f"Dokumente · {art}",
                            "text": "ausgeblendet – zählt nicht" if b in aus else "", "bezug": b,
                            "link": {"karte": VERBUND_KARTE,
                                     "parameter": {"pebs_kk": "krankmeldungen" if krank else "dokumente"}}})
        return {"ok": True, "name": NAME, "karte": VERBUND_KARTE, "treffer": treffer}

    async def async_verbund_korrektur(self, d: dict[str, Any]) -> dict[str, Any]:
        """Dienst ``verbund_korrektur`` (Vertrag in docs/verbund.md des peBs Assistenten): stand, weg (zählt hier
        nicht), zurueck – für genau ein Paperless-Dokument (ab 1.16.0)."""
        dk = f"paperless:{d['paperless_id']}" if d.get("paperless_id") else ""
        weg = dk in (self.daten["eingaben"].get("dokumente_aus") or [])
        da = bool(dk) and (weg or bool(self.verbund_dokumente([dk])["treffer"]))
        aktion = d.get("aktion") or "stand"
        if aktion == "stand":
            return {"ok": True, "name": NAME, "annehmen": "", "posten": [{
                "id": dk, "titel": "Krankenkassen-Dokument", "weg": weg, "text": "zählt nicht mit" if weg else "",
                "weg_text": "Gehört nicht zur Krankenkasse"}] if da else []}
        if not da:
            return {"ok": False, "fehler": "Dieses Dokument kennt die Krankenkassen-Übersicht nicht."}
        if aktion not in ("weg", "zurueck"):
            return {"ok": False, "fehler": f"Unbekannte Aktion „{aktion}“."}
        await self.async_dokument_aus(dk, aktion == "weg")
        return {"ok": True, "text": "Zählt in der Krankenkassen-Übersicht nicht mehr." if aktion == "weg" else
                "Zählt in der Krankenkassen-Übersicht wieder."}

    async def async_dokument(self, kennung: str) -> tuple[bytes, str, str] | None:
        """Inhalt eines Dokuments zum Ansehen in der Karte (ab 1.14.0) – nur Dokumente, die die Integration kennt;
        aus Paperless und Synology Drive über deren Integrationen geholt. Antwort (Daten, Inhaltstyp, Name)."""
        key = next((k for k, d in self.daten["dokumente"].items() if d.get("art") not in _UNWICHTIG
                    and d.get("quelle") in ANSEHEN and dok_kennung(k) == kennung), None)
        if not key:
            return None
        d = self.daten["dokumente"][key]
        daten: bytes | None = None
        if key.startswith("datei:"):
            pfad = self.datei_pfad(key[6:])
            if pfad and await self.hass.async_add_executor_job(os.path.isfile, pfad):
                daten = await self.hass.async_add_executor_job(quellen.datei_lesen, pfad)
        elif key.startswith("paperless:"):
            zugang = quellen.paperless_zugang(self.hass, self.opt.get(CONF_PAPERLESS))
            if zugang:
                nr = int(key.split(":", 1)[1])
                daten = await quellen.paperless_pdf(self.hass, zugang, nr) or \
                    await quellen.paperless_pdf(self.hass, zugang, nr, original=False)
        elif key.startswith("drive:"):
            zugang = quellen.webdav_zugang(self.hass, self.opt.get(CONF_WEBDAV))
            if zugang:
                daten = await quellen.webdav_laden(self.hass, zugang, key[6:])
        if not daten:
            return None
        name = os.path.basename(str((d.get("meta") or {}).get("pfad") or d.get("titel") or key.split(":")[-1]))
        return daten, inhaltstyp(daten, name), name

    def _karten_daten(self, ausw: dict[str, Any], personen: dict[str, dict[str, Any]], komm: list[dict[str, Any]],
                      dokumente: list[dict[str, Any]]) -> dict[str, Any]:
        ha_personen = []
        for pid in self.hass.states.async_entity_ids("person"):
            z = self.hass.states.get(pid)
            ha_personen.append({"id": pid, "name": (z.attributes.get("friendly_name") if z else None) or pid})
        jetzt = dt_util.now().isoformat(timespec="seconds")
        personen_liste = []
        for p in personen.values():
            ap = (ausw["personen"].get(p["key"]) or {}).get("kpi") or {}
            personen_liste.append({**p, "leistungen": ap.get("leistungen", 0), "datenstand": ap.get("datenstand")})
        personen_liste.sort(key=lambda p: (bool(p.get("ziel")), -(p.get("leistungen") or 0), p["name"]))
        return {
            "version": VERSION, "stand": jetzt, "heute": self.heute(), "kasse": self.opt.get(CONF_KASSE),
            "personen": personen_liste, "ha_personen": ha_personen,
            "zeilen": [_kompakt(z) for z in ausw["zeilen"]], "erbringer": ausw["erbringer"], "icd": ausw["icd"],
            "auswertung": ausw["personen"], "kommunikation": komm[:3000],
            "dokumente": sorted(dokumente, key=lambda d: (d.get("datenstand") or d.get("datum") or ""), reverse=True),
            "einstellungen": {"nur_admins": bool(self.opt.get(CONF_NUR_ADMINS)), "ordner": self.ordner,
                              "hochladen_url": HOCHLADEN_URL, "land": self.land,
                              "land_name": kalender.LAENDER.get(self.land), "recherche": self._recherche_art(),
                              "paperless": bool(quellen.paperless_zugang(self.hass, self.opt.get(CONF_PAPERLESS)))},
            "wissen": {"bereiche": wissen.BEREICHE, "gruende": kommunikation.GRUND_NAMEN,
                       "gruende_icons": kommunikation.GRUND_ICONS, "kanaele": kommunikation.KANAELE,
                       "richtungen": kommunikation.RICHTUNGEN, "sicherheit": wissen.SICHERHEIT, "seite": wissen.SEITE,
                       "hinweis": wissen.HINWEIS_ALLGEMEIN, "quellen": {k: wissen.quelle(k) for k in wissen.Q},
                       "laender": kalender.LAENDER, "stand": wissen.STAND_WISSEN},
            "status": dict(self.status),
        }

    def _recherche_art(self) -> str:
        """„ki“ (gewählte KI-Aufgabe), „wikipedia“ oder "" (aus). Ältere Einstellungen: KI-Aufgabe gewählt = an."""
        an = self.opt.get(CONF_RECHERCHE)
        if an is None:
            an = bool(self.opt.get(CONF_KI))
        if not an or not int(self.opt.get(CONF_KI_MAX) or 0):
            return ""
        entity = self.opt.get(CONF_KI)
        if entity and self.hass.states.get(entity) is not None and self.hass.services.has_service(
                "ai_task", "generate_data"):
            return nachschlagen.QUELLE_KI
        return nachschlagen.QUELLE_WIKIPEDIA

    async def _abrufen(self, url: str) -> tuple[int, Any]:
        """Eine Seite als JSON holen (für Wikipedia; mit Kennung der Integration, wie Wikimedia es verlangt)."""
        import aiohttp  # noqa: PLC0415

        session = async_get_clientsession(self.hass)
        kopf = {"User-Agent": f"peBs-Krankenkassenleistungen/{VERSION} (+{REPO})", "Accept": "application/json"}
        async with session.get(url, headers=kopf, timeout=aiohttp.ClientTimeout(total=15)) as antwort:
            if antwort.status != 200:
                return antwort.status, None
            return 200, await antwort.json(content_type=None)

    async def _ki_recherche(self, meldungen: list[str]) -> bool:
        """Optional: unbekannte Arzneimittel nachschlagen – bei Wikipedia oder über eine gewählte KI-Aufgabe.

        Hinaus geht nur der Handelsname. Nicht Gefundenes wird nach einiger Zeit erneut versucht.
        """
        art = self._recherche_art()
        if not art:
            return False
        jetzt = dt_util.now()
        offen: dict[str, str] = {}
        for p in (self.ergebnis.get("auswertung") or {}).values():
            for m in p.get("medikamente") or []:
                if m["gruppe_name"] != "nicht zugeordnet" or not m["produkte"]:
                    continue
                alt = self.daten["ki"].get(m["key"])
                if alt and (alt.get("gefunden", bool(alt.get("anwendung"))) or alt.get("quelle") == art and not _veraltet(
                        alt.get("zeit"), jetzt, nachschlagen.NOCHMAL_NACH_TAGEN)):
                    continue
                offen.setdefault(m["key"], m["produkte"][0]["name"])
        neu = False
        for key, name in list(offen.items())[: int(self.opt.get(CONF_KI_MAX) or 15)]:
            zeit = dt_util.now().isoformat(timespec="seconds")
            if art == nachschlagen.QUELLE_WIKIPEDIA:
                try:
                    ergebnis, fehler = await nachschlagen.wikipedia(self._abrufen, name)
                except Exception as err:  # noqa: BLE001 – keine Verbindung o. Ä.
                    ergebnis, fehler = None, str(err) or type(err).__name__
                if fehler:
                    meldungen.append(f"Recherche bei Wikipedia: {fehler}")
                    break
                self.daten["ki"][key] = {"name": name, "quelle": art, "zeit": zeit, "gefunden": bool(ergebnis),
                                         **(ergebnis or {})}
                neu = True
                continue
            try:
                antwort = await self.hass.services.async_call(
                    "ai_task", "generate_data",
                    {"task_name": "Arzneimittel einordnen", "entity_id": self.opt.get(CONF_KI),
                     "instructions": f"Ordne das in Deutschland verordnete Mittel „{name}“ ein: Wirkstoff, "
                                     "Wirkstoffgruppe und typisches Anwendungsgebiet in einfachen Worten (ein kurzer "
                                     "Satz). Keine Dosierungsempfehlung. Unbekannt? Dann leer lassen.",
                     "structure": {"wirkstoff": {"selector": {"text": {}}}, "gruppe": {"selector": {"text": {}}},
                                   "anwendung": {"selector": {"text": {}}}}},
                    blocking=True, return_response=True)
            except Exception as err:  # noqa: BLE001
                meldungen.append(f"KI-Recherche: {err}")
                break
            daten = (antwort or {}).get("data") or {}
            anwendung = str(daten.get("anwendung") or "")[:200]
            self.daten["ki"][key] = {"name": name, "wirkstoff": str(daten.get("wirkstoff") or "")[:80],
                                     "gruppe": str(daten.get("gruppe") or "")[:80], "anwendung": anwendung,
                                     "quelle": art, "zeit": zeit, "gefunden": bool(anwendung)}
            neu = True
        return neu

    # ------------------------------------------------------------------ Eingaben (Dienste)

    async def async_hochladen(self, daten: bytes, dateiname: str, person: str | None) -> dict[str, Any]:
        if not daten or not (b"%PDF" in daten[:1024] or dateiname.lower().endswith(".txt")):
            return {"ok": False, "fehler": "Bitte eine PDF-Datei hochladen."}
        pfad = await self.hass.async_add_executor_job(quellen.datei_schreiben, self.ordner, dateiname, daten)
        name = pfad.rsplit("/", 1)[-1]
        if person:
            self.daten["eingaben"]["dokument_person"][f"datei:{name}"] = person
        await self.async_aktualisieren("Hochgeladen", holen=False, nur_ordner=True)
        d = self.daten["dokumente"].get(f"datei:{name}") or {}
        return {"ok": True, "datei": name, "art": erkennen.ARTEN.get(d.get("art"), d.get("art")),
                "zeilen": len(d.get("zeilen") or []), "krankmeldungen": len(d.get("krankmeldungen") or []),
                "hinweise": d.get("hinweise") or []}

    async def async_datei_importieren(self, pfad: str, person: str | None) -> dict[str, Any]:
        if not self.hass.config.is_allowed_path(pfad):
            return {"ok": False, "fehler": "Pfad ist nicht freigegeben (allowlist_external_dirs)."}
        inhalt = await self.hass.async_add_executor_job(quellen.datei_lesen, pfad)
        return await self.async_hochladen(inhalt, pfad.rsplit("/", 1)[-1], person)

    async def async_an_paperless(self, schluessel: str) -> dict[str, Any]:
        d = self.daten["dokumente"].get(schluessel) or {}
        pfad = (d.get("meta") or {}).get("pfad")
        if not schluessel.startswith("datei:") or not pfad:
            return {"ok": False, "fehler": "Nur hochgeladene Dateien lassen sich an Paperless senden."}
        zugang = quellen.paperless_zugang(self.hass, self.opt.get(CONF_PAPERLESS))
        if not zugang:
            return {"ok": False, "fehler": "Paperless-ngx ist nicht eingerichtet."}
        inhalt = await self.hass.async_add_executor_job(quellen.datei_lesen, pfad)
        aufgabe = await quellen.paperless_senden(self.hass, zugang, inhalt, d.get("titel") or "dokument.pdf",
                                                 d.get("titel") or "")
        return {"ok": True, "aufgabe": aufgabe}

    async def async_person(self, felder: dict[str, Any]) -> dict[str, Any]:
        key = felder.get("person") or ("m_" + uuid.uuid4().hex[:8])
        if felder.get("loeschen"):
            self.daten["personen"].pop(key, None)
        else:
            e = self.daten["personen"].setdefault(key, {"manuell": not key.startswith(("k", "n_"))})
            for f in ("name", "person_entity", "kasse", "notiz", "farbe"):
                if f in felder:
                    if felder[f] in (None, ""):
                        e.pop(f, None)
                    else:
                        e[f] = felder[f]
            if "zusammenfuehren_in" in felder:
                ziel = felder["zusammenfuehren_in"]
                if ziel and self._aufloesen(ziel) != key:
                    e["ziel"] = ziel
                else:
                    e.pop("ziel", None)
        await self.async_aktualisieren("Person geändert", holen=False)
        return {"person": key}

    async def async_dokument_person(self, schluessel: str, person: str | None) -> dict[str, Any]:
        z = self.daten["eingaben"]["dokument_person"]
        if person:
            z[schluessel] = person
        else:
            z.pop(schluessel, None)
        await self.async_aktualisieren("Dokument zugeordnet", holen=False)
        return {"dokument": schluessel, "person": z.get(schluessel)}

    async def async_dokument_aus(self, schluessel: str, aus: bool) -> dict[str, Any]:
        liste = set(self.daten["eingaben"].get("dokumente_aus") or [])
        (liste.add if aus else liste.discard)(schluessel)
        self.daten["eingaben"]["dokumente_aus"] = sorted(liste)
        await self.async_aktualisieren("Dokument aus-/eingeblendet", holen=False)
        return {"dokument": schluessel, "ausgeblendet": aus}

    async def _eingabe(self, bereich: str, key: str, felder: dict[str, Any], grund: str) -> dict[str, Any]:
        e = self.daten["eingaben"][bereich].setdefault(key, {})
        for k, v in felder.items():
            if v is None or v == "" or v == []:
                e.pop(k, None)
            else:
                e[k] = v
        if not e:
            self.daten["eingaben"][bereich].pop(key, None)
        await self.async_aktualisieren(grund, holen=False)
        return {bereich: key, "eingabe": self.daten["eingaben"][bereich].get(key)}

    async def async_medikament(self, key: str, felder: dict[str, Any]) -> dict[str, Any]:
        return await self._eingabe("medikamente", key, felder, "Medikament geändert")

    async def async_erkrankung(self, person: str, icd: str, felder: dict[str, Any]) -> dict[str, Any]:
        return await self._eingabe("erkrankungen", f"{person}|{icd.upper()[:3]}", felder, "Erkrankung geändert")

    async def async_krankmeldung(self, felder: dict[str, Any], loeschen: str | None = None) -> dict[str, Any]:
        if loeschen:
            self.daten["krankmeldungen"].pop(loeschen, None)
            await self.async_aktualisieren("Krankmeldung gelöscht", holen=False)
            return {"geloescht": loeschen}
        key = felder.pop("id", None) or ("km_" + uuid.uuid4().hex[:8])
        km = {k: v for k, v in felder.items() if v not in (None, "")}
        if km.get("diagnose"):
            km["diagnosen"] = [{"icd": c.upper(), "s": "", "seite": "", "t": ""}
                               for c in re.findall(r"[A-Za-z]\d{2}(?:\.\d{1,2})?", km["diagnose"])]
        if km.get("bis") and km.get("von") and km["bis"] < km["von"]:
            km["von"], km["bis"] = km["bis"], km["von"]
        km.setdefault("bis", km.get("von"))
        self.daten["krankmeldungen"][key] = {**km, "quelle_art": "eigen"}
        await self.async_aktualisieren("Krankmeldung gespeichert", holen=False)
        return {"krankmeldung": key}

    async def async_kommunikation(self, felder: dict[str, Any], loeschen: str | None = None) -> dict[str, Any]:
        if loeschen:
            if loeschen in self.daten["kommunikation_eigen"]:
                self.daten["kommunikation_eigen"].pop(loeschen)
            await self.async_aktualisieren("Eintrag gelöscht", holen=False)
            return {"geloescht": loeschen}
        key = felder.pop("id", None) or ("k_" + uuid.uuid4().hex[:8])
        e = {k: v for k, v in felder.items() if v not in (None, "")}
        e.setdefault("grund", kommunikation.grund(e.get("betreff", ""), e.get("notiz", "")))
        e.setdefault("kanal", "telefon")
        e.setdefault("richtung", "ausgang")
        self.daten["kommunikation_eigen"][key] = e
        await self.async_aktualisieren("Eintrag gespeichert", holen=False)
        return {"eintrag": key}

    async def async_zuzahlung_jahr(self, felder: dict[str, Any]) -> dict[str, Any]:
        """Eingaben eines Jahres für die Belastungsgrenze speichern (nur übergebene Felder) oder zurücksetzen."""
        jahr = str(int(felder.pop("jahr")))
        jahre = self.daten["zuzahlung"]["jahre"]
        if felder.pop("loeschen", False):
            jahre.pop(jahr, None)
            await self.async_aktualisieren("Zuzahlungen: Jahr zurückgesetzt", holen=False)
            return {"jahr": jahr, "geloescht": True}
        e = jahre.setdefault(jahr, {})
        for k, v in felder.items():
            if k == "einnahmen":
                v = [{"name": str((x or {}).get("name") or "").strip()[:80],
                      "betrag": round(float((x or {}).get("betrag") or 0), 2)}
                     for x in v or [] if isinstance(x, dict) and float(x.get("betrag") or 0) > 0]
            if v is None or v == "":
                e.pop(k, None)
            else:
                e[k] = v
        await self.async_aktualisieren("Zuzahlungen: Jahr gespeichert", holen=False)
        j = next((x for x in (self.ergebnis.get("zuzahlung") or {}).get("jahre") or [] if str(x["jahr"]) == jahr), {})
        return {"jahr": jahr, "grenze": j.get("grenze"), "summe": j.get("summe"), "status": j.get("status")}

    async def async_zuzahlung_beleg(self, felder: dict[str, Any], loeschen: str | None = None) -> dict[str, Any]:
        """Eigenen Beleg speichern; ohne Betrag wird er aus Preis bzw. Tagen ausgerechnet."""
        belege = self.daten["zuzahlung"]["belege"]
        if loeschen:
            belege.pop(loeschen, None)
            await self.async_aktualisieren("Zuzahlungen: Beleg gelöscht", holen=False)
            return {"geloescht": loeschen}
        key = felder.pop("id", None) or ("z_" + uuid.uuid4().hex[:8])
        b = {k: v for k, v in felder.items() if v not in (None, "")}
        b["datum"] = str(b.get("datum") or "")[:10]
        b["person"] = self._aufloesen(b.get("person") or "")
        b["berechnet"] = False
        if not b.get("betrag"):
            jahr = int(b["datum"][:4])
            schon = sum(int(x.get("tage") or 0) for k, x in belege.items() if k != key
                        and x.get("art") == "krankenhaus" and str(x.get("datum") or "")[:4] == b["datum"][:4]
                        and (x.get("person") or "") == b["person"])
            betrag = zuzahlung.zuzahlung_berechnen(b.get("art") or "", jahr, b.get("preis"), b.get("tage"), schon)
            if not betrag:
                raise ValueError("Bitte den Betrag laut Quittung angeben – oder Preis bzw. Tage zum Ausrechnen.")
            b["betrag"], b["berechnet"] = betrag, True
        belege[key] = b
        await self.async_aktualisieren("Zuzahlungen: Beleg gespeichert", holen=False)
        return {"beleg": key, "betrag": b["betrag"], "berechnet": b["berechnet"]}

    async def async_neu_einlesen(self) -> dict[str, Any]:
        for d in self.daten["dokumente"].values():
            d["leser"] = 0
        self.daten["mail_uids"] = {"kommunikation": [], "dokumente": []}
        return await self.async_aktualisieren("Neu einlesen", holen=True)

    def datei_pfad(self, name: str) -> str | None:
        """Pfad einer hochgeladenen Datei – nur für Dateien, die die Integration kennt."""
        name = os.path.basename(name or "")
        d = self.daten["dokumente"].get(f"datei:{name}")
        return (d.get("meta") or {}).get("pfad") or os.path.join(self.ordner, name) if d else None

    def diagnose(self) -> dict[str, Any]:
        """Zählwerte je Dokument – ohne Namen, Diagnosen oder Medikamente (zum Prüfen des Auslesens)."""
        return {"version": VERSION, "status": self.status,
                "dokumente": [{"nr": i + 1, "art": d.get("art"), "quelle": d.get("quelle"),
                               "statistik": d.get("statistik"), "leser": d.get("leser"),
                               "datenstand": (d.get("kopf") or {}).get("datenstand"),
                               "person_erkannt": bool((d.get("kopf") or {}).get("person"))}
                              for i, d in enumerate(v for v in self.daten["dokumente"].values()
                                                    if v.get("art") not in _UNWICHTIG)],
                "ignoriert": sum(1 for d in self.daten["dokumente"].values() if d.get("art") == "irrelevant"),
                "nicht_lesbar": sum(1 for d in self.daten["dokumente"].values() if d.get("art") == "fehler"),
                "personen": len(self._personen()), "krankmeldungen_eigen": len(self.daten["krankmeldungen"]),
                "antworten": _zaehlen(a.get("status") if not a.get("spaeter") else "spaeter"
                                      for a in self.daten["antworten"].values()),
                "krankmeldungen": self._km_zaehlwerte(),
                "kommunikation": len(self.daten["kommunikation"]),
                "zuzahlung": self._zz_zaehlwerte(),
                "recherche": {"art": self._recherche_art() or "aus", "nachgeschlagen": len(self.daten["ki"]),
                              "gefunden": sum(1 for v in self.daten["ki"].values() if v.get("gefunden", True)),
                              "wirkstoff_bekannt": sum(1 for v in self.daten["ki"].values() if v.get("bekannt"))}}

    def _zz_zaehlwerte(self) -> dict[str, Any]:
        """Zuzahlungen nur als Zahlen: eingestellte Jahre, Belege, Einträge je Jahr – ohne Beträge oder Namen."""
        jahre = (self.ergebnis.get("zuzahlung") or {}).get("jahre") or []
        return {"jahre_eingestellt": len(self.daten["zuzahlung"]["jahre"]), "belege": len(self.daten["zuzahlung"]["belege"]),
                "je_jahr": {str(j["jahr"]): {"eintraege": len(j["eintraege"]), "zaehlen": j["anzahl"],
                                             "status": j["status"], "doppelt": j["nicht_angerechnet"]["doppelt"]["anzahl"]}
                            for j in jahre},
                "hinweise": len((self.ergebnis.get("zuzahlung") or {}).get("hinweise") or [])}

    def _km_zaehlwerte(self) -> dict[str, Any]:
        """Krankmeldungen nur als Zahlen: Bescheinigungen, Doppelte, Tage je Jahr – ohne Namen, Daten oder Diagnosen."""
        km = ((self.ergebnis.get("auswertung") or {}).get(auswertung.ALLE) or {}).get("krankmeldungen") or {}
        g = km.get("gesamt") or {}
        return {"dokumente": sum(1 for d in self.daten["dokumente"].values() if d.get("art") == "krankmeldung"),
                **{s: g.get(s) for s in ("bescheinigungen", "faelle", "tage", "arbeitstage", "doppelte_belege",
                                         "ueberlappende_tage", "ohne_person", "zeitraum_aus_dateiname")},
                "unsicher": sum(1 for k in km.get("liste") or [] if k.get("unsicher")),
                "je_jahr": {j["jahr"]: {"bescheinigungen": j["bescheinigungen"], "tage": j["tage"]}
                            for j in km.get("jahre") or []}}

    async def async_probelauf(self, text: str, titel: str) -> dict[str, Any]:
        erg = await self.hass.async_add_executor_job(erkennen.lesen, None, text, {"titel": titel}, self.heute())
        return {"art": erg["art"], "kopf": {k: v for k, v in erg["kopf"].items() if k != "kvnr"},
                "zeilen": erg["zeilen"][:50], "krankmeldungen": erg["krankmeldungen"], "statistik": erg["statistik"],
                "hinweise": erg["hinweise"]}


def _kompakt(z: dict[str, Any]) -> dict[str, Any]:
    r: dict[str, Any] = {"id": z["id"], "p": z.get("person") or "", "b": z["bereich"], "d": z.get("datum")}
    for lang, kurz in (("von", "von"), ("bis", "bis"), ("verordnet", "vo"), ("abgabe", "ab"), ("betrag", "bt"),
                       ("zuzahlung", "zz"), ("eigenanteil", "ea"), ("bereich_name", "bn"), ("quelle_art", "qa"),
                       ("dok", "q")):
        if z.get(lang) not in (None, ""):
            r[kurz] = z[lang]
    if z.get("erbringer"):
        r["e"] = z["erbringer"].get("key")
    if z.get("verordner"):
        r["v"] = z["verordner"].get("key")
    if z.get("diagnosen"):
        r["dg"] = [[d["icd"], d.get("s") or "", d.get("seite") or "", d.get("t") or ""] for d in z["diagnosen"]]
    if z.get("leistungen"):
        r["l"] = [{k: v for k, v in lst.items() if v not in (None, "")} for lst in z["leistungen"]]
    if z.get("arzneimittel"):
        r["am"] = [{k2: v for k2, v in (("n", m.get("name")), ("pzn", m.get("pzn")), ("a", m.get("n")),
                                         ("w", m.get("wirkstoff")), ("dos", m.get("dosierung")),
                                         ("st", m.get("staerke_text")), ("bt", m.get("betrag")))
                    if v not in (None, "")} for m in z["arzneimittel"]]
    if z.get("unsicher"):
        r["u"] = 1
    return r


def _datum_aus_http(wert: str | None) -> str | None:
    if not wert:
        return None
    try:
        from email.utils import parsedate_to_datetime  # noqa: PLC0415

        return parsedate_to_datetime(wert).date().isoformat()
    except (TypeError, ValueError):
        return None


def _veraltet(zeit: str | None, jetzt: dt.datetime, tage: int) -> bool:
    try:
        return (jetzt - dt.datetime.fromisoformat(zeit or "")).days >= tage
    except (TypeError, ValueError):
        return True


def dok_kennung(key: str) -> str:
    """Kennung eines Dokuments für die Ansicht in der Karte (ohne Pfad oder Nummer in der Adresse)."""
    return hinweise.kennung("dok", key) + hinweise.kennung("ansicht", key)[:6]


def inhaltstyp(daten: bytes, name: str) -> str:
    if daten[:5] == b"%PDF-" or b"%PDF" in daten[:1024]:
        return "application/pdf"
    if daten[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if daten[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    return "text/plain; charset=utf-8" if name.lower().endswith(".txt") else "application/octet-stream"


def wg_schluessel(quelle: str, eintrag_id: str) -> str:
    """Schlüssel eines Eintrags wie PebsWeitergeben.schluessel in der Karte (FNV-1a über UTF-16, Basis 36) – daran
    hängen Claude-Fragen und Aufgaben („Als Aufgabe“) eines Hinweises."""
    h = 0x811C9DC5
    roh = f"{quelle}|{eintrag_id}".encode("utf-16-le")
    for i in range(0, len(roh), 2):
        h ^= roh[i] | (roh[i + 1] << 8)
        h = (h * 0x01000193) & 0xFFFFFFFF
    ziffern = "0123456789abcdefghijklmnopqrstuvwxyz"
    aus = ""
    while True:
        h, r = divmod(h, 36)
        aus = ziffern[r] + aus
        if not h:
            return f"w{aus}"


def _zaehlen(werte: Any) -> dict[str, int]:
    aus: dict[str, int] = {}
    for w in werte:
        aus[str(w)] = aus.get(str(w), 0) + 1
    return aus
