# Hinweise für Claude

**Erster Schritt bei jeder Änderung** (Regel des Nutzers vom 2.1.2027): die Prüfliste durchgehen – `docs/pruefliste.md` im Repo
peBs-ha-assistent. Sind alle festen Regeln in dieser Karte enthalten und richtig umgesetzt, und stimmen die Hilfetexte hinter dem
Fragezeichen noch? Was fehlt oder falsch ist, gleich mit ändern und ihm danach sagen. Schnellprüfung (zeigt nur Abweichungen):
`python werkzeuge/karten_pruefen.py <Repo-Ordner>` im Repo peBs-ha-assistent.

## Versionsnummern und Releases

- Jede Änderung an `custom_components/` bekommt eine neue Versionsnummer `x.y.z`: Fehlerbehebung → z, neue Funktion → y, große Umstellung → x.
- Die Nummer steht an diesen Stellen und muss überall gleich sein (der Test `tests/test_paket.py` prüft das):
  - `custom_components/pebs_kk_leistungen/manifest.json` („version“)
  - `custom_components/pebs_kk_leistungen/const.py` (`VERSION`)
  - `custom_components/pebs_kk_leistungen/frontend/pebs-kk-leistungen-karte.js` (`VERSION`)
- Nach dem Push auf `main` legt die Action „Release“ (`.github/workflows/release.yml`) Tag und GitHub-Release mit dieser Nummer an (ohne „v“, z. B. `1.0.0`). Die Commit-Texte seit dem letzten Release werden zu den Release-Notes, die Home Assistant im Update-Dialog zeigt – deshalb als Betreff „x.y.z: Was ist neu“ und darunter kurz auf Deutsch, was sich ändert.
- Ohne neue Nummer gibt es kein Release, und der Marketplace in Home Assistant bietet kein Update an; die Action schlägt dann fehl. Tags und Releases nicht von Hand anlegen oder verschieben.
- In Home Assistant installieren: warten, bis GitHub das Release in der Liste zeigt (`gh api repos/bryce2071/peBs-ha-kk-leistungen-uebersicht/releases --jq '.[0].tag_name'`), dann im Marketplace `update_information` und `download` für dieses Repo. Den Neustart nie selbst auslösen, sondern in die Neustart-Zentrale eintragen (`pebs_logs_auswertung.neustart`: vor der Installation `aktion: arbeite`, danach `aktion: wunsch`; Regel seit 29.12.2026).

## Erklärungen in der Karte

- Jede neue oder geänderte Funktion auch in den zugeklappten Erklärungen der Karte beschreiben – „Wichtig zu wissen“ (`_hilfeAllgemein`, nach den Personen) und „So funktioniert's“ des betroffenen Reiters (`_hilfeTab`, Schlüssel = Reiter) –, damit man sie später nachlesen kann. Beim Drucken sind sie ausgeblendet.
- Auf jeder beteiligten Seite: Nutzt eine Funktion eine andere peBs-Integration (z. B. Hochladen über den peBs Assistenten), auch dort in deren Karte erklären.
- Seit 1.20.0 stehen alle Erklärungen nur noch hinter dem Fragezeichen über der Karte (siehe „Fragezeichen und Zahnrad“) – nicht wieder in den Reiter bauen.
- Baustein `_hilfe(key, titel, punkte, nachsatz)`: `<details class="pebs-hilfe" data-hilfe="…">`, leere Punkte fallen weg; Aufgeklapptes bleibt beim Neuzeichnen offen (`_hilfeOffen`). Eingebaut am 7.12.2026 (1.1.0).

## Datenschutz (Gesundheitsdaten!)

- Das Repo ist öffentlich: keine echten Namen, Versichertennummern, Diagnosen, Medikamente, Praxen, Adressen, Nummern oder Dokumenttexte in Code, Tests, Kommentaren oder Commits – auch nicht „anonymisiert“ nachgebaut. Beispiele in `tests/beispiele.py` sind frei erfunden.
- Echte Dokumente nur in Home Assistant prüfen und dabei nur Zählwerte ansehen (Dienst `pebs_kk_leistungen.diagnose`, Diagnosedaten der Integration); Inhalte nicht in den Chat übernehmen.
- Die Integration liest nur (Paperless, WebDAV, IMAP mit `readonly`/`BODY.PEEK`) und speichert keine Zugangsdaten. Nachschlagen (Wikipedia, KI-Aufgabe) nur nach Einschalten und nur mit dem Handelsnamen. Sensoren und Kalender zeigen Namen von Medikamenten, Ärzten und Diagnosen nur, wenn „nur Administratoren“ ausgeschaltet ist.

## Aufbau

- Reine Logik ohne Home Assistant (testbar mit `python -m pytest tests`): `pdf_lesen.py` (Textstücke mit Position), `zellen.py` (Datum, Zellen, Leistungserbringer, Diagnosen, Codes, Wirkstärke, Dosierung), `leistungsauskunft.py` (Spalten über Positionen, sonst Textweg), `patientenquittung.py`, `medikationsliste.py`, `krankmeldung.py`, `erkennen.py` (welches Dokument), `kommunikation.py` (Grund, Richtung, Kanal), `kalender.py` (Feiertage, Arbeitstage, Einträge des Kalenders „Gesundheit“), `auswertung.py` (Zusammenführen, Medikamente mit Dosisänderungen, Erkrankungen, Ärzte, Zahn-Bonus, Kosten, Krankmeldungen, Hinweise), `wissen.py` (Wirkstoffliste, ICD-Kapitel, Fachgruppen, Hilfsmittelgruppen, Quellen mit Stand), `nachschlagen.py` (unbekannte Mittel bei Wikipedia oder per KI-Aufgabe nachschlagen), `zuzahlung.py`
  (Belastungsgrenze je Jahr für den Haushalt, anrechenbare Zuzahlungen, Doppelte zwischen Kassendaten und eigenen
  Belegen, Zuzahlung aus Preis/Tagen, Frist, Schätzung, Hinweise; Werte je Jahr und Regeln mit Quelle in `wissen.py`:
  `ZUZAHLUNG_WERTE`, `ZUZAHLUNG_REGELN` – jedes Jahr um die neuen Werte ergänzen, 2027 Kinder-Wert vorbehaltlich).
- Home-Assistant-Teil: `koordinator.py` (Abläufe, Speicher, Personen, Dienste), `quellen.py` (Ordner, Paperless, WebDAV, IMAP), `__init__.py` (Dienste, Websocket `pebs_kk_leistungen/daten` und `/abonnieren`, Hochladen), `config_flow.py`, `sensor.py`, `button.py`, `calendar.py` (Kalender „Gesundheit“: Einträge einmal je neuem Ergebnis im Hintergrund über `kalender.eintraege`, Termine nur für die gerade gebrauchten – sonst stockt Home Assistant bei einigen tausend Einträgen; seit 1.2.1), `diagnostics.py`, Karte in `frontend/`.
- Drive-Ordner ab 1.8.0 zentral: `ablageorte.py` (gleiche Datei in peBs Kontoauszüge, Versicherungen und Strom & Wasser
  – dort mitziehen) fragt `pebs_ordnerstruktur.ablageorte` nach den Ordnern der Themen in `const.DRIVE_THEMEN`;
  eingetragene Ordner kommen dazu, die eigene Namenssuche nur ohne beides. `quellen.webdav_liste` überspringt fehlende
  Ordner (`fehlend`) – Fehler erst, wenn keiner da ist.
- `tests/ha_attrappe.py` bildet die genutzten Home-Assistant-Schnittstellen nach, damit `koordinator.py` ohne Home Assistant getestet werden kann.
- Ändert sich das Auslesen so, dass alte Ergebnisse falsch wären: `LESER_VERSION` in `const.py` erhöhen – dann werden alle Dokumente neu gelesen.
- Angaben in `wissen.py` (Anwendungen, Zuschüsse, Fristen) immer mit Quelle und Stand pflegen; Texte sachlich, keine Therapie- oder Dosierungsempfehlungen.
- Diagramme in der Karte: feste Farbe je Bereich (`BEREICH_REIHE`), Tooltip und Tabellenansicht zu jedem Diagramm, eine Y-Achse.

## Leistungsauskunft auslesen (1.0.5–1.0.8, gebaut am 5./6.12.2026)

- `erkennen.py` liest eine Leistungsauskunft immer auf beiden Wegen: über die Lage der Textstücke
  (`pdf_lesen.seiten` → `leistungsauskunft.aus_seiten`) und über den reinen Text (Textweg). `leistungsauskunft.abgleich`
  vergleicht beide; sind die Positionen unsicher, gilt der Textweg (die Statistik zu Kopf und Aufbau bleibt erhalten).
- Zweiter Versuch nur bei Bedarf: Fließen Zellen ineinander (`erkennen._zellen_fliessen`: Abgleich schlecht oder mehr als
  3 % überlange Zellen), liest `pdf_lesen.seiten(pdf, trennen=True)` noch einmal – `_stuecke_trennen` setzt dafür nach
  jedem Positionierbefehl ein neutrales `cm`, damit pypdf jeden Textbefehl einzeln meldet (nur bei im Schnitt mindestens
  3 Zeichen je Textbefehl). `_besser` wählt das Ergebnis. Nicht als ersten Weg nehmen: In 1.0.7 brach das die Erkennung
  (behoben in 1.0.8).
