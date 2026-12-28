# peBs Krankenkassenleistungen

Die jährliche **Leistungsauskunft der Krankenkasse** (z. B. DAK-Gesundheit, aus der App der elektronischen
Patientenakte) in Home Assistant auswerten: alle Leistungen als Liste, **Erkrankungen** mit dem Datum der ersten
Diagnose, **Medikamente** mit Anwendung, Rezeptabständen und **Dosisänderungen**, Ärzte und Einrichtungen,
**Zahnarzt-Bonusheft**, **Krankmeldungen** mit Summen der Krankheitstage und die **Kommunikation mit der Kasse** –
für mehrere Personen, mit Suche und vielen Diagrammen.

*English: Evaluates the yearly statement of benefits of a German statutory health insurer (e.g. DAK-Gesundheit, from
the ePA app) in Home Assistant: every billed service as a list, conditions with first diagnosis, medicines with use,
refill intervals and dose changes, doctors, dental bonus booklet, sick notes with sums of sick days and the
communication with the insurer – for several people, with search and many charts. Sources: upload, Paperless-ngx,
Synology Drive (WebDAV), mailbox (IMAP). German user interface. Not medical advice.*

> Sachliche Auswertung der Abrechnungsdaten mit Quellen – **keine ärztliche Beratung**. Diagnosen stammen aus der
> Abrechnung der Praxen und können ungenau sein; maßgeblich sind Arzt, Apotheke und Kasse.

> **Start von Home Assistant (ab 1.14.2):** Neu eingelesen wird erst, wenn Home Assistant fertig gestartet ist – so hält das
> Einlesen den Start nicht auf. Ein paar Minuten danach ist alles aktuell.

> **Verbindung getrennt (ab 1.18.1):** Trennt die NAS oder Paperless die Verbindung, wird es gleich noch zweimal versucht
> und bei längerem Ausfall zehn Minuten später noch einmal (höchstens dreimal).

## Funktionen

