"""Einrichtung und Optionen: Krankenkasse und Personen, Quellen (Paperless, Synology Drive, Mails), Recherche."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .const import (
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
    IMAP_DOMAIN,
    KEIN,
    NAME,
    PAPERLESS_DOMAIN,
    STANDARD,
    WEBDAV_DOMAIN,
)
from .kalender import LAENDER

KASSE = (CONF_KASSE, CONF_KASSE_MUSTER, CONF_MAIL_DOMAINS, CONF_PERSONEN, CONF_LAND, CONF_NUR_ADMINS)
QUELLEN = (CONF_PAPERLESS, CONF_PAPERLESS_SUCHE, CONF_WEBDAV, CONF_DRIVE_ORDNER, CONF_IMAP, CONF_INTERVALL)
RECHERCHE = (CONF_RECHERCHE, CONF_KI, CONF_KI_MAX)
ZAHLEN = {CONF_INTERVALL: (1, 168, "h"), CONF_KI_MAX: (0, 100, None)}


def _eintraege(hass: HomeAssistant, domain: str) -> list[selector.SelectOptionDict]:
    optionen = [selector.SelectOptionDict(value=e.entry_id, label=e.title or domain)
                for e in hass.config_entries.async_entries(domain)]
    return [selector.SelectOptionDict(value="", label="automatisch"), *optionen,
            selector.SelectOptionDict(value=KEIN, label="nicht verwenden")]


def vorschlaege(hass: HomeAssistant) -> dict[str, Any]:
    personen = hass.states.async_entity_ids("person")
    return {CONF_PERSONEN: sorted(personen)} if personen else {}


def _schema(hass: HomeAssistant, felder: tuple[str, ...], werte: dict[str, Any]) -> vol.Schema:
    s: dict[Any, Any] = {}
    for f in felder:
        standard = werte.get(f, STANDARD.get(f))
        if f == CONF_KI and not hass.states.async_entity_ids("ai_task"):
            continue  # ohne KI-Aufgabe in Home Assistant gäbe es nichts zu wählen
        if f == CONF_RECHERCHE and CONF_RECHERCHE not in werte:
            standard = bool(werte.get(CONF_KI))  # noch nicht gespeichert: an, wenn früher eine KI-Aufgabe gewählt war
        if f == CONF_PERSONEN:
            sel = selector.EntitySelector(selector.EntitySelectorConfig(domain="person", multiple=True))
        elif f in (CONF_NUR_ADMINS, CONF_RECHERCHE):
            sel = selector.BooleanSelector()
        elif f == CONF_LAND:
            sel = selector.SelectSelector(selector.SelectSelectorConfig(
                options=[selector.SelectOptionDict(value=k, label=v) for k, v in LAENDER.items()],
                mode=selector.SelectSelectorMode.DROPDOWN))
        elif f in ZAHLEN:
            mini, maxi, einheit = ZAHLEN[f]
            konfig = selector.NumberSelectorConfig(min=mini, max=maxi, step=1, mode=selector.NumberSelectorMode.BOX)
            if einheit:  # None ist für die Einheit nicht erlaubt – dann bricht die Einrichtung ab
                konfig["unit_of_measurement"] = einheit
            sel = selector.NumberSelector(konfig)
        elif f in (CONF_PAPERLESS, CONF_WEBDAV, CONF_IMAP):
            domain = {CONF_PAPERLESS: PAPERLESS_DOMAIN, CONF_WEBDAV: WEBDAV_DOMAIN, CONF_IMAP: IMAP_DOMAIN}[f]
            sel = selector.SelectSelector(selector.SelectSelectorConfig(options=_eintraege(hass, domain),
                                                                        mode=selector.SelectSelectorMode.DROPDOWN))
        elif f == CONF_KI:
            sel = selector.EntitySelector(selector.EntitySelectorConfig(domain="ai_task"))
        else:
            sel = selector.TextSelector(selector.TextSelectorConfig(multiline=f in (CONF_PAPERLESS_SUCHE,
                                                                                     CONF_DRIVE_ORDNER)))
        if f == CONF_KI and not standard:
            s[vol.Optional(f)] = sel
        else:
            s[vol.Optional(f, default=standard if standard is not None else "")] = sel
    return vol.Schema(s)


def _bereinigen(felder: tuple[str, ...], eingabe: dict[str, Any], alt: dict[str, Any]) -> dict[str, Any]:
    aus = dict(alt)
    for f in felder:
        wert = eingabe.get(f)
        if f in ZAHLEN:
            aus[f] = int(wert if wert not in (None, "") else STANDARD[f])
        elif f == CONF_PERSONEN:
            aus[f] = list(wert or [])
        elif f in (CONF_NUR_ADMINS, CONF_RECHERCHE):
            aus[f] = bool(wert)
        elif f == CONF_LAND:
            aus[f] = wert if wert in LAENDER else STANDARD[CONF_LAND]
        else:
            aus[f] = (wert or "").strip() if isinstance(wert, str) else (wert or "")
    return aus


class KKLeistungenConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._daten: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        werte = {**STANDARD, **vorschlaege(self.hass)}
        if user_input is not None:
            self._daten = _bereinigen(KASSE, user_input, werte)
            return await self.async_step_quellen()
        return self.async_show_form(step_id="user", data_schema=_schema(self.hass, KASSE, werte))

    async def async_step_quellen(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._daten = _bereinigen(QUELLEN, user_input, self._daten)
            return await self.async_step_recherche()
        return self.async_show_form(step_id="quellen", data_schema=_schema(self.hass, QUELLEN, self._daten))

    async def async_step_recherche(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            daten = _bereinigen(RECHERCHE, user_input, self._daten)
            return self.async_create_entry(title=NAME, data={}, options=daten)
        return self.async_show_form(step_id="recherche", data_schema=_schema(self.hass, RECHERCHE, self._daten))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return KKLeistungenOptionsFlow()


class KKLeistungenOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="init", menu_options=["kasse", "quellen", "recherche"])

    async def _abschnitt(self, name: str, felder: tuple[str, ...], user_input: dict[str, Any] | None
                         ) -> ConfigFlowResult:
        alt = {**STANDARD, **(self.config_entry.options or {})}
        if user_input is not None:
            if name == "recherche" and CONF_KI not in user_input:
                user_input = {**user_input, CONF_KI: ""}
            return self.async_create_entry(data=_bereinigen(felder, user_input, alt))
        return self.async_show_form(step_id=name, data_schema=_schema(self.hass, felder, alt))

    async def async_step_kasse(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._abschnitt("kasse", KASSE, user_input)

    async def async_step_quellen(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._abschnitt("quellen", QUELLEN, user_input)

    async def async_step_recherche(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._abschnitt("recherche", RECHERCHE, user_input)