- Spaltenkopf: `_kopf_aus` erst streng, dann locker (`_spaltenkopf`); Köpfe mit unbrauchbaren x-Positionen werden
  verworfen, `_an_daten_ausrichten` rückt die Spalten auf die tatsächlichen Positionen der Daten. Neue Überschriften in
  `SPALTEN` bzw. `ZWEITE_SPALTE` ergänzen (z. B. Verordnungsdatum → `verordnet`, „Leistungs-/Behandlungszeitraum“).
- pypdf-Versionen verhalten sich verschieden: Home Assistant bringt pypdf 5.4 mit, die GitHub-Prüfung installiert 7.x.
  Bis 6.x meldet `visitor_text` nach manchen Befehlen die Position des vorigen Stücks (Überschriften landeten bei x = 0
  bzw. am Seitenende). `_Besucher` korrigiert das: `nachher` merkt sich nach jedem Textbefehl die „erste“ Position,
  `text` setzt sie beim nächsten Stück ein (Zähler `korrigiert`). Doppelte Stücke aus Formular-XObjects verwirft der
  Leser nur bis 6.x (`doppelt_moeglich = _pypdf_hauptversion() < 7`). Tests deshalb nicht vom genauen Leerzeichen-Text
  abhängig machen (ohne Leerzeichen vergleichen) und vor dem Push mit pypdf 5.4 und 7.x laufen lassen.
- Erkennung ohne Leerzeichen: `ist_leistungsauskunft` und `KENNUNG` vergleichen den Text ohne Leerzeichen (gesperrte
  Überschriften).
- `auswertung._kategorie_name` muss ohne Texte auskommen (gibt dann den ICD-Dreisteller zurück) – fehlte das, brach in
  1.0.7 die ganze Auswertung ab.
- Mehrere Leistungsauskünfte: Jede enthält alle Leistungen ihres Zeitraums. Der Koordinator gibt jeder Zeile
  `dok_von`/`dok_bis` mit, `auswertung._nach_abdeckung` nimmt je Tag die Auskunft mit der besten Abdeckung – Doppelte aus
  überlappenden Auskünften fallen so weg (README „So wird gerechnet“).
- Diagnosedaten nur als Zählwerte (`erkennen.statistik_ohne_inhalt`): `positionen_info` (pypdf, formulare,
  doppelt_verworfen, mehrzeilig, position_korrigiert, getrennt, kopf_erkannt/ergaenzt/teilweise), `abgleich`, `koepfe`,
  `kopf_ergaenzt`, `kopf_ausgerichtet`, `aufbau`, `positionen_verworfen`, `getrennt_versucht`/`getrennt_gewaehlt`.
- Testbeispiele (`tests/beispiele.py`, frei erfunden): `leistungsauskunft_pdf(stil=spalten|zeilen|zellen|formulare,
  kopf=gleich|versetzt|eingerueckt, titel_einzeln=…)`.

## Medikamente nachschlagen (ab 1.0.9, gebaut am 6.12.2026)

- Wunsch des Nutzers (6.12.2026): Die Auswahl des KI-Dienstes zeigte nur „keine Dienste vorhanden“ (sein Home Assistant
  hat keine KI-Aufgabe) – er wollte einen einfachen Schalter zum Ein- und Ausschalten.
- Optionen, Schritt „Recherche“ (`config_flow.RECHERCHE`): Schalter `CONF_RECHERCHE` „Unbekannte Medikamente
  nachschlagen“ (ohne gespeicherten Wert an, wenn früher ein KI-Dienst gewählt war), `CONF_KI` „KI-Dienst statt Wikipedia
  (optional)“ – nur sichtbar, wenn `hass.states.async_entity_ids("ai_task")` etwas liefert –, `CONF_KI_MAX` „Höchstens
  je Durchlauf“.
- `koordinator._recherche_art()`: `""` = aus; `"ki"`, wenn eine vorhandene KI-Aufgabe gewählt ist und
  `ai_task.generate_data` existiert; sonst `"wikipedia"`. `_ki_recherche` schlägt nur den Handelsnamen nach – Wikipedia
  über `nachschlagen.wikipedia` (REST `page/summary`, `_abrufen` mit User-Agent
  `peBs-Krankenkassenleistungen/<VERSION> (+Repo)`, 15 s). Ergebnisse in `self.daten["ki"]` je Mittel (`name`, `quelle`,
  `zeit`, `gefunden`, `wirkstoff`, `gruppe`, `anwendung`, `url`, `bekannt`); nicht Gefundenes erst nach
  `NOCHMAL_NACH_TAGEN` (30) erneut (`_veraltet`).
- `nachschlagen.py`: `suchbegriffe` (Name ohne Stärke und Form), `erster_satz` (bis 240 Zeichen), `auswerten` (Antwort
  der KI-Aufgabe).
- `auswertung._mittel_info`: Schlüssel = erstes Wort mit mindestens zwei Buchstaben (sonst `p:`); `eingaben["zuordnung"]`
  ordnet nachgeschlagene Handelsnamen einem bekannten Wirkstoff (`w:…`) zu; `anwendung_quelle` „wikipedia“ bzw. „ki“ und
  `anwendung_url` – die Karte zeigt „laut Wikipedia“ mit Link (nur https). `zellen.arzneimittel` schneidet führende
  Nicht-Buchstaben ab (`_NAME_ANFANG`).
- Diagnose (`pebs_kk_leistungen.diagnose`): `recherche` mit `art`, `nachgeschlagen`, `gefunden`, `wirkstoff_bekannt` –
  nur Zählwerte.
- Stand 12/2026: Der Nutzer zahlt vorerst nichts extra für eine KI in Home Assistant, die Recherche läuft also über
  Wikipedia. Bei Änderungen auch die README („Datenschutz“, „Installation“ → Recherche) und die zugeklappten
  Erklärungen anpassen.

## Krankmeldungen (ab 1.9.0)

- Wunsch des Nutzers (13.12.2026): dieselbe AU aus mehreren Dokumenten nur einmal zählen, Schreiben der Kasse nicht
  als Krankmeldung werten, ein Zeitraum im Dateinamen hat Vorrang. Erklärt zugeklappt unter „So funktioniert's“ im
  Reiter Krankmeldungen (`_hilfeTab`, Schlüssel `krankmeldungen`) und im README („So wird gerechnet“).
- Quelle: nur AU-Dokumente (Muster 1, Ausdruck der eAU, Listen von AU-Zeiten) aus Paperless (Volltextsuche
  `quellen._AU_SUCHE`, Titel mit „AU“), Drive, Mail-Anhängen, Uploads – und eigene Einträge (`krankmeldung_speichern`).
  Die Leistungsauskunft bzw. die Abrechnungsdaten in der ePA enthalten keine AU-Zeiten; dort nicht suchen. Vollständig
  hat die eAUs nur die Kasse (bei der DAK in deren App unter „Meine Krankmeldungen“, Stand 12/2026); eine Liste von
  AU-Zeiten liest `lesen` als `au_liste`.
- Auslesen (`krankmeldung.py`): `ist_krankmeldung` nimmt zuerst Listen (`_ist_liste`: `_LISTE` und ein `_PAAR`), dann
  schließt `ist_schreiben` Briefe aus – Anrede/Grußformel (`_ANREDE`) oder ein Titel wie „Informationen“/„Krankengeld“
  (`_TITEL_SCHREIBEN`, ohne „AU“/„Krankmeldung“ im Titel), aber keine Felder des Vordrucks (`_VORDRUCK`: „Krankenkasse
  bzw. Kostenträger“, „voraussichtlich arbeitsunfähig“, „festgestellt am <Datum>“, „Ausfertigung …“). Solche Briefe
  werden `sonstiges` und als Brief der Kasse zur Kommunikation. `titel_zeitraum` erkennt nur ausdrückliche Zeiträume
  („JJJJ-MM-TT bis JJJJ-MM-TT“, „… bis TT“, „… bis MM-TT“, „TT.MM.JJJJ - TT.MM.JJJJ“); ein einzelnes Datum,
  „JJJJ-MM-TT HH-MM“ (Scan-Zeitpunkt) oder „ - 2“ (Kopie) zählen nicht. In `lesen` gilt der Zeitraum aus dem Titel vor
  dem Text: `zeitraum_aus: "dateiname"`, `unsicher: False`, abweichend Gelesenes steht in `zeitraum_text`. Ändert sich
  hier etwas, `LESER_VERSION` erhöhen (mit 1.9.0 auf 9).
- Zusammenfassen (`auswertung.krankmeldungen_zusammenfassen`, in `auswerten` vor dem Aufteilen je Person und noch
  einmal in `krankmeldungen_bilden`; mehrfach aufgerufen ändert sich nichts): gleiche Person und gleicher Zeitraum =
  eine Bescheinigung. Eine Kopie ohne Person übernimmt die Person, wenn genau eine Person diesen Zeitraum hat, sonst
  bleibt sie ohne. Die Hauptkopie wählt `_beleg_rang` (sicher gelesen, mit Person, eigener Eintrag, mit Diagnosen, mit
  Art); alle Kopien stehen in `belege` (`_beleg`: id, dok, titel, url, quelle, manuell), `doppelt` = zusätzliche;
  Diagnosen vereinigt (höchstens 6), art/festgestellt/notiz ergänzt, `arbeitsunfall`, wenn eine Kopie es hat.