- **Hochladen über [peBs Assistent](https://github.com/bryce2071/peBs-ha-assistent)** (falls eingerichtet): „Hochladen“,
  „AU-Bescheinigung hochladen“ und abgelegte Dateien springen in dessen Upload, mit Link zurück. Der Assistent legt die
  Datei in Paperless ab und gibt sie nach der Texterkennung sofort hierher weiter; die Person wird erkannt (sonst am
  Dokument zuordnen). Ohne den Assistenten lädt die Karte selbst hoch.
- **Dokumente holen:** hochladen direkt in der Karte (Ziehen & Ablegen), aus **Paperless-ngx** (Volltextsuche,
  Zugang aus der vorhandenen Integration), aus Ordnern in **Synology Drive** (über die WebDAV-Integration; welche Ordner,
  sagt **peBs Ordnerstruktur** – Themen Gesundheit und Krankenversicherung in allen Bereichen –, eingetragene kommen
  dazu, ohne beides werden passende Ordner selbst gesucht) und als PDF-Anhang aus dem **Mailpostfach** (IMAP-Integration, nur
  lesend). Hochgeladene Dateien lassen sich auf Knopfdruck zusätzlich an Paperless senden.
- **Erkannte Unterlagen:** Leistungsauskunft (Krankenhaus, Zahnarzt, Ärzte, Arzneimittel, Hilfsmittel – auch über
  viele Seiten mit mehrzeiligen Zellen), Patientenquittung (Kosten, Zuzahlungen, auch aus der Texterkennung),
  Medikationsliste der ePA (Wirkstoff, Stärke, Dosierung), Krankmeldungen (AU) und Schreiben der Kasse. Mehrere
  Jahres-Auskünfte werden zusammengeführt, doppelte Zeilen entfernt.
- **Leistungen:** alle Zeilen mit Datum, Bereich, Praxis und Fachrichtung, Diagnosen (mit Zusatz G/V/A/Z und Seite),
  Leistungen (BEMA, OPS, Hilfsmittelnummer), Arzneimitteln (PZN, Menge) und Kosten – Filter nach Bereich, Jahr und
  Quelle, CSV-Export und Druck.
- **Erkrankungen:** je ICD-Kategorie erste und letzte Diagnose, Quartale, Status (dauerhaft, mehrfach, einmalig,
  Verdacht), aktuell ja/nein, behandelnde Ärzte, passende Medikamente, Link zur Erklärung auf gesund.bund.de.
  Dazu: aus Medikamenten abgeleitete Anwendungen (wenn eine passende Diagnose fehlt) und ausgeschlossene Diagnosen.
- **Medikamente und Rezepte:** Wirkstoff, Gruppe und übliche Anwendung (eingebaute Liste mit rund 300 Wirkstoffen;
  unbekannte Mittel auf Wunsch bei Wikipedia oder über eine KI-Aufgabe nachschlagen – führt ein Handelsname zu einem
  bekannten Wirkstoff, wird er mit dessen anderen Mitteln zusammengefasst), erstes und letztes Rezept, Packungen,
  üblicher Abstand und das
  geschätzt **nächste Rezept**, letztes Rezept mit allen Mitteln, Verordner und Apotheke.
- **Dosisänderungen:** wann sich die Wirkstärke oder – mit Medikationsliste – die Tagesdosis geändert hat und um
  wie viel (z. B. „5 mg → 10 mg (+100 %)“); ein Wechsel der Tablettenstärke bei gleicher Tagesdosis wird als solcher
  erkannt, ebenso abwechselnd verordnete Stärken. Verlauf als Diagramm.
- **Ärzte und Einrichtungen:** Praxen, Zahnärzte, Krankenhäuser, Apotheken, Hilfsmittellieferanten mit Kontakten,
  Behandlungsfällen, Rezepten und Diagnosen; Fachrichtung aus der Arztnummer.
- **Zahnarzt:** Kontrolle je Kalenderjahr als **Bonusheft-Kette**, Zuschuss zum Zahnersatz bis Ende 2026 und ab 2027.
- **Krankmeldungen:** aus Dokumenten (AU-Bescheinigungen, Listen von AU-Zeiten) oder von Hand eingetragen;
  **Krankheitstage je Jahr** (Kalender- und Arbeitstage mit den Feiertagen des Bundeslands), Krankheitsfälle
  (zusammenhängende Krankmeldungen), längster Fall, Hinweise zur 6-Wochen-Grenze. **Doppelte zählen einmal**
  (dieselbe AU in Drive und Paperless oder als Ausfertigung für Arbeitgeber und Versicherte), ein **Zeitraum im
  Dateinamen** („AU 2025-03-10 bis 2025-03-14“) gilt vor dem Text, und **Schreiben der Kasse** (z. B. zum
  Krankengeld) zählen nicht als Krankmeldung.
- **Zuzahlungen und Belastungsgrenze (neu in 1.10.0):** Reiter „Zuzahlungen“ – je Kalenderjahr für den ganzen
  Haushalt die Belastungsgrenze nach § 62 SGB V (Bruttoeinnahmen minus Freibeträge für Ehe- oder Lebenspartner,
  weitere Angehörige und Kinder, davon 2 % bzw. 1 % bei schwerwiegend chronisch Kranken) mit Rechenweg, Werten
  2021–2027 und Quelle; Zuzahlungen aus den Kassendaten (Patientenquittung) und aus eigenen Belegen (doppelte zählen
  einmal, Zuzahlung auf Wunsch aus Preis bzw. Tagen ausgerechnet, ab 2027 mit den höheren Beträgen), Aufteilung nach
  Monat, Art und Person, Hochrechnung, Stand des Antrags, Frist (vier Jahre), Schätzung und Vorauszahlung fürs
  kommende Jahr. Hinweise in der Übersicht, wenn die Grenze erreicht ist oder eine Frist abläuft. Oben im Reiter
  zugeklappt „Zuzahlungsbefreiung – kurz erklärt“ (ab 1.10.1): Rechnung, Freibeträge je Jahr, was zählt, was die
  Kasse braucht, Fristen, Vorauszahlung und die Änderungen ab 2027.
- **Kommunikation mit der Kasse:** Mails von und an die Kasse, Nachrichten im Online-Postfach, Schreiben aus
  Paperless und eigene Einträge (z. B. Telefonate) mit Datum, Richtung, Weg und **Grund** – mit Filtern.
- **Mehrere Personen:** automatisch über die Versichertennummer getrennt; weitere Personen lassen sich anlegen,
  umbenennen, mit einer Person in Home Assistant verknüpfen und zusammenführen.
- **Suche** über alles: Medikament, Diagnose, ICD-Code, Arzt, Datum, Betreff.
- **Diagramme** (je mit Tooltip und Tabellenansicht, hell und dunkel): Leistungen je Jahr nach Bereich, Arztbesuche je
  Quartal und nach Monat, Wärmebild Leistungen je Monat, Packungen je Jahr, Medikamente nach Wirkstoffgruppe,
  Medikamente und Erkrankungen im Zeitverlauf, Erkrankungen nach ICD-Kapitel, Fachrichtungen, häufigste Praxen,
  Krankheitstage je Jahr (auch je Person) und nach Monat, Krankenhaustage, Kosten und Zuzahlungen je Jahr,
  Kommunikation je Jahr und nach Grund, Bonusheft-Kette, Dosisverläufe.
- **Hinweise:** Datenstand und wann die nächste Auskunft zu erwarten ist, fehlende Zahnarzt-Kontrolle,
  Dosisänderungen, bald fällige Rezepte, lange Krankheitsfälle, Belastungsgrenze erreicht, ablaufende Fristen für
  zu viel gezahlte Zuzahlungen, Vorauszahlung fürs nächste Jahr – mit Quelle.
- **Hinweise abhaken (ab 1.14.0)** – mit denselben Antworten wie „Zu tun“ im peBs Assistenten: Kreis zum Abhaken,
  Auswahl mit offen, zu prüfen, zu klären, wartet auf Antwort, später (bis zu einem Tag) sowie erledigt, nichts zu
  tun, nein – mache ich nicht und ignoriert; danach „Rückgängig“. Abgeschlossene stehen zugeklappt unter „Erledigt“,
  zurückgestellte unter „Zurückgestellt“. Darunter, wo es etwas gibt, **Details**: Dokumente zum Anzeigen direkt im
  Hinweis (Leistungsauskunft, Krankmeldungen, Patientenquittungen – gezeichnet mit pdf.js aus dem peBs Assistenten),
  Buchungen aus peBs Kontoauszüge (Erstattung, Krankengeld, Vorauszahlung, Apotheken) und offene Rechnungen aus
  „Zu überweisen“ im peBs Assistenten. Claude hakt einen Hinweis ab, wenn du in einer Rückfrage („Claude fragen“)
  schreibst, dass er erledigt ist; hakst du ihn ab, schließen Claude-Fragen und Aufgaben daraus mit.

## Installation

1. Im Home-Assistant-Marketplace (HACS) dieses Repository als benutzerdefiniertes Repository (Integration)
   hinzufügen, herunterladen und Home Assistant neu starten.
2. Einstellungen → Geräte & Dienste → Integration hinzufügen → **peBs Krankenkassenleistungen**.
3. Schritte: Krankenkasse und Personen (Erkennungswort, Mail-Domains, Bundesland, Datenschutz) → Quellen
   (Paperless-ngx, Synology Drive/WebDAV, IMAP-Postfach, Intervall) → Recherche (Schalter „Unbekannte
   Medikamente nachschlagen“; ein KI-Dienst lässt sich nur wählen, wenn Home Assistant eine KI-Aufgabe hat).
4. Karte auf einem Dashboard: `type: custom:pebs-kk-leistungen-karte` (wird automatisch geladen, keine Ressource
   nötig). Optionen: `tab` (Start-Reiter, z. B. `krankmeldungen`), `person` (Schlüssel oder `person.xyz`), `titel`.

Die Leistungsauskunft bekommst du in der ePA-App der Kasse: Leistungsauskunft bzw. Abrechnungsdaten öffnen und als
PDF speichern oder teilen – dann in der Karte hochladen, in Paperless ablegen oder an das verbundene Postfach
schicken. Sie wird einmal im Jahr aktualisiert und reicht bis zu 10 Jahre zurück.

## Datenschutz

- **Gesundheitsdaten:** Standardmäßig sehen nur Administratoren die Daten in der Karte (Websocket) und dürfen die
  Dienste nutzen. Zustände von Sensoren und Kalendern sind in Home Assistant für alle Benutzer sichtbar – sie zeigen
  deshalb nur Daten und Zahlen; Namen von Medikamenten, Ärzten und Diagnosen erscheinen dort nur, wenn „nur
  Administratoren“ ausgeschaltet ist. Attribute werden nicht aufgezeichnet.
- Es werden **keine Zugangsdaten** gespeichert – genutzt werden die Zugänge der Integrationen Paperless-ngx, WebDAV
  und IMAP. Gelesen wird nur (Mails mit `BODY.PEEK`, ohne Markierungen zu ändern); einzige Ausnahme ist „an
  Paperless senden“ auf Knopfdruck.
- Die Auswertung liegt lokal im Speicher von Home Assistant (`.storage`), hochgeladene PDFs im Ordner
  `pebs_kk_leistungen` im Konfigurationsverzeichnis. Versichertennummern werden nur gekürzt angezeigt.
- Nachschlagen ist aus, bis du es einschaltest. Dann geht nur der **Handelsname** eines unbekannten Mittels an
  Wikipedia (bzw. an die gewählte KI-Aufgabe) – keine Namen, Diagnosen oder Daten.
- Die Diagnose-Funktion (Dienst `diagnose`, Diagnosedaten der Integration) liefert nur Zählwerte – ohne Namen,
  Diagnosen oder Medikamente.
- Antworten auf Hinweise meldet die Integration an den peBs Assistenten (peBs-Verbund), damit Claude-Fragen und
  Aufgaben daraus mit erledigt sind – nur mit einer Prüfsumme als Kennung, einem neutralen Titel und dem Stand, ohne
  Namen, Diagnosen, Medikamente oder Daten. Für die Buchungen unter einem Hinweis fragt die Karte peBs Kontoauszüge
  in Home Assistant (Suchwort wie der Name der Kasse oder „Apotheke“ und ein Zeitraum).

## Entitäten

| Entität | Inhalt |
|---|---|
| `sensor.pebs_kk_status` | Zustand der Läufe, Quellen, Meldungen |
| `sensor.pebs_kk_datenstand` | Datenstand der neuesten Leistungsauskunft |
| `sensor.pebs_kk_kommunikation` | Einträge der Kommunikation mit der Kasse |
| je Person | Leistungen gesamt, letztes Rezept, nächstes Rezept (geschätzt), letzter Arztbesuch, aktuelle Erkrankungen, Krankheitstage dieses Jahr, Zuschuss Zahnersatz, Dosisänderungen (12 Monate) |
| `calendar.pebs_kk_gesundheit` | Krankmeldungen, Krankenhaus, Rezepte, Zahnarzt, Arztbesuche, Kommunikation, geschätzte nächste Rezepte |
| `button.pebs_kk_aktualisieren`, `button.pebs_kk_neu_einlesen` | Quellen jetzt durchsuchen bzw. alles neu einlesen |

## Dienste

| Dienst | Zweck |
|---|---|
| `aktualisieren`, `neu_einlesen` | Quellen durchsuchen und auswerten |
| `daten`, `diagnose`, `probelauf` | Auswertung abrufen, Zählwerte prüfen, Text testweise auswerten |
| `verbund_korrektur` | ab 1.16.0: Dokument aus dem peBs Assistenten heraus zurücknehmen, ändern oder wieder zählen |
| `datei_importieren` | PDF aus einem freigegebenen Ordner übernehmen |
| `person_speichern` | Person anlegen, umbenennen, verknüpfen, zusammenführen, löschen |
| `medikament_speichern`, `erkrankung_speichern` | eigene Angaben (Anwendung, Name, Notiz, ausblenden) |
| `krankmeldung_speichern`, `krankmeldung_loeschen` | Krankmeldungen von Hand |
| `kommunikation_speichern`, `kommunikation_loeschen` | eigene Einträge zur Kommunikation |
| `dokument_zuordnen`, `dokument_entfernen`, `an_paperless_senden` | Dokumente verwalten |
| `zuzahlung_jahr_speichern` | Einnahmen, Haushalt, „chronisch krank“, Quelle der Zuzahlungen und Stand des Antrags eines Jahres |
| `zuzahlung_beleg_speichern`, `zuzahlung_beleg_loeschen` | eigene Belege über Zuzahlungen (ohne Betrag: aus Preis bzw. Tagen ausgerechnet) |
| `hinweis_antwort` | Zustand eines Hinweises (`id`, `status` wie „Zu tun“ im peBs Assistenten, bei `spaeter` der Tag) – `offen` nimmt die Antwort zurück |
| `verbund_dokumente` | ab 1.15.0 für „Verarbeitet und weitergeleitet an“ im peBs Assistenten: Bereich je Dokument, keine Gesundheitsdaten (nur Antwort) |
| `eintrag_erledigt` | für den peBs Assistenten: Claude hakt einen Hinweis laut Rückfrage ab (`ziel` = `hinweis:<id>`, mit `rueckgaengig` zurück) |

## So wird gerechnet

- **Auslesen der Leistungsauskunft:** bevorzugt über die Lage der Textstücke in der PDF (saubere Spalten). Positionen,
  die die PDF-Bibliothek bei manchen Erzeugern falsch meldet, werden korrigiert, Text in Formularobjekten wird
  umgerechnet, eine versetzte erste Spaltenbeschriftung ergänzt, Spalten an den Daten ausgerichtet. Fließen Zellen
  über Spaltengrenzen, wird die Tabelle ein zweites Mal mit an jeder Position getrenntem Text gelesen; das bessere
  Ergebnis gilt. Abgleich mit dem Textweg: passen Datum und Bereich kaum zusammen, gilt der Textweg und die Zeilen
  sind als „unsicher“ markiert.
- **Mehrere Leistungsauskünfte:** Jede Auskunft enthält alle Leistungen ihres Zeitraums. Für jeden Tag zählt die beste
  Auskunft, die ihn abdeckt (über Spalten gelesen vor „unsicher“, dann die neueste); ältere Auskünfte ergänzen nur
  Tage davor.
- **Erstmals festgestellt:** erste Diagnose in den vorliegenden Daten. Steht sie schon am Anfang der Daten, heißt es
  „mindestens seit“. Verdachtsdiagnosen (V) und ausgeschlossene (A) zählen getrennt.
- **Dauerhaft:** in mindestens vier Quartalen über mehr als ein Jahr oder in mindestens drei Jahren diagnostiziert;
  **aktuell:** Diagnose in den letzten 12 Monaten vor dem Datenstand.
- **Nächstes Rezept:** letztes Rezept plus der übliche Abstand (Median) – eine Schätzung; neuere E-Rezepte fehlen in
  der Auskunft oft noch.
- **Dosisänderung:** Wechsel der Wirkstärke zwischen Verordnungsphasen; mit Dosierangabe der Medikationsliste auch
  die Tagesdosis. Abwechselnd verordnete Stärken gelten nicht als Änderung.
- **Krankheitstage:** Kalendertage von Beginn bis Ende jeder Krankmeldung, Arbeitstage ohne Wochenenden und
  gesetzliche Feiertage des Bundeslands; jeder Tag zählt je Person nur einmal, auch wenn sich Bescheinigungen
  überschneiden. Aneinander anschließende Krankmeldungen (auch über Wochenenden) einer Person bilden einen
  Krankheitsfall.
- **Doppelte Krankmeldungen:** gleiche Person und gleicher Zeitraum = eine Bescheinigung mit mehreren Belegen. Eine
  Kopie ohne Person zählt zu der Person, die genau diesen Zeitraum hat (nur wenn es genau eine ist).
- **Zeitraum einer Krankmeldung:** ein ausdrücklicher Zeitraum im Dateinamen („2025-03-10 bis 2025-03-14“,
  „2025-03-10 bis 14“, „10.03.2025 - 14.03.2025“) vor „arbeitsunfähig seit/bis“ im Text, dann vor den übrigen Daten;
  ein einzelnes Datum im Namen (oft der Scan-Zeitpunkt) zählt nicht.
- **Schreiben statt Krankmeldung:** Anrede oder ein Titel wie „Informationen“, aber keine Felder des AU-Vordrucks
  („voraussichtlich arbeitsunfähig“, „festgestellt am“, „Ausfertigung …“) – dann kein Krankheitstag, sondern ein
  Eintrag unter Kommunikation. Listen von AU-Zeiten der Kasse zählen weiter.
- **Bonusheft:** eine Kontrolluntersuchung (BEMA 01) je Kalenderjahr; Zuschuss bis Ende 2026 60/70/75 %, ab 2027
  50/60/65 %.
- **Belastungsgrenze:** Bruttoeinnahmen aller im Haushalt im Kalenderjahr minus Familienabschläge – erster Angehöriger
  15 %, jeder weitere 10 % der jährlichen Bezugsgröße, jedes Kind der steuerliche Freibetrag (Kinderfreibetrag plus
  Betreuungsfreibetrag); davon 2 %, bei schwerwiegend chronisch Kranken 1 % für den ganzen Haushalt. 2026: 7.119 € je
  Partner, 9.756 € je Kind; 2027: 7.434 € bzw. 10.056 € (Kinder-Wert vorbehaltlich Bundesrat). Ein Jahr ohne eigene
  Angaben übernimmt den Haushalt vom nächsten eingetragenen Jahr und die Einnahmen vom Vorjahr (als Schätzung).
- **Zuzahlungen:** angerechnet die gesetzlichen Zuzahlungen bzw. Eigenanteile der Kassendaten für Arzneimittel,
  Hilfs- und Heilmittel, Krankenhaus und Sonstiges (Fahrkosten, Pflege, Reha); Eigenanteile beim Zahnersatz und
  Beträge zu ambulanter Behandlung nicht. Ein eigener Beleg mit gleichem Betrag, höchstens 7 Tage neben einer
  Kassenzeile (gleiche Person oder ohne), zählt einmal. Ausrechnen: 10 % des Preises, mindestens 5 €, höchstens 10 €
  (ab 2027 7,50 € bis 15 €), nie mehr als der Preis; Heilmittel und häusliche Krankenpflege 10 % plus 10 € (ab 2027
  15 €) je Verordnung; Krankenhaus und Reha 10 € (ab 2027 15 €) je Tag, Krankenhaus höchstens 28 Tage im Jahr.
- **Frist:** vier Jahre nach Ende des Kalenderjahres (§ 45 SGB I). **Hochrechnung:** Zuzahlungen bis heute auf das
  ganze Jahr. **Schätzung** fürs kommende Jahr (ab September): Hochrechnung des laufenden Jahres, für 2027 mal 1,5.

## Quellen

- DAK-Gesundheit: [Leistungsauskunft in der ePA](https://www.dak.de/dak/ihr-anliegen/epa/epa-leistungsauskunft-krankenkasse_93928)
- Verbraucherzentrale: [Abrechnungsdaten der gesetzlichen Krankenversicherung](https://www.verbraucherzentrale.de/wissen/gesundheit-pflege/krankenversicherung/abrechnungsdaten-der-gesetzlichen-krankenversicherung-was-ist-das-und-was-steht-darin-125509)
- gesund.bund.de: [ICD-Code-Suche](https://gesund.bund.de/icd-code-suche/e)
- KBV: [Arztnummer und Fachgruppen](https://applications.kbv.de/pdf/S_BAR2_ARZTNRFACHGRUPPE_V1.03.pdf)
- GKV-Spitzenverband: [Hilfsmittelverzeichnis](https://www.gkv-spitzenverband.de/krankenversicherung/hilfsmittel/hilfsmittelverzeichnis/fortschreibungen_der_produktgruppen/fortschreibungen_der_produktgruppen.jsp)
- Verbraucherzentrale: [Zuschuss zum Zahnersatz](https://www.verbraucherzentrale.de/wissen/gesundheit-pflege/krankenversicherung/mehr-zuschuss-beim-zahnersatz-50645)
- Bundesregierung: [Finanzreform der GKV (ab 2027)](https://www.bundesregierung.de/breg-de/aktuelles/gesundheitsreform-kabinett-2425916)
- Zuzahlungen: [Finanztip – Freibeträge 2021–2026](https://www.finanztip.de/gkv/zuzahlungsbefreiung/),
  [Werte 2027](https://www.buerger-geld.org/finanzen/zuzahlungen/),
  [Bundestag – Kinderfreibetrag 2027](https://www.bundestag.de/dokumente/textarchiv/2026/kw46-de-jahressteuergesetz-1232588),
  [TK – Zuzahlungen ab 2027](https://www.tk.de/techniker/versicherung/tk-leistungen/gesundheitsreform-2026-2027-zusammenfassung-2221204),
  [TK – anrechenbare Zuzahlungen](https://www.tk.de/techniker/versicherung/tk-leistungen/weitere-leistungen/zuzahlung-und-erstattung/anrechenbare-zuzahlungen-zuzahlungsbefreiung-2002452),
  [BMG – Belastungsgrenze](https://www.bundesgesundheitsministerium.de/service/begriffe-von-a-z/b/belastungsgrenze.html),
  [Verbraucherzentrale – Befreiung](https://www.verbraucherzentrale.de/wissen/gesundheit-pflege/krankenversicherung/zuzahlungen-die-regeln-fuer-eine-befreiung-11108),
  [DAK – Vorauszahlung](https://www.dak.de/dak/ihr-anliegen/zuzahlungsbefreiung/zuzahlungsbefreiung-im-voraus_20510),
  [§ 45 SGB I](https://www.gesetze-im-internet.de/sgb_1/__45.html) (Verjährung)
- [§ 62 SGB V](https://www.gesetze-im-internet.de/sgb_5/__62.html) (Belastungsgrenze),
  [§ 3 Entgeltfortzahlungsgesetz](https://www.gesetze-im-internet.de/entgfg/__3.html)

## Entwicklung

Die Logik (Lesen der Dokumente, Auswertung, Kalender) läuft ohne Home Assistant und ist getestet:
`pip install pytest pyyaml pypdf reportlab` und `python -m pytest tests`. Alle Beispieldokumente in `tests/` sind
erfunden.

Lizenz: MIT

## Haftungsausschluss

Privates Hobbyprojekt – kostenlos und ohne Gewähr. Die Nutzung erfolgt auf eigene Gefahr; prüfe Ergebnisse und
Einstellungen selbst, bevor du dich darauf verlässt.

*Private hobby project, provided free of charge and without any warranty – use at your own risk.*
