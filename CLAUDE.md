# Hinweise für Claude

## Versionsnummern und Releases

- Jede Änderung an `custom_components/` bekommt eine neue Versionsnummer `x.y.z`: Fehlerbehebung → z, neue Funktion → y, große Umstellung → x.
- Die Nummer steht an diesen Stellen und muss überall gleich sein (der Test `tests/test_paket.py` prüft das):
  - `custom_components/pebs_kk_leistungen/manifest.json` („version“)
  - `custom_components/pebs_kk_leistungen/const.py` (`VERSION`)
  - `custom_components/pebs_kk_leistungen/frontend/pebs-kk-leistungen-karte.js` (`VERSION`)
- Nach dem Push auf `main` legt die Action „Release“ (`.github/workflows/release.yml`) Tag und GitHub-Release mit dieser Nummer an (ohne „v“, z. B. `1.0.0`). Die Commit-Texte seit dem letzten Release werden zu den Release-Notes, die Home Assistant im Update-Dialog zeigt – deshalb als Betreff „x.y.z: Was ist neu“ und darunter kurz auf Deutsch, was sich ändert.
- Ohne neue Nummer gibt es kein Release, und der Marketplace in Home Assistant bietet kein Update an; die Action schlägt dann fehl. Tags und Releases nicht von Hand anlegen oder verschieben.
- In Home Assistant installieren: warten, bis GitHub das Release in der Liste zeigt (`gh api repos/bryce2071/peBs-ha-kk-leistungen-uebersicht/releases --jq '.[0].tag_name'`), dann im Marketplace `update_information` und `download` für dieses Repo, danach Home Assistant neu starten.

## Datenschutz (Gesundheitsdaten!)

- Das Repo ist öffentlich: keine echten Namen, Versichertennummern, Diagnosen, Medikamente, Praxen, Adressen, Nummern oder Dokumenttexte in Code, Tests, Kommentaren oder Commits – auch nicht „anonymisiert“ nachgebaut. Beispiele in `tests/beispiele.py` sind frei erfunden.
- Echte Dokumente nur in Home Assistant prüfen und dabei nur Zählwerte ansehen (Dienst `pebs_kk_leistungen.diagnose`, Diagnosedaten der Integration); Inhalte nicht in den Chat übernehmen.
- Die Integration liest nur (Paperless, WebDAV, IMAP mit `readonly`/`BODY.PEEK`) und speichert keine Zugangsdaten. Nachschlagen (Wikipedia, KI-Aufgabe) nur nach Einschalten und nur mit dem Handelsnamen. Sensoren und Kalender zeigen Namen von Medikamenten, Ärzten und Diagnosen nur, wenn „nur Administratoren“ ausgeschaltet ist.

## Aufbau

- Reine Logik ohne Home Assistant (testbar mit `python -m pytest tests`): `pdf_lesen.py` (Textstücke mit Position), `zellen.py` (Datum, Zellen, Leistungserbringer, Diagnosen, Codes, Wirkstärke, Dosierung), `leistungsauskunft.py` (Spalten über Positionen, sonst Textweg), `patientenquittung.py`, `medikationsliste.py`, `krankmeldung.py`, `erkennen.py` (welches Dokument), `kommunikation.py` (Grund, Richtung, Kanal), `kalender.py` (Feiertage, Arbeitstage, Einträge des Kalenders „Gesundheit“), `auswertung.py` (Zusammenführen, Medikamente mit Dosisänderungen, Erkrankungen, Ärzte, Zahn-Bonus, Kosten, Krankmeldungen, Hinweise), `wissen.py` (Wirkstoffliste, ICD-Kapitel, Fachgruppen, Hilfsmittelgruppen, Quellen mit Stand), `nachschlagen.py` (unbekannte Mittel bei Wikipedia oder per KI-Aufgabe nachschlagen), `zuzahlung.py`
  (Belastungsgrenze je Jahr für den Haushalt, anrechenbare Zuzahlungen, Doppelte zwischen Kassendaten und eigenen
  Belegen, Zuzahlung aus Preis/Tagen, Frist, Schätzung, Hinweise; Werte je Jahr und Regeln mit Quelle in `wissen.py`:
  `ZUZAHLUNG_WERTE`, `ZUZAHLUNG_REGELN` – jedes Jahr um die neuen Werte ergänzen, 2027 Kinder-Wert vorbehaltlich).