- Zählen (`krankmeldungen_bilden`): Tage je Person als Menge – jeder Tag zählt je Person einmal (Jahre, Monate,
  gesamt; Arbeitstage über `kalender.ist_arbeitstag`), bei „Alle“ die Summe der Personen-Tage. Zusätzlich in `gesamt`:
  `doppelte_belege`, `ueberlappende_tage`, `ohne_person`, `zeitraum_aus_dateiname`. Fälle wie bisher je Person.
- Personen: Krankmeldungen ohne Person zählen nur bei „Alle“. Zuordnen je Dokument mit dem Dienst `dokument_zuordnen`
  (`eingaben.dokument_person`, bleibt beim Neueinlesen). Der Koordinator gibt jeder Krankmeldung `quelle` mit
  (paperless/drive/mail/datei).
- Diagnose: `krankmeldungen` aus `_km_zaehlwerte` – nur Zahlen (Dokumente, Bescheinigungen, Fälle, Tage, Doppelte,
  Überlappung, ohne Person, aus dem Dateinamen, unsicher, je Jahr Bescheinigungen und Tage). Damit echte Daten prüfen.
- Karte (`_tab_krankmeldungen`): Chips „N Belege · zählt einmal“ und „ohne Person“ (nur bei mehreren Personen), Zeile
  „Zeitraum aus dem Dateinamen – im Text steht …“, „Auch abgelegt als …“ mit Quelle je Beleg, über der Liste die
  Zusammenfassung (doppelte Belege, überlappende Tage, ohne Person – unter „Dokumente“ zuordnen).
- Tests: `tests/test_weitere_formate.py::test_zeitraum_aus_dem_dateinamen` und `::test_schreiben_ist_keine_krankmeldung`,
  `tests/test_auswertung.py::test_doppelte_krankmeldungen_zaehlen_einmal`, `::test_kopie_ohne_person_nur_bei_eindeutigem_original`,
  `::test_kopie_ohne_person_zaehlt_bei_der_person`, Diagnose in `tests/test_koordinator.py`.

## Reiter „Zuzahlungen“ (ab 1.10.0, Erklärung ab 1.10.1)

- Wunsch des Nutzers (16.12.2026): Zuzahlungsbefreiung als eigener Reiter – was nötig ist, Grenzwerte, welche Summen
  zu bilden sind, und die Integration bildet sie selbst. Die Erklärung dazu wollte er zugeklappt im Reiter (1.10.1).
- Rechnen (`zuzahlung.py`, ohne HA): Bruttoeinnahmen des Haushalts (Liste, wird summiert) minus Familienabschläge –
  erster Angehöriger 15 %, jeder weitere 10 % der Bezugsgröße, jedes Kind der Freibetrag je Kind (Kinder nie mit
  15/10 %) –, davon 2 % bzw. 1 % (Haken „chronisch krank“ gilt für den ganzen Haushalt) = Belastungsgrenze.
  Werte je Jahr in `wissen.ZUZAHLUNG_WERTE` (2021–2027, mit Quelle; unbekannte Jahre nehmen die nächstliegenden,
  `geschaetzt`), Zuzahlung je Leistung in `wissen.ZUZAHLUNG_REGELN` (`bis_2026`/`ab_2027`, +50 %),
  `KRANKENHAUS_TAGE_MAX`. Jedes Jahr die neuen Werte ergänzen. 2027: Freibetrag je Kind mit `vorbehalt`
  (Bundesrat 18.12.2026) – nach dem Beschluss prüfen und den Vorbehalt samt Quelle anpassen.
- Zuzahlungen: aus den Kassendaten (`kassen_eintraege`: Zuzahlung bzw. Eigenanteil der Patientenquittung,
  angerechnet nur in den Bereichen aus `BEREICH_ART`: arznei, hilfsmittel, heilmittel, krankenhaus, sonstige –
  Zahnersatz-Eigenanteile und ambulant nicht, mit `grund`) und aus eigenen Belegen. `doppelte_finden`: gleicher
  Betrag, höchstens 7 Tage auseinander, gleiche oder leere Person, passende Art – zählt einmal. Je Jahr wählbar
  (`quelle`): beides, nur Kassendaten, nur Belege.
- Übernahme: Ein Jahr ohne eigene Angaben nimmt den Haushalt vom nächsten eingetragenen Jahr (`uebernommen_aus`),
  Einnahmen nur vom Vorjahr nach vorn (`einnahmen_aus`, Schätzung – Hinweise tragen dann „(Schätzung)“).
- Ergebnis je Jahr: grenze, summe (kasse/belege), status `einnahmen_fehlen|offen|erreicht`, erreicht_am, zu_viel,
  rest, anteil, prognose (laufendes Jahr), frist (31.12. Jahr+4, § 45 SGB I), verjaehrt; ab September steht das
  kommende Jahr mit `schaetzung` (beim Wechsel auf 2027 mal 1,5) und `vorauszahlung_lohnt` da.
- Hinweise (`zuzahlung.hinweise`, gelten für den Haushalt → nur bei Person „alle“, ersetzen dort den alten
  Zuzahlungs-Hinweis): Kennungen `zz:<jahr>:zurueck|erreicht|einnahmen|prognose|voraus`, mit `tab`/`jahr` → Knopf
  „Reiter … öffnen“ in `_hinweis`; keiner mehr, wenn der Antrag beantragt, befreit, erstattet oder Vorauszahlung ist.
- Speicher `daten["zuzahlung"] = {"jahre": {"<jahr>": {...}}, "belege": {"<id>": {...}}}`. Dienste
  `zuzahlung_jahr_speichern` (nur übergebene Felder, `loeschen` setzt das Jahr zurück), `zuzahlung_beleg_speichern`
  (ohne Betrag aus Preis bzw. Tagen ausgerechnet → `berechnet`; ValueError wird zu ServiceValidationError),
  `zuzahlung_beleg_loeschen`. Diagnose nur Zählwerte (`_zz_zaehlwerte`: Jahre, Einträge, Status – keine Beträge).
- Karte: `_tab_zuzahlung` → Jahres-Chips, `_zzErklaert` (zugeklappt „Zuzahlungsbefreiung – kurz erklärt“: Rechnung mit
  Beispiel, Freibetragstabelle aus `werte`, was zählt, Unterlagen, Fristen und Vorauszahlung, ab 2027), `_zzKopf`
  (Fortschrittsbalken), `_zzKacheln`, `_zzRechnung` (Rechenweg mit Quellen und „Weitergeben“), `_zzAufteilung`
  (Monate nach Bereich mit Tabelle, Art, Person), `_zzListe` (alle Einträge, Belege bearbeiten/löschen),
  `_zzHaushaltForm` (je Jahr offen, solange Einnahmen fehlen und das Jahr nicht verjährt ist), `_zzBelegForm`.
  Aufklapp-Zustand in `_zzOffen` (`details[data-zz]`), Beträge in Feldern deutsch (`zahlLesen`, `fmtEingabe`).
  Neue Funktionen auch in der Hilfe „So funktioniert's“ des Reiters (`_hilfeTab`, Schlüssel `zuzahlung`) erklären.
- Tests: `tests/test_zuzahlung.py`, `tests/test_koordinator.py::test_zuzahlungen`. Die Karte mit erfundenen Daten im
  Browser prüfen (Playwright mit Attrappe für `hass`), echte Daten nur über die Zählwerte der Diagnose.

## Position halten (gemeinsamer Baustein)

- `PebsPosition` steht vor den übrigen gemeinsamen Bausteinen und ist in allen peBs-Karten gleich (zuletzt aus peBs
  Kostenaufstellung 1.6.0) – Änderungen in allen Karten mitziehen. Eingebunden mit `PebsPosition.anbinden(this.shadowRoot)`
  direkt nach `attachShadow`: Was angetippt wurde, bleibt beim Neuzeichnen an seiner Stelle (verschwindet es, rückt das
  Nächste nach); ohne Tippen bleibt stehen, was oben im Bild ist. Eigenes Rollen, Mausrad, Tasten und eine Größenänderung
  des Bildes (Handy-Tastatur) beenden den Halt.
- Von selbst rollt die Karte nur über `PebsPosition.zeigen(el)`: nur so weit, dass der Anfang zu sehen ist
  (`{ ganz: true }`: das ganze Element, wenn es passt) – kein `scrollIntoView` mit `block: "start"`/`"center"`, nie von
  selbst ganz nach oben. `{ oben: true }` nur für Sprünge aus einer anderen Karte (Link mit Parameter).
- `PebsPosition` ab 1.14.1: fängt `wurzel.innerHTML = …` ab und hält die Höhe der Karte, bis die neue `ha-card` ihren
  Inhalt zeigt (Lit zeichnet erst im nächsten Microtask – vorher rollte die Seite beim Tippen ganz nach oben); beim
  Tippen gelten zuerst Elemente mit `data-…`/`id`, dann erst Klassen. Gleich in allen peBs-Karten (seit 24.12.2026).

## Mit zwei Fingern zoomen (ab 1.27, gemeinsamer Baustein)

- Wunsch des Nutzers vom 2.1.2027: jede angezeigte oder geöffnete Datei (PDF, Bild, Foto) mit zwei Fingern größer und kleiner
  ziehen – Regel für alle peBs-Karten, auch für neue Stellen, die eine Datei zeigen.
