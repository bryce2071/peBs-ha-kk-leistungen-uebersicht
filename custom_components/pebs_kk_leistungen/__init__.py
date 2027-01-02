"""peBs Krankenkassenleistungen – Leistungsauskunft der Krankenkasse auswerten, mit Erkrankungen, Medikamenten,
Dosisänderungen, Krankmeldungen und der Kommunikation mit der Kasse.

Quellen: Hochladen in der Karte, Paperless-ngx, Synology Drive (WebDAV) und das Mailpostfach (IMAP) – jeweils über
die vorhandenen Integrationen, ohne eigene Zugangsdaten. Mehrere Personen werden anhand der Versichertennummer
getrennt; eigene Personen lassen sich anlegen. Die Karte ``custom:pebs-kk-leistungen-karte`` wird automatisch auf
allen Dashboards geladen. Gesundheitsdaten: Standardmäßig sehen nur Administratoren die Daten in der Karte.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import voluptuous as vol
from aiohttp import web
from homeassistant.components import frontend, websocket_api
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_NUR_ADMINS,
    DATEI_URL,
    DIENST_AKTUALISIEREN,
    DIENST_AN_PAPERLESS,
    DIENST_DATEI,
    DIENST_DATEN,
    DIENST_DIAGNOSE,
    DIENST_DOKUMENT_ENTFERNEN,
    DIENST_DOKUMENT_PERSON,
    DIENST_ASSISTENT_ENTSCHEIDEN,
    DIENST_ASSISTENT_OFFEN,
    DIENST_EINTRAG_ERLEDIGT,
    DIENST_VERBUND_DOKUMENTE,
    DIENST_VERBUND_KORREKTUR,
    DIENST_ERKRANKUNG,
    DIENST_HINWEIS_ANTWORT,
    DIENST_KOMMUNIKATION,
    DIENST_KOMMUNIKATION_LOESCHEN,
    DIENST_KRANKMELDUNG,
    DIENST_KRANKMELDUNG_LOESCHEN,
    DIENST_MEDIKAMENT,
    DIENST_NEU_EINLESEN,
    DIENST_PERSON,
    DIENST_PROBELAUF,
    DIENST_ZZ_BELEG,
    DIENST_ZZ_BELEG_LOESCHEN,
    DIENST_ZZ_JAHR,
    DOKUMENT_URL,
    DOMAIN,
    HOCHLADEN_URL,
    KARTE_URL,
    MAX_DATEI_BYTES,
    NAME,
    SIGNAL_NEU,
    STATIC_URL,
    WS_ABO,
    WS_DATEN,
)
from .hinweise import ALIAS as HINWEIS_ALIAS
from .hinweise import STATUS as HINWEIS_STATUS
from .kommunikation import GRUND_NAMEN, KANAELE, RICHTUNGEN
from .koordinator import KKLeistungen
from .zuzahlung import ANTRAG, ARTEN, QUELLEN

PLATFORMS = [Platform.SENSOR, Platform.BUTTON, Platform.CALENDAR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type KKConfigEntry = ConfigEntry[KKLeistungen]


def _datum(wert: Any) -> str:
    return cv.date(wert).isoformat()


_TEXT = vol.Any(None, cv.string)
SCHEMA_DATEI = vol.Schema({vol.Required("pfad"): cv.string, vol.Optional("person"): _TEXT})
SCHEMA_PERSON = vol.Schema({
    vol.Optional("person"): cv.string, vol.Optional("name"): _TEXT, vol.Optional("person_entity"): _TEXT,
    vol.Optional("kasse"): _TEXT, vol.Optional("notiz"): _TEXT, vol.Optional("farbe"): _TEXT,
    vol.Optional("zusammenfuehren_in"): _TEXT, vol.Optional("loeschen", default=False): cv.boolean,
})
SCHEMA_MEDIKAMENT = vol.Schema({
    vol.Required("medikament"): cv.string, vol.Optional("name"): _TEXT, vol.Optional("anwendung"): _TEXT,
    vol.Optional("gruppe_name"): _TEXT, vol.Optional("icd"): vol.Any(None, cv.string, [cv.string]),
    vol.Optional("notiz"): _TEXT, vol.Optional("ausgeblendet"): cv.boolean,
})
SCHEMA_ERKRANKUNG = vol.Schema({
    vol.Required("person"): cv.string, vol.Required("icd"): vol.All(cv.string, vol.Match(r"^[A-Za-z]\d{2}")),
    vol.Optional("name"): _TEXT, vol.Optional("notiz"): _TEXT, vol.Optional("ausgeblendet"): cv.boolean,
})
SCHEMA_KOMMUNIKATION = vol.Schema({
    vol.Optional("id"): cv.string, vol.Required("datum"): _datum,
    vol.Optional("richtung", default="ausgang"): vol.In(list(RICHTUNGEN)),
    vol.Optional("kanal", default="telefon"): vol.In(list(KANAELE)),
    vol.Optional("grund"): vol.In(list(GRUND_NAMEN)), vol.Optional("betreff"): _TEXT, vol.Optional("notiz"): _TEXT,
    vol.Optional("person"): _TEXT,
})
SCHEMA_KRANKMELDUNG = vol.Schema({
    vol.Optional("id"): cv.string, vol.Optional("person"): _TEXT, vol.Required("von"): _datum,
    vol.Optional("bis"): vol.Any(None, _datum), vol.Optional("festgestellt"): vol.Any(None, _datum),
    vol.Optional("art", default="erst"): vol.In(("erst", "folge")), vol.Optional("diagnose"): _TEXT,
    vol.Optional("arbeitsunfall", default=False): cv.boolean, vol.Optional("notiz"): _TEXT,
})
SCHEMA_ID = vol.Schema({vol.Required("id"): cv.string})
SCHEMA_DOKUMENT_AUS = vol.Schema({vol.Required("dokument"): cv.string,
                                  vol.Optional("ausblenden", default=True): cv.boolean})
SCHEMA_DOKUMENT_PERSON = vol.Schema({vol.Required("dokument"): cv.string, vol.Optional("person"): _TEXT})
SCHEMA_DOKUMENT = vol.Schema({vol.Required("dokument"): cv.string})
SCHEMA_PROBE = vol.Schema({vol.Required("text"): cv.string, vol.Optional("titel", default=""): cv.string})
_EURO = vol.Any(None, vol.All(vol.Coerce(float), vol.Range(min=0, max=1_000_000)))
_ANZAHL = vol.All(vol.Coerce(int), vol.Range(min=0, max=20))
SCHEMA_ZZ_JAHR = vol.Schema({
    vol.Required("jahr"): vol.All(vol.Coerce(int), vol.Range(min=2000, max=2100)),
    vol.Optional("einnahmen"): vol.All(cv.ensure_list, [vol.Schema({
        vol.Optional("name", default=""): vol.Any(None, cv.string),
        vol.Required("betrag"): vol.All(vol.Coerce(float), vol.Range(min=0, max=100_000_000))})]),
    vol.Optional("partner"): cv.boolean, vol.Optional("kinder"): _ANZAHL, vol.Optional("weitere"): _ANZAHL,
    vol.Optional("chronisch"): cv.boolean, vol.Optional("quelle"): vol.In(list(QUELLEN)),
    vol.Optional("antrag"): vol.In(list(ANTRAG)), vol.Optional("antrag_datum"): vol.Any(None, "", _datum),
    vol.Optional("erstattet"): _EURO, vol.Optional("notiz"): _TEXT,
    vol.Optional("loeschen", default=False): cv.boolean,
})
SCHEMA_ZZ_BELEG = vol.Schema({
    vol.Optional("id"): cv.string, vol.Required("datum"): _datum, vol.Optional("person"): _TEXT,
    vol.Required("art"): vol.In(list(ARTEN)), vol.Optional("betrag"): _EURO, vol.Optional("preis"): _EURO,
    vol.Optional("tage"): vol.Any(None, vol.All(vol.Coerce(int), vol.Range(min=0, max=366))),
    vol.Optional("ort"): _TEXT, vol.Optional("notiz"): _TEXT,
})

# ab 1.14.0: Hinweise abhaken – Zustände wie „Zu tun“ im peBs Assistenten, „spaeter“ mit Tag
SCHEMA_HINWEIS_ANTWORT = vol.Schema({
    vol.Required("id"): vol.All(cv.string, vol.Length(min=1, max=160)),
    vol.Required("status"): vol.Any(vol.In([*HINWEIS_STATUS, "spaeter", *HINWEIS_ALIAS]), vol.Match(r"^eigen:\S.{0,79}$")),
    vol.Optional("spaeter"): vol.Any(None, "", _datum),
})
# Der peBs Assistent hakt einen Hinweis ab, den Claude laut Rückfrage abhaken soll (wie in peBs Kontoauszüge)
SCHEMA_EINTRAG_ERLEDIGT = vol.Schema({
    vol.Required("ziel"): vol.All(cv.string, vol.Length(min=1, max=160)),
    vol.Optional("auftrag", default=""): vol.All(cv.string, vol.Length(max=40)),
    vol.Optional("grund", default=""): vol.All(cv.string, vol.Length(max=500)),
    vol.Optional("antwort", default=""): vol.All(cv.string, vol.Length(max=1000)),
    vol.Optional("rueckgaengig", default=False): cv.boolean,
    vol.Optional("ziele", default=list): vol.All(cv.ensure_list, vol.Length(max=20),
                                                 [vol.All(cv.string, vol.Length(max=160))]),
}, extra=vol.REMOVE_EXTRA)


def _geladen(hass: HomeAssistant) -> KKLeistungen | None:
    for eintrag in hass.config_entries.async_entries(DOMAIN):
        if eintrag.state is ConfigEntryState.LOADED:
            return eintrag.runtime_data
    return None


def _kk(hass: HomeAssistant) -> KKLeistungen:
    k = _geladen(hass)
    if k is None:
        raise ServiceValidationError(f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
    return k


async def _erlaubt(hass: HomeAssistant, call: ServiceCall) -> KKLeistungen:
    """Gesundheitsdaten: Ist „nur Administratoren“ eingestellt, dürfen andere Benutzer die Dienste nicht nutzen."""
    k = _kk(hass)
    if k.opt.get(CONF_NUR_ADMINS) and call.context.user_id:
        benutzer = await hass.auth.async_get_user(call.context.user_id)
        if benutzer is None or not benutzer.is_admin:
            raise Unauthorized(context=call.context)
    return k


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Dienste, Websocket-Befehle und Upload einmalig anmelden (sie greifen auf den geladenen Eintrag zu)."""

    async def _aktualisieren(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_aktualisieren("Dienst", holen=True)

    async def _neu_einlesen(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_neu_einlesen()

    async def _daten(call: ServiceCall) -> ServiceResponse:
        return (await _erlaubt(hass, call)).ergebnis

    async def _diagnose(call: ServiceCall) -> ServiceResponse:
        return (await _erlaubt(hass, call)).diagnose()

    async def _probelauf(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_probelauf(call.data["text"], call.data.get("titel") or "")

    async def _datei(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_datei_importieren(call.data["pfad"], call.data.get("person"))

    async def _person(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_person(dict(call.data))

    async def _medikament(call: ServiceCall) -> ServiceResponse:
        d = dict(call.data)
        key = d.pop("medikament")
        if isinstance(d.get("icd"), str):
            d["icd"] = [c.strip().upper() for c in d["icd"].replace(";", ",").split(",") if c.strip()]
        return await (await _erlaubt(hass, call)).async_medikament(key, d)

    async def _erkrankung(call: ServiceCall) -> ServiceResponse:
        d = dict(call.data)
        return await (await _erlaubt(hass, call)).async_erkrankung(d.pop("person"), d.pop("icd"), d)

    async def _kommunikation(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_kommunikation(dict(call.data))

    async def _kommunikation_loeschen(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_kommunikation({}, loeschen=call.data["id"])

    async def _krankmeldung(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_krankmeldung(dict(call.data))

    async def _krankmeldung_loeschen(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_krankmeldung({}, loeschen=call.data["id"])

    async def _dokument_aus(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_dokument_aus(call.data["dokument"],
                                                                     bool(call.data.get("ausblenden", True)))

    async def _dokument_person(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_dokument_person(call.data["dokument"],
                                                                        call.data.get("person") or None)

    async def _an_paperless(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_an_paperless(call.data["dokument"])

    async def _zz_jahr(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_zuzahlung_jahr(dict(call.data))

    async def _zz_beleg(call: ServiceCall) -> ServiceResponse:
        try:
            return await (await _erlaubt(hass, call)).async_zuzahlung_beleg(dict(call.data))
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err

    async def _zz_beleg_loeschen(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_zuzahlung_beleg({}, loeschen=call.data["id"])

    async def _assistent_offen(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).assistent_offen(bool(call.data.get("mit_verworfen")))

    async def _assistent_entscheiden(call: ServiceCall) -> ServiceResponse:
        d = call.data
        return await (await _erlaubt(hass, call)).async_assistent_entscheiden(d["gruppe"], d["id"], d["aktion"],
                                                                              d.get("werte"))

    async def _hinweis_antwort(call: ServiceCall) -> ServiceResponse:
        d = call.data
        return await (await _erlaubt(hass, call)).async_hinweis_antwort(d["id"], d["status"], d.get("spaeter") or None)

    async def _eintrag_erledigt(call: ServiceCall) -> ServiceResponse:
        d = call.data
        return await (await _erlaubt(hass, call)).async_eintrag_erledigt(d["ziel"], d["auftrag"], d["grund"],
                                                                         d["antwort"], d["rueckgaengig"], d["ziele"])

    async def _verbund_dokumente(call: ServiceCall) -> ServiceResponse:
        return (await _erlaubt(hass, call)).verbund_dokumente(call.data["bezuege"])

    async def _verbund_korrektur(call: ServiceCall) -> ServiceResponse:
        return await (await _erlaubt(hass, call)).async_verbund_korrektur(dict(call.data))

    def anmelden(name: str, funktion: Any, schema: vol.Schema | None, antwort: SupportsResponse) -> None:
        hass.services.async_register(DOMAIN, name, funktion, schema=schema, supports_response=antwort)

    optional, nur = SupportsResponse.OPTIONAL, SupportsResponse.ONLY
    anmelden(DIENST_AKTUALISIEREN, _aktualisieren, None, optional)
    anmelden(DIENST_NEU_EINLESEN, _neu_einlesen, None, optional)
    anmelden(DIENST_DATEN, _daten, None, nur)
    anmelden(DIENST_DIAGNOSE, _diagnose, None, nur)
    anmelden(DIENST_PROBELAUF, _probelauf, SCHEMA_PROBE, nur)
    anmelden(DIENST_DATEI, _datei, SCHEMA_DATEI, optional)
    anmelden(DIENST_PERSON, _person, SCHEMA_PERSON, optional)
    anmelden(DIENST_MEDIKAMENT, _medikament, SCHEMA_MEDIKAMENT, optional)
    anmelden(DIENST_ERKRANKUNG, _erkrankung, SCHEMA_ERKRANKUNG, optional)
    anmelden(DIENST_KOMMUNIKATION, _kommunikation, SCHEMA_KOMMUNIKATION, optional)
    anmelden(DIENST_KOMMUNIKATION_LOESCHEN, _kommunikation_loeschen, SCHEMA_ID, optional)
    anmelden(DIENST_KRANKMELDUNG, _krankmeldung, SCHEMA_KRANKMELDUNG, optional)
    anmelden(DIENST_KRANKMELDUNG_LOESCHEN, _krankmeldung_loeschen, SCHEMA_ID, optional)
    anmelden(DIENST_DOKUMENT_ENTFERNEN, _dokument_aus, SCHEMA_DOKUMENT_AUS, optional)
    anmelden(DIENST_DOKUMENT_PERSON, _dokument_person, SCHEMA_DOKUMENT_PERSON, optional)
    anmelden(DIENST_AN_PAPERLESS, _an_paperless, SCHEMA_DOKUMENT, optional)
    anmelden(DIENST_ZZ_JAHR, _zz_jahr, SCHEMA_ZZ_JAHR, optional)
    anmelden(DIENST_ZZ_BELEG, _zz_beleg, SCHEMA_ZZ_BELEG, optional)
    anmelden(DIENST_ZZ_BELEG_LOESCHEN, _zz_beleg_loeschen, SCHEMA_ID, optional)
    anmelden(DIENST_HINWEIS_ANTWORT, _hinweis_antwort, SCHEMA_HINWEIS_ANTWORT, optional)
    # ab 1.21.0: Hinweise stehen im peBs Assistenten unter „Zu entscheiden“
    anmelden(DIENST_ASSISTENT_OFFEN, _assistent_offen,
             vol.Schema({vol.Optional("mit_verworfen", default=False): cv.boolean}, extra=vol.REMOVE_EXTRA),
             SupportsResponse.ONLY)
    anmelden(DIENST_ASSISTENT_ENTSCHEIDEN, _assistent_entscheiden, vol.Schema({
        vol.Required("gruppe"): vol.All(cv.string, vol.Length(max=40)),
        vol.Required("id"): vol.All(cv.string, vol.Length(max=200)),
        vol.Required("aktion"): vol.All(cv.string, vol.Length(max=40)),
        vol.Optional("werte"): vol.Any(None, dict),
        vol.Optional("trotzdem", default=False): cv.boolean,
    }, extra=vol.REMOVE_EXTRA), optional)
    anmelden(DIENST_EINTRAG_ERLEDIGT, _eintrag_erledigt, SCHEMA_EINTRAG_ERLEDIGT, optional)
    anmelden(DIENST_VERBUND_DOKUMENTE, _verbund_dokumente,
             vol.Schema({vol.Required("bezuege"): vol.All(cv.ensure_list, [cv.string])}), nur)
    anmelden(DIENST_VERBUND_KORREKTUR, _verbund_korrektur, vol.Schema({vol.Optional("aktion", default="stand"): cv.string, vol.Optional("dokument"): vol.Any(None, cv.string),
                         vol.Optional("paperless_id"): vol.Any(None, vol.Coerce(int)), vol.Optional("id"): vol.Any(None, cv.string),
                         vol.Optional("wert"): vol.Any(None, cv.string), vol.Optional("angaben"): dict}), optional)

    websocket_api.async_register_command(hass, ws_daten)
    websocket_api.async_register_command(hass, ws_abonnieren)
    hass.http.register_view(HochladenAnsicht(hass))
    hass.http.register_view(DateiAnsicht(hass))
    hass.http.register_view(DokumentAnsicht(hass))
    return True


# ---------------------------------------------------------------- Websocket (für die Karte)

def _darf(k: KKLeistungen, benutzer: Any) -> bool:
    return not k.opt.get(CONF_NUR_ADMINS) or bool(benutzer and benutzer.is_admin)


@websocket_api.websocket_command({vol.Required("type"): WS_DATEN})
@websocket_api.async_response
async def ws_daten(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    k = _geladen(hass)
    if k is None:
        connection.send_error(msg["id"], "nicht_geladen", f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
        return
    if not _darf(k, connection.user):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED,
                              "Gesundheitsdaten – in den Einstellungen nur für Administratoren freigegeben.")
        return
    connection.send_result(msg["id"], k.ergebnis)


@websocket_api.websocket_command({vol.Required("type"): WS_ABO})
@callback
def ws_abonnieren(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Meldet der Karte jede neue Auswertung (die Karte holt dann die Daten neu)."""

    @callback
    def neu() -> None:
        k = _geladen(hass)
        status = (k.status if k else {}) or {}
        # ab 1.14.0 mit aenderung: Antworten auf Hinweise ändern das Ergebnis ohne neuen Lauf
        connection.send_message(websocket_api.event_message(
            msg["id"], {"zustand": status.get("zustand"), "letzter_lauf": status.get("letzter_lauf"),
                        "aenderung": k.aenderung if k else 0}))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(hass, SIGNAL_NEU, neu)
    connection.send_result(msg["id"])


# ---------------------------------------------------------------- HTTP: Hochladen und hochgeladene Dateien öffnen

class HochladenAnsicht(HomeAssistantView):
    """POST: PDF (Feld ``datei``, optional ``person``) hochladen – wird gespeichert und sofort ausgewertet."""

    url = HOCHLADEN_URL
    name = "api:pebs_kk_leistungen:hochladen"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def post(self, request: web.Request) -> web.Response:
        k = _geladen(self.hass)
        if k is None:
            return self.json({"ok": False, "fehler": f"{NAME} ist nicht geladen."}, status_code=503)
        if not _darf(k, request.get("hass_user")):
            return self.json({"ok": False, "fehler": "Nur für Administratoren freigegeben."}, status_code=403)
        try:
            daten = await request.post()
        except ValueError:
            return self.json({"ok": False, "fehler": "Datei zu groß (höchstens 15 MB)."}, status_code=413)
        datei = daten.get("datei")
        if datei is None or not hasattr(datei, "file"):
            return self.json({"ok": False, "fehler": "Keine Datei erhalten."}, status_code=400)
        inhalt = await self.hass.async_add_executor_job(datei.file.read, MAX_DATEI_BYTES + 1)
        if len(inhalt) > MAX_DATEI_BYTES:
            return self.json({"ok": False, "fehler": "Datei zu groß (höchstens 15 MB)."}, status_code=413)
        erg = await k.async_hochladen(inhalt, str(getattr(datei, "filename", "") or "dokument.pdf"),
                                      str(daten.get("person") or "") or None)
        return self.json(erg, status_code=200 if erg.get("ok") else 400)


class DateiAnsicht(HomeAssistantView):
    """GET: hochgeladene Datei ansehen (die Karte öffnet sie über einen signierten Link)."""

    url = DATEI_URL + "/{name}"
    name = "api:pebs_kk_leistungen:datei"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, name: str) -> web.StreamResponse:
        k = _geladen(self.hass)
        if k is None or not _darf(k, request.get("hass_user")):
            return web.Response(status=403, text="Nicht erlaubt")
        pfad = k.datei_pfad(name)
        if not pfad or not await self.hass.async_add_executor_job(os.path.isfile, pfad):
            return web.Response(status=404, text="Datei nicht gefunden")
        typ = "application/pdf" if pfad.lower().endswith(".pdf") else "text/plain; charset=utf-8"
        return web.FileResponse(pfad, headers={"Content-Type": typ, "Cache-Control": "private, no-store",
                                               "Content-Disposition": f'inline; filename="{os.path.basename(pfad)}"'})


class DokumentAnsicht(HomeAssistantView):
    """GET (ab 1.14.0): ein Dokument ansehen, das die Integration kennt – hochgeladen, aus Paperless oder Synology Drive
    (über deren Integrationen). Die Karte holt es über einen signierten Link mit der Kennung aus ``dokumente[].ansicht``
    und zeigt es unter dem Hinweis."""

    url = DOKUMENT_URL + "/{kennung}"
    name = "api:pebs_kk_leistungen:dokument"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, kennung: str) -> web.StreamResponse:
        k = _geladen(self.hass)
        if k is None or not _darf(k, request.get("hass_user")):
            return web.Response(status=403, text="Nicht erlaubt")
        if not kennung.isalnum() or len(kennung) > 40:
            return web.Response(status=404, text="Dokument nicht gefunden")
        try:
            erg = await k.async_dokument(kennung)
        except Exception as err:  # noqa: BLE001 – Paperless oder Drive nicht erreichbar
            return web.Response(status=502, text=f"Dokument nicht abrufbar: {err}"[:300])
        if erg is None:
            return web.Response(status=404, text="Dokument nicht gefunden")
        daten, typ, name = erg
        sicher = "".join(c if c.isalnum() or c in "._- " else "_" for c in name)[:120] or "dokument"
        return web.Response(body=daten, headers={"Content-Type": typ, "Cache-Control": "private, no-store",
                                                 "Content-Disposition": f'inline; filename="{sicher}"'})


# ---------------------------------------------------------------- Eintrag

async def async_setup_entry(hass: HomeAssistant, entry: KKConfigEntry) -> bool:
    k = KKLeistungen(hass, entry)
    entry.runtime_data = k
    await k.async_laden()
    entry.async_on_unload(k.async_stop)
    await _karte_anmelden(hass)
    entry.async_on_unload(lambda: _karte_abmelden(hass))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await k.async_start()
    entry.async_on_unload(entry.add_update_listener(_optionen_geaendert))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: KKConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: KKConfigEntry) -> None:
    """Beim Entfernen die gespeicherten Auswertungen löschen (hochgeladene PDFs im Ordner bleiben liegen)."""
    from homeassistant.helpers.storage import Store  # noqa: PLC0415

    from .const import SPEICHER_VERSION  # noqa: PLC0415

    await Store(hass, SPEICHER_VERSION, f"{DOMAIN}.{entry.entry_id}").async_remove()


async def _optionen_geaendert(hass: HomeAssistant, entry: KKConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def _karte_anmelden(hass: HomeAssistant) -> None:
    """Karte ausliefern und auf allen Dashboards laden (keine Dashboard-Ressource nötig)."""
    merker = hass.data.setdefault(DOMAIN, {})
    if not merker.get("statisch"):
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), True)]
        )
        merker["statisch"] = True
    frontend.add_extra_js_url(hass, KARTE_URL)
    merker["karte"] = True


def _karte_abmelden(hass: HomeAssistant) -> None:
    merker = hass.data.setdefault(DOMAIN, {})
    if merker.pop("karte", False):
        frontend.remove_extra_js_url(hass, KARTE_URL)