- Home-Assistant-Teil: `koordinator.py` (Abläufe, Speicher, Personen, Dienste), `quellen.py` (Ordner, Paperless, WebDAV, IMAP), `__init__.py` (Dienste, Websocket `pebs_kk_leistungen/daten` und `/abonnieren`, Hochladen), `config_flow.py`, `sensor.py`, `button.py`, `calendar.py`, `diagnostics.py`, Karte in `frontend/`.
- Drive-Ordner ab 1.8.0 zentral: `ablageorte.py` (gleiche Datei in peBs Kontoauszüge, Versicherungen und Strom & Wasser
  – dort mitziehen) fragt `pebs_ordnerstruktur.ablageorte` nach den Ordnern der Themen in `const.DRIVE_THEMEN`;
  eingetragene Ordner kommen dazu, die eigene Namenssuche nur ohne beides. `quellen.webdav_liste` überspringt fehlende
  Ordner (`fehlend`) – Fehler erst, wenn keiner da ist.
- `tests/ha_attrappe.py` bildet die genutzten Home-Assistant-Schnittstellen nach, damit `koordinator.py` ohne Home Assistant getestet werden kann.
- Ändert sich das Auslesen so, dass alte Ergebnisse falsch wären: `LESER_VERSION` in `const.py` erhöhen – dann werden alle Dokumente neu gelesen.
- Angaben in `wissen.py` (Anwendungen, Zuschüsse, Fristen) immer mit Quelle und Stand pflegen; Texte sachlich, keine Therapie- oder Dosierungsempfehlungen.
- Diagramme in der Karte: feste Farbe je Bereich (`BEREICH_REIHE`), Tooltip und Tabellenansicht zu jedem Diagramm, eine Y-Achse.

## Position halten (gemeinsamer Baustein)

- `PebsPosition` steht vor den übrigen gemeinsamen Bausteinen und ist in allen peBs-Karten gleich (zuletzt aus peBs
  Kostenaufstellung 1.6.0) – Änderungen in allen Karten mitziehen. Eingebunden mit `PebsPosition.anbinden(this.shadowRoot)`
  direkt nach `attachShadow`: Was angetippt wurde, bleibt beim Neuzeichnen an seiner Stelle (verschwindet es, rückt das
  Nächste nach); ohne Tippen bleibt stehen, was oben im Bild ist. Eigenes Rollen, Mausrad, Tasten und eine Größenänderung
  des Bildes (Handy-Tastatur) beenden den Halt.
- Von selbst rollt die Karte nur über `PebsPosition.zeigen(el)`: nur so weit, dass der Anfang zu sehen ist
  (`{ ganz: true }`: das ganze Element, wenn es passt) – kein `scrollIntoView` mit `block: "start"`/`"center"`, nie von
  selbst ganz nach oben. `{ oben: true }` nur für Sprünge aus einer anderen Karte (Link mit Parameter).

## peBs-Verbund (ab 1.13.0)

- Zentrale im peBs Assistenten (ab 1.69.0, Beschreibung dort in `docs/verbund.md`). Gesundheitsdaten gehen nicht an
  andere Integrationen: kein `verbund_suchen`, keine eigenen Einträge. Karte: gemeinsamer Baustein `PebsVerbund` (gleich
  in allen peBs-Karten, nach „Weitergeben“), `_verbundHtml(id, bezuege)` unter jedem Hinweis (`hinweis:<id>`) und jedem
  Dokument (`dok:<key>`; Bezug nur der Schlüssel `paperless:<Kennung>` selbst) – Schlüssel aus „Weitergeben“ mit
  derselben id, so zeigt die Zentrale Claude-Fragen und Aufgaben daraus. Hilfe „Wichtig zu wissen“.