- Baustein `PebsZoom` (steht vor „✕ zum Leeren“, Beschreibung in seinem Kopf) – gleich in Geräteverwaltung, Garantieablaufliste,
  Krankenkassenleistungen, Fahrtenbuch, Hausanalyse, Medikamente (Dexcom-Teil) und News; Änderungen überall mitziehen. Der
  peBs Assistent hat seit 1.120.0 ein eigenes Verfahren (`_fingerZoom`) mit gleichem Verhalten: 50 bis 500 %, knapp neben
  100 % rastet es ein, die Stelle zwischen den Fingern bleibt stehen.
- Hier: Rahmen `.kk-dok-seiten`, Zoom in `c.zoom` (`_dokZu`, `_dokZoomVonHand`).
- Erklärt zugeklappt unter „Wichtig zu wissen“ (Punkt „Mit zwei Fingern zoomen“).

## ✕ zum Leeren (ab 1.6.0, gemeinsamer Baustein)

- Wunsch des Nutzers (8.12.2026): in jedem Eingabe- und Suchfeld ein ✕ zum Löschen des Eingetippten. `PebsLeeren` in
  `custom_components/pebs_kk_leistungen/frontend/pebs-kk-leistungen-karte.js` steht vor „Markieren und kopieren“ und ist in allen peBs-Karten mit Eingabefeldern gleich (am 8.12.2026 in
  14 Repos eingebaut) – Änderungen in allen Karten mitziehen; für neue Karten unverändert aus einer bestehenden nehmen.
  Eingebunden mit `PebsLeeren.anbinden(this.shadowRoot)` direkt nach `new PebsMarkieren(…)`. Neue Felder brauchen nichts: Der Baustein kennzeichnet sie selbst (MutationObserver, Attribut `data-pebs-x`).
- Verhalten: Steht etwas im Feld, zeigt es rechts ein ✕ – in Suchfeldern immer (`type="search"` oder „such“, „search“,
  „filter“ in Name, Klasse, Platzhalter bzw. `data-*` → `data-pebs-x="suche"`), in anderen Feldern nur mit Fokus, am
  Rechner auch beim Darüberfahren. Schmale Felder (unter 110 px, `data-pebs-x-eng`) bekommen ein kleineres ✕,
  mehrzeilige eins oben rechts (links vom Rollbalken). Tipp aufs ✕: Feld leer, `input` sofort, `change` beim Verlassen
  des Felds wie beim Tippen – oder sofort, wenn es nicht ausgewählt war; ein nicht ausgewähltes Suchfeld bekommt dabei
  keinen Fokus (am Handy geht keine Tastatur auf). Strg+Z gleich danach holt den Text zurück.
- Technik: Das ✕ ist ein Hintergrundbild im Feld (kein zusätzliches Element, das Layout bleibt); der Tipp in seinen
  Bereich wird in der Capture-Phase der Wurzel abgefangen (`pointerdown`, `mousedown`, `click`). Felder ohne Platzhalter
  bekommen `placeholder=" "`, damit `:placeholder-shown` „leer“ erkennt.
- Seit 28.12.2026 (Version 1.18.2): Kommt kein `pointerdown` an, prüft `mousedown` den Tipp – am Handy schluckt der
  Griff zum Vergrößern niedriger Textfelder (unten rechts, für Finger rund 30 px groß) sonst die Berührung, nur
  `mousedown` und `click` kommen an. Das betraf vor allem niedrige Textfelder (etwa 2 Zeilen ohne `min-height`).
- Ohne ✕ bleiben Datum und Uhrzeit, Haken, Schieber und Dateiauswahl, schreibgeschützte Felder und Felder mit
  `data-pebs-x="aus"` – für Felder mit eigenem Knopf zum Leeren: die Suche oben (`.suche`, eigener Knopf `data-aktion="suche-leeren"`).
- Erklärt zugeklappt unter „Wichtig zu wissen“ (Punkt „✕ zum Leeren“).

## Hochladen über den peBs Assistenten (ab 1.2.0, gebaut am 7.12.2026)

- Wunsch des Nutzers: Jede Hochladen-Möglichkeit der peBs-Karten springt in den peBs Assistenten, Aufgaben nach dem
  Hochladen werden dort erledigt, immer mit Link zurück. Ist er da (`_assistentDa()`: `window.pebsAssistent` und Dienste
  `pebs_assistent`, nicht `_assistentAus`), führen „Hochladen“ und „AU-Bescheinigung hochladen“ (Aktion `zu-hochladen`)
  sowie in die Ablage gezogene Dateien über `_zumAssistenten(dateien)` zu `window.pebsAssistent.oeffnen` mit
  `ziel: "krankenkasse"`, `zurueck` (diese Seite), `zurueckText` „Zurück zu den Krankenkassenleistungen“ und `herkunft`.
  Der Assistent gibt das Dokument nach Paperless gleich hierher weiter (dort `ZIELE_SOFORT`,
  `posteingang.sofort_weitergeben`).
- Ohne Assistenten (oder wenn der Sprung scheitert) lädt die Karte selbst hoch wie bisher. Ändern sich `oeffnen` oder
  die Upload-Felder im Assistenten, hier mitziehen (README im Repo peBs-ha-assistent, „Für andere peBs-Karten“).

## peBs-Verbund (ab 1.13.0)

- Zentrale im peBs Assistenten (ab 1.69.0, Beschreibung dort in `docs/verbund.md`). Gesundheitsdaten gehen nicht an
  andere Integrationen: kein `verbund_suchen`, keine eigenen Einträge. Karte: gemeinsamer Baustein `PebsVerbund` (gleich
  in allen peBs-Karten, nach „Weitergeben“), `_verbundHtml(id, bezuege)` unter jedem Hinweis (`hinweis:<id>`) und jedem
  Dokument (`dok:<key>`; Bezug nur der Schlüssel `paperless:<Kennung>` selbst) – Schlüssel aus „Weitergeben“ mit
  derselben id, so zeigt die Zentrale Claude-Fragen und Aufgaben daraus. Hilfe „Wichtig zu wissen“.
- Ab 1.14.0 meldet die Integration Antworten auf Hinweise an `pebs_assistent.verbund_status` (nur Prüfsumme,
  neutraler Titel, Schlüssel, Stand – siehe „Hinweise abhaken“) und bietet `eintrag_erledigt` (Claude hakt ab).

- Ab 1.15.0 Dienst `verbund_dokumente` (`koordinator.verbund_dokumente`): für „Verarbeitet und weitergeleitet an“ im peBs
  Assistenten (ab 1.85.0) nur Bereich und Art des Dokuments, sonst nichts. Sprung `?pebs_kk=<Reiter>` (`_sprungLesen`).
  Test: `test_verbund_dokumente_ohne_gesundheitsdaten`.

## Hinweise abhaken (ab 1.14.0)

- Wunsch des Nutzers: Hinweise im Stil der anderen peBs-Integrationen, mit den Antworten von „Zu tun“ im peBs
  Assistenten. Regeln ohne HA in `hinweise.py`: `STATUS`/`ABSCHLUSS`/`STATUS_TEXT` (gleiche Schlüssel und Texte wie
  `logik.AUFGABE_STATUS` im Assistenten – `hat_sich_erledigt` = „nichts zu tun“, `abgelehnt` = „nein – mache ich
  nicht“), `antwort_neu` (Dienst; „spaeter“ = status offen + `spaeter` ab morgen bis `SPAETER_MAX_TAGE`, „offen“ =
  Antwort weg), `stand` (was die Karte zeigt: status mit „spaeter“, offen, zu, wieder, zeit, von, notiz),
  `verbund_status`, `anwenden` (hängt `h["antwort"]` an jeden Hinweis, merkt `gesehen`), `aufraeumen`
  (`VERGESSEN_TAGE`), `ergaenzen` (Details je Kennung: `dokumente`, `buchungen` {titel, filter für
  `pebs_kontoauszuege.buchungen`}, `zahlungen`). Antworten in `daten["antworten"]` je Hinweis-Kennung.
- Jeder Hinweis hat eine feste `id` (`auswertung.hinweise_bilden`, `zuzahlung.hinweise`), nur ASCII (gleicher Schlüssel
  in Karte und Python), Namen von Mitteln/Diagnosen nur als `hinweise.kennung`. Ändert sich die Sache, ändert sich die
  Kennung bewusst (Datenstand nach elf Monaten `:faellig`, Krankheitsfall `:nahe` → `:ueber`, Bonusheft-Prozente,
  Jahr) – dann kommt ein neuer, offener Hinweis. Neue Hinweise immer mit fester Kennung anlegen.
