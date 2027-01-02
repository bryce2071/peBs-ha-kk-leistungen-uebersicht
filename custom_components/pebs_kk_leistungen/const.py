"""Konstanten von peBs Krankenkassenleistungen."""

from __future__ import annotations

DOMAIN = "pebs_kk_leistungen"
NAME = "peBs Krankenkassenleistungen"
VERSION = "1.26.1"
REPO = "https://github.com/bryce2071/peBs-ha-kk-leistungen-uebersicht"

# Karte (wird von der Integration ausgeliefert und auf allen Dashboards geladen)
STATIC_URL = "/pebs_kk_leistungen_dateien"
KARTE_DATEI = "pebs-kk-leistungen-karte.js"
KARTE_URL = f"{STATIC_URL}/{KARTE_DATEI}?v={VERSION}"
HOCHLADEN_URL = "/api/pebs_kk_leistungen/hochladen"
DATEI_URL = "/api/pebs_kk_leistungen/datei"
DOKUMENT_URL = "/api/pebs_kk_leistungen/dokument"  # ab 1.14.0: Dokumente ansehen (Hinweise)
WS_DATEN = f"{DOMAIN}/daten"
WS_ABO = f"{DOMAIN}/abonnieren"

SIGNAL_NEU = f"{DOMAIN}_neu"
SPEICHER_VERSION = 1
# Ändert sich das Auslesen so, dass alte Ergebnisse falsch wären: erhöhen – dann wird alles neu gelesen
LESER_VERSION = 10
START_VERZOEGERUNG_S = 120
ORDNER = "pebs_kk_leistungen"  # im Konfigurationsordner: hochgeladene und abgelegte PDFs
MAX_DATEI_BYTES = 15 * 1024 * 1024  # Home Assistant nimmt höchstens 16 MB je Anfrage an

# Einstellungen
CONF_KASSE = "kasse"
CONF_KASSE_MUSTER = "kasse_muster"
CONF_MAIL_DOMAINS = "mail_domains"
CONF_PERSONEN = "personen"
CONF_NUR_ADMINS = "nur_admins"
CONF_PAPERLESS = "paperless_eintrag"
CONF_PAPERLESS_SUCHE = "paperless_suche"
CONF_WEBDAV = "webdav_eintrag"
CONF_DRIVE_ORDNER = "drive_ordner"
CONF_IMAP = "imap_eintrag"
CONF_INTERVALL = "intervall_stunden"
CONF_LAND = "bundesland"
CONF_RECHERCHE = "recherche"
CONF_KI = "ki_aufgabe"
CONF_KI_MAX = "ki_max"

KEIN = "keiner"
# Volltextsuche (Whoosh) nach den Unterlagen mit Leistungen
PAPERLESS_SUCHE = (
    "leistungsauskunft OR patientenquittung OR medikationsliste OR \"erhaltene leistungen\" OR leistungsdaten OR "
    "abrechnungsdaten OR leistungsübersicht"
)

STANDARD = {
    CONF_KASSE: "DAK-Gesundheit",
    CONF_KASSE_MUSTER: "DAK",
    CONF_MAIL_DOMAINS: "dak.de, bitmarck.de",
    CONF_PERSONEN: [],
    CONF_NUR_ADMINS: True,
    CONF_PAPERLESS: "",
    CONF_PAPERLESS_SUCHE: PAPERLESS_SUCHE,
    CONF_WEBDAV: "",
    CONF_DRIVE_ORDNER: "",
    CONF_IMAP: "",
    CONF_INTERVALL: 24,
    CONF_LAND: "BW",
    CONF_KI: "",
    CONF_KI_MAX: 15,
}

# Dienste
DIENST_AKTUALISIEREN = "aktualisieren"
DIENST_NEU_EINLESEN = "neu_einlesen"
DIENST_DATEN = "daten"
DIENST_DIAGNOSE = "diagnose"
DIENST_PROBELAUF = "probelauf"
DIENST_DATEI = "datei_importieren"
DIENST_PERSON = "person_speichern"
DIENST_MEDIKAMENT = "medikament_speichern"
DIENST_ERKRANKUNG = "erkrankung_speichern"
DIENST_KOMMUNIKATION = "kommunikation_speichern"
DIENST_KOMMUNIKATION_LOESCHEN = "kommunikation_loeschen"
DIENST_DOKUMENT_ENTFERNEN = "dokument_entfernen"
DIENST_DOKUMENT_PERSON = "dokument_zuordnen"
DIENST_KRANKMELDUNG = "krankmeldung_speichern"
DIENST_KRANKMELDUNG_LOESCHEN = "krankmeldung_loeschen"
DIENST_AN_PAPERLESS = "an_paperless_senden"
DIENST_ZZ_JAHR = "zuzahlung_jahr_speichern"
DIENST_ZZ_BELEG = "zuzahlung_beleg_speichern"
DIENST_ZZ_BELEG_LOESCHEN = "zuzahlung_beleg_loeschen"
# ab 1.14.0: Hinweise abhaken (Zustände wie „Zu tun“ im peBs Assistenten); eintrag_erledigt ruft der peBs Assistent
# auf, wenn Claude einen Hinweis laut Rückfrage abhakt
DIENST_HINWEIS_ANTWORT = "hinweis_antwort"
DIENST_ASSISTENT_OFFEN = "assistent_offen"  # ab 1.21.0: Hinweise für „Zu entscheiden“ im peBs Assistenten
DIENST_ASSISTENT_ENTSCHEIDEN = "assistent_entscheiden"  # ab 1.21.0: Antwort von dort
DIENST_EINTRAG_ERLEDIGT = "eintrag_erledigt"
DIENST_VERBUND_KORREKTUR = "verbund_korrektur"  # ab 1.16.0: Dokument zurücknehmen und wieder zählen
DIENST_VERBUND_DOKUMENTE = "verbund_dokumente"  # ab 1.15.0: wo liegt ein Dokument hier (nur Bereich, nur Antwort)

# Paperless, WebDAV, IMAP
PAPERLESS_DOMAIN = "paperless_ngx"
WEBDAV_DOMAIN = "webdav"
IMAP_DOMAIN = "imap"
PAPERLESS_SEITE = 100
PAPERLESS_MAX = 400
DRIVE_MAX_DATEIEN = 400

# Lange Läufe zwischendurch speichern (je so viele neu gelesene Dokumente), damit ein Neustart den Fortschritt nicht verliert
ZWISCHENSPEICHERN_JE = 10
DRIVE_TIEFE = 4
# Themen in peBs Ordnerstruktur (Dienst „ablageorte“), deren Ordner diese Integration in Synology Drive liest
DRIVE_THEMEN = ["gesundheit", "versicherungen/kranken"]
IMAP_MAX_NEU = 150
ZEITLIMIT_S = 90