- `koordinator`: `_hinweise_fertig` am Ende von `_berechnen` (Details, Antworten, `ergebnis["aenderung"]`);
  `async_hinweis_antwort` (Dienst `hinweis_antwort`, Antwort mit `vorher` für „Rückgängig“) und
  `async_eintrag_erledigt` (Dienst `eintrag_erledigt` für den Assistenten, gleiche Felder wie in peBs Kontoauszüge;
  zurück nur, solange `von: claude` und `auftrag` passen) wirken über `_antworten_uebernehmen` ohne neue Auswertung
  (zählt `aenderung` hoch; das Abo der Karte schickt `aenderung` mit, die Karten laden dann neu).
  `_verbund_melden_spaeter` meldet nur, wenn sich der Stand im Verbund ändert (offen | erledigt | ignoriert | spaeter),
  an `pebs_assistent.verbund_status` – Kennung `hinweise.zentrale_id` (Prüfsumme), Titel `ZENTRALE_TITEL`, Schlüssel
  `wg_schluessel(NAME, "hinweis:<id>")` (= `PebsWeitergeben.schluessel`), keine Bezüge. Gesundheitsdaten gehen so nicht
  an andere Integrationen; der Assistent schließt damit Claude-Fragen und Aufgaben aus „Als Aufgabe“.
- Dokumente ansehen: `DokumentAnsicht` (`/api/pebs_kk_leistungen/dokument/<ansicht>`, nur wer die Daten sehen darf),
  `ansicht` = `dok_kennung(key)` je Dokument aus `ANSEHEN` (datei, paperless – Original, sonst Archiv-PDF –, drive).
  Die Karte zeichnet PDFs mit pdf.js aus dem peBs Assistenten (`PDFJS_BASIS` = `/pebs_assistent_dateien/pdfjs/`,
  `PDFJS_STAND` = dessen `PDFJS_VERSION` – ändert der Assistent Pfad oder Version, hier mitziehen; der Name
  `PDFJS_STAND`, weil die Release-Action jedes `…VERSION = "x.y.z"` in der Karte als Versionsnummer liest); ohne ihn „In neuem Fenster
  öffnen“. Links in andere Karten: `orte.finden` (Dashboards nach `custom:pebs-kontoauszuege-karte` bzw.
  `custom:pebs-zahlungen-karte`, `ORTE_S` gemerkt) → `einstellungen.orte`.
- Karte: `_hinweiseHtml` (offene, dann Balken „Zurückgestellt“/„Erledigt“ über `_hBereichHtml`, offen mit
  „… zuklappen“ auch am Ende), `_hinweis` (Kreis `h-haken`, Auswahl `select.st-wahl[data-hinweis]` mit `statusWahl`,
  Formular `_hSpaeterHtml`, Details `_hDetailsHtml` mit `_hDokHtml`/`_hBuchHtml`/`_hZahlHtml`, Weitergeben mit
  `erledigen` nur bei offenen), Aktionen `h-…` in `_hAktion`, Meldung mit „Rückgängig“ (`_meldung(text, {aktion,
  text})`, übersteht das Neuzeichnen), Dokumente `_dokEinsetzen`/`_dokLaden`/`_pdfZeichnen`. Offene Zahlungen liest
  `_hZahlungen` aus dem Sensor „Zu überweisen“ des Assistenten (`attributes.liste`, Wörter `ZAHLUNG_WOERTER` + Kasse).
  Hilfe: „Wichtig zu wissen“ und „So funktioniert's“ (Übersicht). Tests: `tests/test_hinweise.py`,
  `test_hinweis_*`/`test_claude_hakt_hinweis_ab`/`test_dokument_ansehen` (koordinator).

## Zeitgeber erst nach dem Start (ab 1.14.2, gemeinsamer Baustein)

- `nach_start.py` ist in allen Integrationen mit diesem Baustein gleich (Änderungen überall mitziehen): `async_call_later`
  und `async_track_time_interval` von dort statt aus `homeassistant.helpers.event` nehmen – `tests/test_nach_start.py`
  prüft das. Die Zeit läuft erst ab dem fertigen Start. Grund: Home Assistant wartet am Ende des Starts auf alle
  angemeldeten Aufgaben, höchstens 5 Minuten; das Einlesen hielt den Start so lange auf. Auch der erste Lauf beim Start
  gehört dahin – kein `hass.async_create_task` in `async_start`.
  Eingebaut in (Stand 27.12.2026): Assistent, Kostenaufstellung, Versicherungen, Strom & Wasser, Gehaltsabrechnungen,
  Kontoauszüge, Krankenkassenleistungen, Diabetes-Live, Hausanalyse, Garantieablaufliste, Google Play, Laborwerte,
  Einkäufe, Update-Überwachung, Grundlast, YouTube-Serien, FRITZ!Box-Infos, BVB-Infos, Geräteverwaltung. Bewusst nicht:
  YourLoops und Medikamente (Alarme und Erinnerungen sollen nach einem Neustart nicht später kommen), Warmwasser und
  Aquarium (Steuerung), Logs-Auswertung (misst den Start selbst); Fahrtenbuch und Dawarich warten schon selbst mit
  `async_at_started`; die übrigen haben beim Start keine solche Aufgabe.

## Getrennte Verbindungen zur NAS (ab 1.18.1, gemeinsamer Baustein)

- `verbindung.py` ist in peBs Strom & Wasser, Krankenkassenleistungen, Kontoauszüge und Versicherungen gleich (bis auf den
  ersten Satz; Änderungen in allen vier mitziehen). Anlass
  (27.12.2026): Kurz nach dem Start trennte die NAS Verbindungen; aiohttp wiederholt PROPFIND nicht von selbst, und
  `aiohttp.ClientError` ist kein `OSError` – die Drive-Ordner blieben bis zum nächsten Zeitplan ungelesen.
- `@nochmal` an jedem lesenden Abruf in `quellen.py` (neue ebenso): bis zu drei Versuche (`PAUSEN_S`), dann
  `Verbindungsfehler` (ein `OSError`). Nie an Aufrufe, die auf dem Server etwas ändern. Zeitüberschreitungen werden nicht
  sofort wiederholt.
- `koordinator._alles_holen` (Zeitplan): Gab es Ausfälle (`verbindung.ausfaelle()`), holt es nach `NACHHOLEN_S` alles noch
  einmal, höchstens `NACHHOLEN_MAX`-mal. Scheitert die Ordnersuche, wird ihr Ergebnis nicht gemerkt.
- Tests: `tests/test_verbindung.py`.

## Weitere zeigen: Ansicht bleibt stehen (ab 1.14.4)

- Jeder Knopf, der Zeilen nachlädt („Weitere zeigen“, „Alle … zeigen“), bekommt das Attribut `data-pebs-weiter` (bei
  Umschaltern nur zugeklappt). `PebsPosition` hält dann fest, was über dem Knopf steht; die neuen Zeilen wachsen nach unten.

## Korrigieren aus dem peBs Assistenten (ab 1.16.0)

- Dienst `verbund_korrektur` (Vertrag: `docs/verbund.md` im Repo peBs-ha-assistent, Punkt 9; `aktion` stand | weg | zurueck |
  aendern | annehmen, `paperless_id`/`dokument`, `id`, `wert`). „Gehört nicht zur Krankenkasse“ blendet ein Dokument hier aus. Code: `koordinator.async_verbund_korrektur` über `dokumente_aus`.
  Die Karte des Assistenten zeigt die Knöpfe unter „Verarbeitet und weitergeleitet an“ – ändern sich Felder, dort mitziehen.

## Dubletten (Regel für alle peBs-Integrationen, festgelegt am 27.12.2026)

- Wunsch des Nutzers: Vor jedem automatischen Anlegen oder Übernehmen prüfen, ob es das schon gibt.
  - Sicher doppelt: das neue Exemplar von selbst weg, das ältere bleibt mit allem, was daran hängt. Nur eine Meldung
    „… war eine Dublette“ – keine Aufgabe, zählt nirgends mit –, mit „Zurückholen“, wo es geht.
  - Unsicher: eine Frage „Ist das doppelt?“ mit Ja und Nein und beiden Dokumenten bzw. Einträgen direkt darunter
    (nebeneinander, am Handy untereinander). Nur dann eine Aufgabe.
  - Anderes Datum, anderer Betrag, andere Nummer oder eine andere Person im Haushalt: kein Doppel, keine Frage.
- Dokumente (Paperless, Synology Drive) prüft und löscht nur peBs Assistent; hier geht es um die eigenen Einträge.
  Vorbild: Repo peBs-ha-assistent, `dubletten_logik.py`, `dubletten.py`, in der Karte `_dublettenHtml` und
  `_dubletteFrageHtml` (dort in der CLAUDE.md: „Dubletten ab“).
- Diese Regel ist hier nur festgehalten. Was es in dieser Integration schon gegen Doppeltes gibt, steht oben
  (Krankmeldungen: `krankmeldungen_zusammenfassen`, Zuzahlungen: `doppelte_finden`); bei der nächsten passenden
  Änderung angleichen. Verlangt eine Regel oben ausdrücklich ein OK vor dem Löschen, vorher fragen.

## Home-Assistant-Schnittstellen

- **Geräte entfernen:** `dreg.async_remove_device(id)`; `remove_config_entry_id` entfällt mit Home Assistant 2027.8.

## Aktualisieren-Knopf und „Zuletzt aktualisiert“ (feste Regel für alle peBs-Karten, 27.12.2026)

- Jeder Knopf, der Daten neu holt, nutzt den gemeinsamen Baustein `PebsAktualisieren` (Attribut `data-pebs-ak`, unverändert
  aus den anderen Karten): Solange es läuft, dreht sich das ⟳; danach kurz ✓ (grün) oder rot mit dem Grund. Holt die
  Integration von selbst Daten, setzt die Karte `data-pebs-ak="laeuft"`.
- Beim Knopf steht immer `pebsStand(zeit)`: „Zuletzt aktualisiert: TT.MM.JJJJ, HH:MM Uhr“ – mit Datum, nicht „Stand“,
  „heute“ oder „vor 5 Min.“. `zeit` ist der letzte gelungene Abruf der Integration; lädt der Knopf nur die Ansicht neu,
  der Zeitpunkt dieses Ladens. Nach dem Aktualisieren muss dort die neue Zeit stehen.
- `pebsStand` steht direkt hinter `PebsAktualisieren` und ist in allen peBs-Karten gleich.

## „Antworten“ im Baustein „Weitergeben“ (gemeinsamer Baustein, ab 1.12.0)

- Wunsch des Nutzers (20.12.2026): direkt unter Claudes Antwort antworten können, ohne woandershin zu springen.
- Unter der letzten beantworteten Rückfrage aus „Claude fragen“ steht „Antworten“ – das Feld öffnet sich genau dort
  (`fragenFormular(karte, k, auf)`), gesendet über `pebs_assistent.frage` mit `antwort_auf`; Claude sieht dabei Frage
  und Antwort davor. Erklärung zugeklappt in der Hilfe („Claude antworten (neu in 1.12)“). Abhaken durch Claude:
  diese Karte gibt bei offenen Einträgen `erledigen` (domain, ziel, was) mit, der peBs Assistent ruft danach
  `eintrag_erledigt` auf (ab Assistent 1.68.0). Den Baustein in allen peBs-Karten gleich halten (Vorlage: eine
  aktuelle Karte, z. B. peBs Kontoauszüge).

## Fragen an Claude als orange Zahl (ab 1.18.0, Regel für alle peBs-Karten mit „Claude fragen“)

- Wunsch des Nutzers (27.12.2026): Alles, was er in Home Assistant in ein Claude-Feld eingibt, bekommt eine orange Zahl
  und zählt in jedem Bereich mit, wo das geht – vom Absenden, bis die Antwort gesehen ist.
- Der Baustein „Weitergeben“ (gleich in allen peBs-Karten, Stand peBs Assistent 1.97.0) schickt beim Fragen den Reiter
  mit (`pebsReiter()` der Karte) und hat die Helfer `claudeAnzahl` (je Eintrag, Schlüssel wie bei
  `PebsWeitergeben.knoepfe`), `claudeJeReiter` (Fragen ohne oder mit unbekanntem Reiter zählen beim angegebenen Reiter,
  so ergeben die Reiter zusammen alle Fragen der Karte), `claudeZahl` (orange mit Sprechblase, `.pebs-claude-zahl`) und
  `claudeNeu` (in `set hass`: neu zeichnen, wenn sich die Zahlen ändern). Daten: `sensor.pebs_assistent_in_arbeit`,
  Attribute `claude_schluessel` und `claude_reiter`. peBs Menü-Zahlen färbt die Zahl grau, wenn „Fragen an Claude“ der
  Karte nicht mitzählt.
- Hier: `_cz(...ids)` (Zahl je Eintrag bzw. Summe eines Bereichs), Reiter über `claudeJeReiter` (ältere Fragen ohne Reiter bei „Übersicht“). Einträge: Hinweise (`hinweis:`), Erkrankungen (`_erkrankung:e:…`), Medikamente (`_medikament:m:…`), Ärzte (`_arzt:a:…`), Krankmeldungen (`km:`), Kommunikation (`komm:`), Dokumente (`dok:`). Bereiche: „Hinweise“ (offene) und Zurückgestellt/Erledigt. Hilfe: Punkt „Fragen an Claude als orange Zahl“ in „Wichtig zu wissen“.
- Neue Einträge mit „Claude fragen“ bekommen die Zahl ebenso, neue Bereiche die Summe ihrer Einträge.

## Veröffentlichung: Lizenz, Haftungsausschluss, keine echten Daten

Das Repo ist öffentlich. Seit 6.12.2026 gilt (so für alle peBs-Repos festgelegt):

- Lizenz MIT (Datei `LICENSE`). Die README endet mit dem Abschnitt „Haftungsausschluss“ (privates Hobbyprojekt,
  kostenlos und ohne Gewähr, Nutzung auf eigene Gefahr, darunter eine englische Zeile) – beim Überarbeiten der
  README stehen lassen.
- Tests, Beispiele und Kommentare nur mit erfundenen Namen und Orten (z. B. „Musterstadt“): keine echten Namen,
  Adressen, Koordinaten, Kennzeichen, Vertrags- oder Versichertennummern, Zugangsdaten oder Messwerte.

## Auswahllisten von A bis Z (gemeinsamer Baustein, ab 1.19.0)

- Regel für alle peBs-Karten (Wunsch des Nutzers vom 30.12.2026): alle Pull-Down-Felder alphabetisch von A bis Z – deutsch
  sortiert, Groß/klein egal, Umlaute beim Grundbuchstaben, Zahlen nach ihrem Wert.
- Baustein `PebsAz` (steht vor „✕ zum Leeren“, in allen peBs-Karten gleich – Änderungen überall mitziehen), eingebunden mit
  `PebsAz.anbinden(…)` direkt nach `PebsLeeren.anbinden(…)`. Er sortiert nach jedem Zeichnen jede `<datalist>` und jedes
  `<select>` mit dem Attribut `data-pebs-az`; die Auswahl bleibt erhalten. Oben bleiben Einträge mit leerem Wert („alle“,
  „automatisch“, „bitte wählen“), unten Einträge zum Neuanlegen (Wert beginnt mit „+“ oder „__“, oder ist „-“).
- Kein `data-pebs-az` bekommen Listen mit eigener Reihenfolge: Zeiträume, Jahre, Sortierung, Zustand, Einheiten, Stufen,
  Ja/Nein. Eine `<datalist>` mit eigener Reihenfolge bekommt `data-pebs-az="aus"`.
- Hier gekennzeichnet – `pebs-kk-leistungen-karte.js`: `data-filter="_filter.bereich"`, `data-filter="_filter.quelle"`, `data-filter="_afilter.typ"`, `name="${name}"><option value="">`, `data-filter="_kfilter.richtung"`, `data-filter="_kfilter.grund"`, `data-filter="_kfilter.kanal"`, `name="richtung"`, `name="kanal"`, `name="grund"`, `data-dokperson=`, `name="person_entity"`, `name="zusammenfuehren_in"`.
- Neue Auswahllisten mit Namen (Personen, Kategorien, Konten, Gruppen …) immer mit `data-pebs-az` anlegen. Vorbild für
  Sortieren schon beim Erzeugen: peBs Geräteverwaltung (`az`, `azPaare`). Erklärt zugeklappt in der Hilfe der Karte
  („Auswahllisten von A bis Z“).

## Fragezeichen und Zahnrad (ab 1.20.0, gemeinsamer Baustein `PebsLeiste`)

- Regel des Nutzers für alle peBs-Karten (30.12.2026, Muster: peBs FRITZ!Box-Infos 1.14.0): Erklärungen stehen nur hinter
  einem Fragezeichen, Einstellungen nur hinter einem Zahnrad – beide rechts außen in einer schmalen Zeile über der Karte.
  Der Bereich geht direkt darunter auf: Erklärungen grün umrandet, Einstellungen blau (`#1976d2`), Kopf- und Fußzeile in
  der Rahmenfarbe, beide schließen auf ganzer Breite; Abschnitte als Balken („Zum Reiter …“ – nur der offene –, „Allgemein“).
- Bausteine `PebsKlappen` und `PebsLeiste` (Blöcke „Auf- und Zuklappen“ und „Fragezeichen und Zahnrad (gleich in allen
  peBs-Karten)“, unverändert aus peBs Familienaufgaben 1.25.0, Stand wie peBs-ha-youtube 1.26.5: hinterlegte Zeilen,
  Version in der Kopfzeile über `pebsVersion`) stehen nach „Auswahllisten von A bis Z“. `PebsKlappen.anbinden(shadowRoot)`
  im Konstruktor; keine eigene `summary::after`-Gestaltung, kein eigener Pfeil in `_hilfe`.
- In dieser Karte: `_render()` ruft nach `PebsFeld.einsetzen` (das den Knoten `#pl` mit entfernt – der Baustein setzt ihn
  wieder an den Anfang) `_plZeichnen()`: `hilfe` = [„Zum Reiter „…““, `_hilfeTab(tab)`], [„Allgemein“,
  `_hilfeAllgemein()`], `neu` = `_render`. `_hilfeTab` hängt beim Reiter Zuzahlungen `_zzErklaert()` und beim Reiter
  Dokumente `_woherHtml()` („Woher bekomme ich die Leistungsauskunft?“) an – beide standen früher im Reiter.
- Eigene Einstellungen hat die Karte nicht (Quellen und Recherche stehen in den Optionen der Integration): kein `einst`.
  `pebsEinstellungenPlatz()` = `PebsLeiste.platz(this)` – das Zahnrad erscheint nur, wenn „peBs Menü-Zahlen“ Schalter für
  die Karte hat. Beim Drucken ist `#pl` ausgeblendet.
- Mit behoben in 1.20.0: `.zahl` (Zahl an Überschriften, seit 1.14.0) galt auch für `td.zahl`/`th.zahl` – Zahlenspalten
  aller Tabellen waren blau hinterlegt. Jetzt `span.zahl`. Für neue Klassen auf solche Überschneidungen achten.
- Geprüft am 31.12.2026 im Test-Browser (echtes Chrome, erfundene Beispieldaten aus den Tests): Reiterwechsel, Auf- und
  Zuklappen übersteht das Neuzeichnen, Schließen; im echten Home Assistant vom Nutzer noch nicht angesehen.

## Entscheiden im peBs Assistenten (ab 1.21.0)

- Wunsch des Nutzers (31.12.2026/1.1.2027): Fragen und Entscheidungen stehen nur noch im Persönlichen Assistenten
  (peBs Assistent ab 1.114.0, „Zu entscheiden“). Aus dieser Integration: die Hinweise. „Dokument zuordnen“ und die
  Zuzahlungsbelege bleiben in der Karte (Korrektur bzw. Eintragen – vom Nutzer so bestätigt).
- „Für wen ist das Dokument?“ (ab 1.22.0, vom Nutzer bestätigt): Gruppe `person` in `assistent_offen`
  (`assistent.person_gruppe`: Dokumente ohne Person, nicht ausgeblendet; Kennung = `kennung()` FNV-1a, in der Karte
  `_dokKennung` – beide gleich halten). Aktionen `zuordnen` (Feld `person`) → `async_dokument_person`,
  `nicht_auswerten` → `async_dokument_aus`. Karte: Knopf „Für wen? Im Berater entscheiden“ am Dokument ohne Person;
  die Auswahl daneben bleibt für nachträgliche Änderungen.
- Logik: `assistent.py` (ohne Home Assistant, Test `tests/test_assistent.py`) – `gruppen()` nimmt
  `hinweise.alle_hinweise()` und zeigt jede Kennung nur einmal; `hinweis_antwort()` übersetzt die Aktion. Dienste
  `assistent_offen`/`assistent_entscheiden` (mit `_erlaubt` wie alle Dienste hier); gespeichert wird über
  `async_hinweis_antwort` wie aus der Karte.
- Karte: `_imBerater()` → `_hinweis` zeichnet nur noch Titel, Stand und „Im Berater entscheiden“ (`_zumBerater`,
  Sprung mit `eintrag: <Kennung>`). Ohne Assistent bleibt die alte Bedienung.
- Gesundheitsdaten: Hinaus gehen nur Titel und Text der Hinweise, wie die Karte sie zeigt.
- In der Karte erklärt unter „Wichtig zu wissen“.
- 1.22.1: „Für wen ist das Dokument?“ nur bei Dokumenten mit Leistungen oder Krankmeldungen – beim ersten Lauf standen 16 Dokumente im Assistenten, davon 14 Schreiben ohne Einfluss auf die Auswertung.

## Zustand als helles Feld mit Liste (ab 1.23.0, gemeinsamer Baustein `PebsAuswahl`)

- Wunsch des Nutzers (1.1.2027): Auswahlfelder sollen überall aussehen wie „Gerätekategorie“ in peBs Geräteverwaltung –
  helles Feld mit Wert und Pfeil, darunter klappt die Liste auf. Vorlage war „Stand“ in peBs Hausanalyse Live 1.31.0; nach
  seiner Freigabe am 1.1.2027 in allen Karten mit Zustands-Auswahl in einem Rutsch eingebaut (Krankenkassenleistungen,
  Kontoauszüge, Strom & Wasser, Versicherungen, Google Play, Update-Überwachung, Logs-Auswertung, Assistent).
- `PebsAuswahl` steht vor „✕ zum Leeren“ und ist in allen diesen Karten gleich – Änderungen überall mitziehen. Eingebunden
  mit `PebsAuswahl.anbinden(this.shadowRoot, "select.st-wahl")` direkt nach `PebsLeeren.anbinden(…)`.
- Das `<select class="st-wahl">` bleibt im HTML der Karte und in den Tests, wie es ist: Der Baustein blendet es aus
  (`pebs-aw-quelle`), stellt dahinter `button.pebs-aw-knopf` und beim Antippen `.pebs-aw-box` (ab 9 Einträgen mit
  Suchfeld, Gruppen aus `<optgroup>`), setzt beim Antippen einer Zeile den Wert und löst `change` aus. Nach dem
  Neuzeichnen der Karte öffnet er eine offene Liste wieder (Schlüssel aus den `data-…`-Attributen des Felds).
- Weitere Auswahlfelder der Karte bekommen den Baustein über die Auswahl im zweiten Argument von `anbinden` – bisher
  bewusst nur der Zustand; die übrigen Felder (Zeitraum, Sortierung, Filter …) sind normale Auswahlfelder geblieben.
- Hilfe: „Wichtig zu wissen“ (Punkt „Zustand als helles Feld mit Liste“). Geprüft am 1.1.2027 nur der Baustein allein im
  Test-Browser (Handybreite), nicht diese Karte im Bild.

## `PebsAuswahl` Fassung 2 (ab 1.23.1)

- Nur der gemeinsame Baustein ist ersetzt (gleich in allen Karten damit): kann jetzt auch `<input list>` und „neu
  anlegen“ (`data-pebs-aw-neu`), gebraucht in Geräteverwaltung und Medikamente. Hier ändert sich nichts Sichtbares.
- Entscheidung des Nutzers (1.1.2027): In dieser Karte bleibt es beim Zustand – die übrigen Auswahlfelder nicht umbauen.

## „Stimmt nicht“ und eigene Antworten (ab 1.24.0)

- Wunsch des Nutzers (1.1.2027): „stimmt nicht“ und eigene Antworten nicht nur in der Hausanalyse, sondern in jeder
  Karte mit „Stand“/„Zustand“. In einem Rutsch eingebaut in Krankenkassenleistungen, Kontoauszüge, Strom & Wasser,
  Versicherungen, Google Play, Update-Überwachung und Logs-Auswertung (Vorlage: peBs Hausanalyse Live 1.28.0).
- `hinweise.py` (Block gleich in allen diesen Integrationen – Änderungen überall mitziehen): Zustand `falsch`
  („stimmt nicht“, Alias `stimmt_nicht`; Abschluss ohne Tun; Verbund: ignoriert). Eigene Antwort = Dienst-Wert
  `eigen:<Text>` (höchstens 60 Zeichen): `deuten` (Muster `DEUTUNG`, Reihenfolge zählt) → Zustand, sonst „zu klären“;
  „später“ ohne Tag = 30 Tage. Der Text steht als `eigen` an der Antwort und im Stand (`stand()`).
- Dienstschema: Der Zustand nimmt zusätzlich `eigen:…` (`vol.Match`). Mit Assistent: `assistent.py` – `FORM_ZUSTAND`
  mit `falsch`, Feld `eigene_antwort` (geht vor dem Zustand).
- Karte: `AUFGABE_STATUS` mit „stimmt nicht“; `select.st-wahl` trägt `data-pebs-aw-neu` (Neues über das Suchfeld von
  `PebsAuswahl`), `_hStatusWahl` schickt dann `eigen:<Text>`; `statusWahl(st, spaeter, eigen)` zeigt die Gruppe „eigene
  Antworten“ aus `EIGENE_ANTWORTEN` (gesammelt aus den Hinweisen, die eine tragen – keine eigene Liste im Speicher).
- Seit 1.25.0 wird daraus gelernt und nach Unklarem gefragt (nächster Abschnitt) – bis dahin bewusst nicht.
- Test: `tests/test_stimmt_nicht.py`. Karte nur mit `node --check` geprüft, nicht im Bild.

## Aus Antworten lernen, nach unklaren fragen (ab 1.25.0)

- Wunsch des Nutzers (1.1.2027): Die Karten sollen immer aus seinen Antworten lernen, und bei unklaren eigenen Antworten
  soll der Persönliche Assistent nachfragen – in allen eigenen Integrationen mit „Stand“/„Zustand“.
- `lernen.py` (gleich in Krankenkassenleistungen, Kontoauszüge, Strom & Wasser, Versicherungen, Google Play,
  Update-Überwachung, Logs-Auswertung, Assistent – Änderungen überall mitziehen; Vorlage Hausanalyse 1.28.0/1.30.0):
  Speicher `daten["lernen"]` = `wissen` (Antworten von Hand mit „stimmt nicht“, Notiz oder eigenem Text, höchstens 300) und
  `eigene` (Bedeutungen). Dieselbe Sache = Kennung ohne Datum (`spur`) oder gleicher Titel ohne Zahlen (`titel_spur`, nur zum
  Anzeigen). Ab zweimal „stimmt nicht“ zur selben Kennung: mittlere Stufe → Info, wichtige nie. Wird eine Antwort ersetzt
  oder zurückgenommen, fällt ihr Eintrag weg (`@lernend`).
- Unklar (`hinweise.deuten` leer) → Gruppe `antworten` in `assistent_offen` („Was bedeutet deine Antwort …?“, nur wenn es
  etwas zu fragen gibt); die Wahl gilt für alle gleichen Antworten, steht in `hinweise.GELERNT` und geht als Ereignis
  `pebs_antwort_bedeutung` an die anderen peBs-Integrationen – jede Frage nur einmal.
- Hier: `_antworten_anwenden` → `lernen.anwenden` über `hinweise.alle_hinweise`; `async_hinweis_antwort` trägt `@lernend`.
  Zurückgestuft wird `art` pruefen → info. Gesundheitsdaten: Das Ereignis trägt nur den Text der eigenen Antwort.
- Karte: `wissenHtml` (blauer Kasten `.pebs-wissen`, Feld `wissen.satz`). Erklärt unter „Wichtig zu wissen“ („Lernt aus deinen
  Antworten“) samt Aufbewahrung. Neue Integrationen mit Hinweisen: `lernen.py` ebenso einbauen.
- Test: `tests/test_lernen.py`.

## Jede Frage bringt ihre Belege mit (ab 1.26.0)

- Regel des Nutzers vom 2.1.2027 für alle peBs-Integrationen: Was er entscheiden soll, muss er dort ansehen können, wo er
  entscheidet – Dokumente, Buchungen, Messwerte, Quellen. Kein „ansehen in der Karte“, kein bloßer Dateiname; und erst
  selbst nachsehen, dann fragen. Neue Fragen ohne Belege nicht ausliefern (Prüfung: `pebs_assistent.fragen_pruefen`).
- `assistent.belege`: Dokumente des Hinweises (`hinweise.ergaenzen`), sonst die neueste Leistungsauskunft, dazu Buchungen
  (`koordinator.assistent_offen` ruft `pebs_kontoauszuege.buchungen` mit dem Filter des Hinweises; die Methode ist seitdem
  async) und `quellen`. `zz:<Jahr>:einnahmen` wird in der Frage beantwortet (Aktion `einnahmen`).
- Person: `person_text` je Dokument (`kommunikation.person_erkennen` im Textkopf, Ärzte mit „Dr.“ zählen nicht;
  `LESER_VERSION` 10) – gefragt wird nur, wenn dort kein oder mehr als ein Name steht.

### „Was bedeutet deine Antwort …?“ zeigt die Hinweise dazu (ab 1.26.1)

- `lernen.py` (gleich in allen Integrationen damit): Die Frage bringt unter `details` die Hinweise mit, bei denen so geantwortet
  wurde – Titel, Tag, Text, Notiz (Regel vom 2.1.2027: Jede Frage bringt alles zum Beantworten mit).

## Dokument laden, ohne hängen zu bleiben (ab 1.28.0, gemeinsamer Baustein `PebsLaden`)

- Wunsch des Nutzers vom 2.1.2027: Ein Dokument blieb öfter bei „Wird geladen …“ stehen, und nur das Neuladen der ganzen Seite
  half – danach war alles zu, was offen war. Ursache: `fetch` ohne Zeitgrenze; der hängende Abruf blieb auch nach Zu- und
  Aufklappen gemerkt und hielt eine der wenigen gleichzeitigen Verbindungen des Browsers besetzt.
- Baustein `PebsLaden` (steht vor „✕ zum Leeren“, Beschreibung in seinem Kopf) – gleich in Assistent, Geräteverwaltung,
  Garantieablaufliste und Krankenkassenleistungen; Änderungen überall mitziehen, für neue Vorschauen unverändert übernehmen:
  „Neu laden“ lädt nur dieses Dokument; nach 20, 40 und 90 Sekunden ohne Lebenszeichen wird wirklich abgebrochen
  (`AbortController`) und von selbst neu versucht; danach steht da, woran es hing (Anmelden, Abholen, Öffnen).
- Hier: `_dokLaden` (lädt), `_dokLeeren` (bricht ab; Zoom und Seitenzahl bleiben), Knopf `data-dok-aktion="neu"`.
- Nie wieder eine Vorschau mit eigenem `fetch`/`getDocument` bauen – `test_vorschau_haengt_nicht` prüft das.
- Erklärt zugeklappt unter „Wichtig zu wissen“ (Punkt „Dokument neu laden“). Geprüft im echten Browser mit einem Abruf, der nie
  antwortet (`tests/browser_laden.py` im Repo peBs-ha-assistent); den ursprünglichen Hänger beim Nutzer hat niemand gemessen –
  steht bei ihm „hing beim …“, ist das der nächste Anhaltspunkt.

## Signierte Links gelten mindestens eine Stunde (ab 1.26.2, Regel für alle peBs-Karten)

- Anlass 2.1.2027: Vorschauen luden mit `auth/sign_path` und `expires: 120`; die Abrufe kamen erst nach Ablauf an. Home
  Assistant zählt jeden abgelaufenen Link als falsche Anmeldung (`http.ban`) und sperrte die Internet-Adresse des Hauses
  (403 in der App, für alle Geräte im WLAN über Nabu Casa). Deshalb nie kürzer als `expires: 3600`.
- Die Sperre steht in `/config/ip_bans.yaml` und bleibt über einen Neustart bestehen; aufgehoben ist sie erst, wenn der
  Eintrag dort gelöscht und Home Assistant danach neu gestartet ist.

## Groß ansehen und drucken (ab 1.29.0, gemeinsame Ansicht im peBs Assistenten)

- Wunsch des Nutzers vom 2.1.2027: „Drucken“ und Zoomen mit zwei Fingern überall, wo ein Dokument, ein Foto „oder sonst
  irgendwas“ angezeigt oder geöffnet wird. Die Ansicht liegt einmal im peBs Assistenten (ab 1.122.0,
  `frontend/pebs-ansehen.js`; Abschnitt „Gemeinsame Ansicht“ in dessen CLAUDE.md, Angaben in dessen README).
- Hier nur das Merkmal `data-pebs-ansehen` (Helfer `pebsAnsehen`, `pebsAnsehenDa`, `pebsPaperless` – gleich in allen
  peBs-Karten): Den Tipp fängt der Assistent am `document` ab, die Karte sieht ihn nicht. Ohne Assistenten bleibt alles wie
  vorher. Stellen: „Drucken“ in `_dokLeiste`, „öffnen“ bei den Quellen, Belege der Krankmeldungen, Post der Krankenkasse.
- Neue Stellen, die eine Datei zeigen oder öffnen, ebenso bauen – nicht mit `window.open` auf eine Datei. Ausdrückliche
  Knöpfe „In Paperless“ und „Öffnen“ bleiben.
- Liste drucken ab 1.30.0 (Wunsch des Nutzers vom 2.1.2027; vorher `window.open` + `print()`, ging in der App nicht): `_drucken()` baut
  `html` (Überschriften, Absätze, `ul`, Tabellen mit `<thead>` – ohne eigenes CSS) und gibt es an `pebsListe` →
  `window.pebsAssistent.liste(hass, { titel, html, quer })` (Assistent ab 1.124.0). Die Ansicht setzt daraus Seiten (Kopf der Tabelle
  und „Seite x von y“ auf jeder) und öffnet gleich die Druckangaben. Ohne den Assistenten bleibt das Browserfenster.

## Aufklappen statt Springen, Doppelpfeil an jeder Zeile (ab 1.31.0)

- Regeln des Nutzers (2.1.2027) für alle peBs-Karten: (1) „So wenig wie möglich rumspringen“ – was er antippt, öffnet sich
  genau dort als aufklappender Bereich; springen darf nur der Weg in den Persönlichen Berater. (2) Jede aufklappbare Zeile
  hat rechts einen Doppelpfeil (kein einfacher Pfeil links – der sieht aus wie ein Haken), reagiert auf ganzer Breite und
  hat unten eine Zeile „Zuklappen“, ebenfalls auf ganzer Breite.
- Baustein `PebsKlappen` (Stand 02.01.2027, gleich in allen Karten) kann das auch für Bereiche mit eigenem Verfahren:
  `${PebsKlappen.kopf(offen)}` in die Zeile oben (`kopf(offen, true)` mit dem Wort „aufklappen“, `kopf(offen, false, true)`,
  wenn der Inhalt in derselben Zeile steckt), `${PebsKlappen.fuss('data-aktion="…"')}` ans Ende mit denselben data-Angaben,
  `${PebsKlappen.kopfKlein(offen)}` an kleine Knöpfe. Keine eigenen `mdi:chevron-up/down` mehr in solche Zeilen.
- Baustein `PebsEinblenden` („An Ort und Stelle aufklappen“, gleich in allen Karten): `PebsEinblenden.fuer(this)` mit `.aktionen` (wer
  bekommt den Doppelpfeil) und `.orte`; beim Antippen `.umschalten(el, () => html)`, nach jedem Zeichnen und vor dem Anbinden der
  Klicks `.zeichnen()`, beim Wechsel des Reiters `.leeren()`.
- Buchungen zeigt `PebsVerbund.buchungen(this, id, filter, text)` als Zeile „Buchungen: …“ an Ort und Stelle (Filter wie im Dienst
  `pebs_kontoauszuege.buchungen`), nie mehr ein Sprung in die Kontoauszüge.
- Aktion `gehe`: `_einInhalt(d)` baut den Inhalt des Ziels (data-tab, data-id, data-text …) an Ort und Stelle.

## Volle Breite

Regel des Nutzers (30.12.2026) für alle peBs-Karten: Die Karte nutzt immer die ganze Breite, passend zum Gerät. Keine feste
Höchstbreite (`max-width` in Pixeln) und kein `margin: 0 auto` am äußeren Rahmen (`:host`, `ha-card`, äußerster Behälter); begrenzt
werden dürfen nur Teile im Inneren. Steht eine Karte allein auf einer Ansicht, gehört sie in eine Ansicht vom Typ `panel`.
In der Karte hinter dem Fragezeichen erklärt („Volle Breite“).
