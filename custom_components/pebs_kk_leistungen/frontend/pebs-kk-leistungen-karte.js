/* peBs Krankenkassenleistungen – Karte
 * Wird von der Integration ausgeliefert und auf allen Dashboards geladen: type: custom:pebs-kk-leistungen-karte
 * Daten kommen über den Websocket-Befehl pebs_kk_leistungen/daten (nur Administratoren, wenn so eingestellt),
 * Änderungen über die Dienste der Integration. Diagramme: eigenes SVG, feste Farbe je Bereich (hell/dunkel),
 * Tooltip und Tabellenansicht zu jedem Diagramm.
 * Optionen: tab (Start-Reiter), person (Schlüssel oder person.xyz), titel.
 */
const VERSION = "1.31.1";
const DOMAIN = "pebs_kk_leistungen";
const HERKUNFT = "peBs Krankenkassenleistungen";
const STATUS_SENSOR = "sensor.pebs_kk_status";

// Bereiche in fester Reihenfolge = feste Farbe (Farbe folgt dem Bereich, nie dem Rang)
const BEREICH_REIHE = ["ambulant", "zahn", "krankenhaus", "arznei", "hilfsmittel", "heilmittel", "sonstige"];
const FARBEN = {
  hell: ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
  dunkel: ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
};
const GRAU = { hell: "#b4b4b4", dunkel: "#5a5a5a" };
const STATUS = { gut: "#0aac23", warnung: "#fbb315", ernst: "#f18a59", kritisch: "#dc3c3d" };
const BLAU = ["#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced", "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"];
const TABS = [
  ["uebersicht", "Übersicht", "mdi:view-dashboard-outline"], ["leistungen", "Leistungen", "mdi:format-list-bulleted"],
  ["diagramme", "Diagramme", "mdi:chart-bar"], ["erkrankungen", "Erkrankungen", "mdi:clipboard-pulse-outline"],
  ["medikamente", "Medikamente", "mdi:pill"], ["aerzte", "Ärzte & Einrichtungen", "mdi:stethoscope"],
  ["zahn", "Zahnarzt", "mdi:tooth-outline"], ["krankmeldungen", "Krankmeldungen", "mdi:bed-outline"],
  ["zuzahlung", "Zuzahlungen", "mdi:cash-refund"], ["kommunikation", "Kommunikation", "mdi:email-multiple-outline"], ["dokumente", "Dokumente", "mdi:folder-upload-outline"],
  ["personen", "Personen", "mdi:account-multiple-outline"],
];
const ERKRANKUNG_STATUS = {
  dauerhaft: ["dauerhaft", "mdi:infinity"], mehrfach: ["mehrfach", "mdi:repeat"],
  einmalig: ["einmalig", "mdi:numeric-1-circle-outline"], verdacht: ["Verdacht", "mdi:help-circle-outline"],
};
const QUELLE_ART = {
  leistungsauskunft: "Leistungsauskunft", patientenquittung: "Patientenquittung", medikationsliste: "Medikationsliste",
  au: "Krankmeldung", au_liste: "AU-Liste", eigen: "eigener Eintrag",
};
const QUELLE_NAME = { paperless: "Paperless", drive: "Synology Drive", mail: "Mail", datei: "hochgeladen", eigen: "eigener Eintrag" };
const RICHTUNG_ICON = { eingang: "mdi:arrow-down-bold-circle-outline", ausgang: "mdi:arrow-up-bold-circle-outline", dokument: "mdi:file-document-outline" };
const KANAL_ICON = { email: "mdi:email-outline", brief: "mdi:email-open-outline", telefon: "mdi:phone-outline", app: "mdi:cellphone", persoenlich: "mdi:account-voice", sonstiges: "mdi:dots-horizontal" };
const MONATE = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"];
const SEITE_LISTE = 60;

const fmtZahl = (x, n = 1) => (x === null || x === undefined || Number.isNaN(Number(x)) ? "–" : new Intl.NumberFormat("de-DE", { maximumFractionDigits: n }).format(x));
const fmtEur = new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR" });
const eur = (x) => (x === null || x === undefined || Number.isNaN(Number(x)) ? "–" : fmtEur.format(x));
const fmtEingabe = (x) => (x === null || x === undefined || x === "" || Number.isNaN(Number(x)) ? "" : Number(x).toFixed(2).replace(".", ","));
// Betrag aus einem Eingabefeld: „1.234,56“, „1234.56“ oder „12,5 €“ → Zahl; leer → 0, unlesbar → NaN
const zahlLesen = (s) => {
  let t = String(s ?? "").trim().replace(/[€\s]/g, "");
  if (!t) return 0;
  if (t.includes(",")) t = t.replace(/\./g, "").replace(",", ".");
  const x = Number(t);
  return Number.isFinite(x) ? x : NaN;
};
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
/* Groß ansehen, zoomen und drucken in der gemeinsamen Ansicht des peBs Assistenten (ab dessen 1.122.0; gleich in allen
   peBs-Karten): Merkmal für einen Link, Knopf oder ein Bild, den Tipp fängt der Assistent ab. Ohne ihn bleibt ein Link ein
   gewöhnlicher Link; Knöpfe nur zeigen, wenn pebsAnsehenDa(). pebsPaperless: Merkmal für einen Link nach Paperless. */
const pebsAnsehen = (o) => ` data-pebs-ansehen="${esc(JSON.stringify(o))}"`;
const pebsAnsehenDa = () => typeof window.pebsAssistent?.ansehen === "function";
/* Liste drucken (ab peBs Assistent 1.124.0, gleich in allen peBs-Karten mit einer Druck-Liste): Seiten in der gemeinsamen
   Ansicht, gleich mit den Druckangaben – geht auch in der App. Ohne den Assistenten false: dann das Browserfenster. */
const pebsListe = (hass, o) => {
  const pa = window.pebsAssistent;
  if (typeof pa?.liste !== "function" || !pa.da(hass)) return false;
  pa.liste(hass, o);
  return true;
};
const pebsPaperless = (link, titel) => {
  const m = /\/documents\/(\d+)\/(?:details|preview)/.exec(link || "");
  return m ? pebsAnsehen({ paperless_id: Number(m[1]), titel: titel || `Paperless #${m[1]}`, link }) : "";
};
// Was du früher zur selben Sache geantwortet hast (lernen.py)
const wissenHtml = (x) => (x?.wissen?.satz ? `<p class="pebs-wissen"><ha-icon icon="mdi:school-outline"></ha-icon><span>${esc(x.wissen.satz)}</span></p>` : "");
const datum = (iso) => {
  if (!iso) return "–";
  const s = String(iso).slice(0, 10);
  return s.length === 10 ? `${s.slice(8, 10)}.${s.slice(5, 7)}.${s.slice(0, 4)}` : s;
};
const zeitraum = (von, bis) => (!bis || bis === von ? datum(von) : `${datum(von)} – ${datum(bis)}`);
const heuteIso = () => new Date().toISOString().slice(0, 10);
const tageBis = (iso) => Math.round((new Date(String(iso).slice(0, 10)) - new Date(heuteIso())) / 86400000);
const norm = (s) => String(s ?? "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
const mz = (n, eins, viele) => `${fmtZahl(n, 0)} ${Number(n) === 1 ? eins : viele}`;
const tage = (n) => mz(n, "Tag", "Tage");
// ab 1.14.0: Hinweise abhaken – dieselben Zustände wie „Zu tun“ im peBs Assistenten (gleiche Schlüssel und Texte).
// Abgeschlossen sind erledigt und die drei ohne Tun (nichts zu tun, nein – mache ich nicht, ignoriert); „später“ stellt
// einen Hinweis bis zu einem Tag zurück.
const AUFGABE_STATUS = [["offen", "offen"], ["zu_pruefen", "zu prüfen"], ["zu_klaeren", "zu klären"], ["wartet", "wartet auf Antwort"], ["erledigt", "erledigt"], ["hat_sich_erledigt", "nichts zu tun"], ["abgelehnt", "nein – mache ich nicht"], ["ignoriert", "ignoriert"], ["falsch", "stimmt nicht"]];
const STATUS_NAME = { ...Object.fromEntries(AUFGABE_STATUS), spaeter: "später" };
const STATUS_ABSCHLUSS = ["erledigt", "hat_sich_erledigt", "abgelehnt", "ignoriert", "falsch"];
const STATUS_OHNE_TUN = { hat_sich_erledigt: "mdi:minus-circle-outline", abgelehnt: "mdi:close-circle-outline", ignoriert: "mdi:cancel", falsch: "mdi:alert-remove-outline" };
const tagIso = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
const tagPlus = (n) => { const d = new Date(); d.setHours(12, 0, 0, 0); d.setDate(d.getDate() + n); return tagIso(d); };
const monatPlus = (n) => {
  const d = new Date(); d.setHours(12, 0, 0, 0);
  const t = d.getDate(); d.setDate(1); d.setMonth(d.getMonth() + n);
  d.setDate(Math.min(t, new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()));
  return tagIso(d);
};
const tagText = (iso) => new Date(`${String(iso).slice(0, 10)}T12:00:00`).toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit" });
const SPAETER_WAHL = [["Morgen", () => tagPlus(1)], ["In 3 Tagen", () => tagPlus(3)], ["In 1 Woche", () => tagPlus(7)], ["In 2 Wochen", () => tagPlus(14)], ["In 1 Monat", () => monatPlus(1)]];
// Auswahl an jedem Hinweis: was noch zu tun ist (mit „später …“), darunter die Abschlüsse – wie im Assistenten
const EIGENE_ANTWORTEN = new Set();
const stEsc = (t) => String(t == null ? "" : t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
// eigene Antworten (ab 1.24): Wert „eigen:<Text>“, gesammelt aus den Hinweisen, die eine tragen
const statusWahl = (st, spaeter = "", eigen = "") => {
  if (eigen) EIGENE_ANTWORTEN.add(String(eigen));
  const eigene = [...EIGENE_ANTWORTEN].sort((a, b) => a.localeCompare(b, "de")).map((t) => [`eigen:${t}`, t]);
  const wahl = eigen ? `eigen:${eigen}` : st;
  return [
    ["noch zu tun", [...AUFGABE_STATUS.filter(([k]) => !STATUS_ABSCHLUSS.includes(k)), ["spaeter", st === "spaeter" && spaeter ? `später – ab ${tagText(spaeter)}` : "später …"]]],
    ["abschließen", AUFGABE_STATUS.filter(([k]) => STATUS_ABSCHLUSS.includes(k))],
    ...(eigene.length ? [["eigene Antworten", eigene]] : []),
  ].map(([titel, liste]) => `<optgroup label="${titel}">${liste.map(([k, n]) => `<option value="${stEsc(k)}" ${k === wahl ? "selected" : ""}>${stEsc(n)}</option>`).join("")}</optgroup>`).join("");
};
// Rechnungen aus „Zu überweisen“ (peBs Assistent), die nach Gesundheit klingen – unter Hinweisen zu Zuzahlungen
const ZAHLUNG_WOERTER = ["zuzahlung", "eigenanteil", "klinik", "krankenhaus", "reha", "apotheke", "praxis", "arzt", "zahnarzt", "physio", "therap", "labor", "medizin", "sanitat", "orthop", "hilfsmittel", "pflegedienst", "krankenkasse", "krankenversicherung", "krankentransport"];
// Dokumente unter Hinweisen zeigt die Karte mit pdf.js aus dem peBs Assistenten (frontend/pdfjs, dort gleiche Version);
// ohne den Assistenten oder bei einem Fehler: „In neuem Fenster öffnen“
const PDFJS_BASIS = "/pebs_assistent_dateien/pdfjs/";
const PDFJS_STAND = "6.2.108";
const DOK_ZOOM = [0.5, 0.75, 1, 1.5, 2, 3];
const DOK_MERKEN = 4;

// ------------------------------------------------------------------ Position halten (gleich in allen peBs-Karten)
// Was man antippt, bleibt beim Neuzeichnen der Karte genau an seiner Stelle auf dem Bildschirm – auch wenn sie kurz
// nachlädt (solange hält die Karte ihre Höhe). Verschwindet es (z. B. ein erledigter Eintrag), rückt das Nächste an
// seine Stelle. Zeichnet die Karte ohne Tippen neu (neue Daten), bleibt stehen, was oben im Bild ist. Rollt man selbst
// (Wischen, Mausrad, Tasten), tippt man außerhalb der Karte oder ändert sich die Größe des Bildes (Tastatur auf dem
// Handy), hält der Baustein nichts mehr fest; Elemente in einem Fenster über der Seite hält er nie. Von selbst rollt
// eine Karte nie mehr ganz nach oben: PebsPosition.zeigen(el) bringt Aufgeklapptes nur so weit ins Bild, dass sein
// Anfang zu sehen ist ({ ganz: true }: das ganze Element, wenn es passt); nur Sprünge aus einer anderen Karte dürfen
// mit { oben: true } an den oberen Rand. Erkannt werden Elemente am Merkmal (data-…, id, name, for, href; sonst Tag und
// Klassen) und ihrer Nummer darunter – so übersteht der Halt das Neuzeichnen (innerHTML).
// „Weitere zeigen“ (Attribut data-pebs-weiter am Knopf, bei Umschaltern nur im zugeklappten Zustand): gehalten wird,
// was über dem Knopf steht, nicht der Knopf oder das Nächste – neue Zeilen wachsen nach unten, die Ansicht bleibt stehen.
// Einbinden: PebsPosition.anbinden(this.shadowRoot) direkt nach attachShadow; mehrfaches Anbinden schadet nicht.
class PebsPosition {
  static anbinden(wurzel) {
    if (!wurzel || typeof MutationObserver === "undefined" || typeof wurzel.addEventListener !== "function") return null;
    let p = PebsPosition.gebunden.get(wurzel);
    if (!p) {
      try {
        p = new PebsPosition(wurzel);
      } catch (_e) {
        return null; // Tests ohne echtes DOM: ohne Halt
      }
      PebsPosition.gebunden.set(wurzel, p);
    }
    return p;
  }

  // Element ins Bild bringen, ohne zu springen: nur wenn sein Anfang nicht zu sehen ist, und nur so weit wie nötig.
  static zeigen(el, { oben = false, ganz = false, glatt = true } = {}) {
    if (!el?.isConnected || typeof el.getBoundingClientRect !== "function") return;
    for (const w of [el.shadowRoot, el.getRootNode?.()]) {
      const p = w && PebsPosition.gebunden.get(w);
      if (!p) continue;
      p.loslassen(); // die Karte will selbst dorthin – nichts mehr festhalten …
      p.frei = Date.now() + 1200; // … auch nicht beim gleich folgenden Neuzeichnen
    }
    const r = el.getBoundingClientRect();
    if (!r.height && !r.width) return;
    const kopf = PebsPosition.kopf(el);
    const hoehe = window.innerHeight || document.documentElement.clientHeight || 0;
    let dy = 0;
    if (oben || r.top < kopf) dy = r.top - kopf - 8;
    else {
      // so viel vom Anfang soll zu sehen sein: ein Drittel des Bildes – mit ganz das ganze Element, wenn es passt
      const passt = ganz && r.height <= hoehe - kopf - 16;
      const anfang = passt ? r.height : Math.min(r.height, Math.max(80, (hoehe - kopf) * 0.33));
      if (r.top + anfang > hoehe) dy = Math.min(r.top + anfang - hoehe + 8, r.top - kopf - 8);
    }
    if (Math.abs(dy) >= 1) PebsPosition.rollen(el, dy, glatt);
  }

  // Unterkante der Kopfleiste von Home Assistant (Titel und Tabs) – darunter beginnt das Sichtbare
  static kopf(start) {
    let n = start;
    for (let i = 0; i < 40 && n; i += 1) {
      const host = n.getRootNode?.()?.host;
      if (!host) break;
      if (host.localName === "hui-root") {
        const r = host.shadowRoot?.querySelector(".header")?.getBoundingClientRect();
        if (r) return r.height > 0 ? Math.max(0, r.bottom) : 0;
        break;
      }
      n = host;
    }
    try {
      const h = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--header-height"));
      return Number.isFinite(h) && h > 0 ? h : 56;
    } catch (_e) {
      return 56;
    }
  }

  // Der Bereich, in dem die Karte rollt (in Home Assistant meist die ganze Seite)
  static rollbar(start) {
    for (let n = start; n;) {
      n = n.assignedSlot || n.parentElement || n.parentNode?.host || null;
      if (!n || n === document.body || n === document.documentElement) break;
      let oy = "";
      try {
        oy = getComputedStyle(n).overflowY;
      } catch (_e) {
        oy = "";
      }
      if (["auto", "scroll", "overlay"].includes(oy) && n.scrollHeight > n.clientHeight + 1) return n;
    }
    return document.scrollingElement || document.documentElement;
  }

  // Rollen; gibt den Bereich zurück und wie weit er sich (sofort) bewegt hat
  static rollen(start, dy, glatt = false) {
    const s = PebsPosition.rollbar(start);
    const vorher = s.scrollTop;
    let ruhig = false;
    try {
      ruhig = matchMedia("(prefers-reduced-motion: reduce)").matches;
    } catch (_e) {
      ruhig = false;
    }
    try {
      s.scrollBy({ top: dy, behavior: glatt && !ruhig ? "smooth" : "instant" });
    } catch (_e) {
      s.scrollTop += dy;
    }
    return { s, bewegt: s.scrollTop - vorher };
  }

  // Merkmal eines Elements, das das Neuzeichnen übersteht (leer: keins)
  static merkmal(el) {
    if (!el || el.nodeType !== 1 || !el.attributes) return "";
    const teile = [];
    for (const a of el.attributes) {
      const stark = (a.name.startsWith("data-") && !a.name.startsWith("data-pebs")) ||
        ["id", "name", "for", "href"].includes(a.name);
      if (stark && a.value.length <= 300) teile.push(`[${a.name}="${window.CSS.escape(a.value)}"]`);
    }
    if (teile.length) return el.localName + teile.join("");
    const klassen = [...(el.classList || [])].filter((k) => !/^(auf|zu|offen|aktiv|an|aus|busy|laeuft|neu|gewaehlt|markiert)$/.test(k));
    return klassen.length ? el.localName + klassen.map((k) => `.${window.CSS.escape(k)}`).join("") : "";
  }

  static global() {
    if (PebsPosition.angemeldet) return;
    PebsPosition.angemeldet = true;
    const nutzer = () => {
      const t = Date.now();
      for (const p of PebsPosition.alle) {
        if (!p.wurzel.host?.isConnected) PebsPosition.alle.delete(p); // kommt beim nächsten Tippen wieder dazu
        p.bewegt = t;
        p.loslassen();
      }
    };
    let startY = null;
    window.addEventListener("wheel", nutzer, { passive: true, capture: true });
    window.addEventListener("touchstart", (ev) => { startY = ev.touches?.[0]?.clientY ?? null; }, { passive: true, capture: true });
    window.addEventListener("touchmove", (ev) => {
      const y = ev.touches?.[0]?.clientY;
      if (startY === null || y === undefined || Math.abs(y - startY) > 10) nutzer(); // kleines Zittern beim Tippen zählt nicht
    }, { passive: true, capture: true });
    window.addEventListener("keydown", (ev) => {
      const t = ev.composedPath?.()[0];
      if (t && (t.isContentEditable || ["input", "textarea", "select"].includes(t.localName))) return;
      if (["PageDown", "PageUp", "ArrowDown", "ArrowUp", "Home", "End", " "].includes(ev.key)) nutzer();
    }, true);
    // Ein Tipp außerhalb einer Karte (auch auf die Bildlaufleiste) beendet ihren Halt
    window.addEventListener("pointerdown", (ev) => {
      const pfad = ev.composedPath?.() || [];
      for (const p of PebsPosition.alle) if (!pfad.includes(p.wurzel)) p.loslassen();
    }, { passive: true, capture: true });
    // Tastatur auf dem Handy, Drehen, anderes Fenster: das Bild ändert sich – der Browser rollt dann selbst
    window.addEventListener("resize", nutzer, { passive: true });
    window.visualViewport?.addEventListener("resize", nutzer, { passive: true });
  }

  constructor(wurzel) {
    this.wurzel = wurzel;
    this.halt = null; // nach dem Tippen: { kette, seit, ende, max, hoehe }
    this.oben = null; // ohne Tippen: was oben im Bild ist
    this.bewegt = 0;
    this.gerollt = 0;
    this.min = null;
    this.box = null;
    this.uhr = null;
    this.bild = 0;
    this.frei = 0; // bis dahin hält der Baustein nichts fest (die Karte rollt selbst, zeigen)
    const merken = (ev) => this.tippen(ev);
    wurzel.addEventListener("pointerdown", merken, true);
    wurzel.addEventListener("click", merken, true);
    wurzel.addEventListener("change", merken, true);
    wurzel.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") merken(ev); }, true);
    PebsPosition.global();
    this.zeichnenAbfangen();
    this.beob = new MutationObserver(() => this.neu());
    this.beob.observe(wurzel, { childList: true, subtree: true });
  }

  // Zeichnet die Karte alles neu (wurzel.innerHTML = …), ist die neue ha-card einen Moment lang leer. Der Browser
  // rollte dann ganz nach oben. Deshalb vorher die Höhe festhalten; neu() gibt sie wieder frei.
  zeichnenAbfangen() {
    const art = typeof ShadowRoot === "undefined" ? null : Object.getOwnPropertyDescriptor(ShadowRoot.prototype, "innerHTML")
      || Object.getOwnPropertyDescriptor(window.Element?.prototype || {}, "innerHTML");
    if (!art?.set || !(this.wurzel instanceof ShadowRoot)) return;
    const p = this;
    Object.defineProperty(this.wurzel, "innerHTML", {
      configurable: true,
      get() { return art.get.call(this); },
      set(html) {
        const host = this.host;
        if (!p.min && host?.isConnected && host.style) {
          const h = host.getBoundingClientRect().height;
          if (h && PebsPosition.rollbar(host).scrollTop >= 1) {
            p.min = { alt: host.style.minHeight };
            host.style.minHeight = `${Math.round(h)}px`;
          }
        }
        art.set.call(this, html);
      },
    });
  }

  // Die neue ha-card, solange sie ihren Inhalt noch nicht zeigt (Lit zeichnet erst im nächsten Schritt)
  unfertig() {
    const k = this.wurzel.querySelector("ha-card");
    return k?.shadowRoot && !k.shadowRoot.querySelector("slot") ? k : null;
  }

  tippen(ev) {
    const jetzt = Date.now();
    if (ev.type !== "pointerdown" && this.halt && jetzt - this.halt.seit < 800) return; // schon gemerkt
    const host = this.wurzel.host;
    if (!host?.isConnected) return;
    const pfad = ev.composedPath?.() || [];
    const ziel = pfad.find((n) => n?.nodeType === 1 && n.getRootNode?.() === this.wurzel);
    const kette = [];
    for (let el = ziel; el && kette.length < 8; el = el.parentElement) {
      const k = this.eintrag(el);
      if (k) kette.push(k);
    }
    // Eindeutige Merkmale (data-…, id) zuerst: Klassen allein treffen nach dem Aufklappen leicht die nächste Zeile
    kette.sort((a, b) => b.sel.includes("[") - a.sel.includes("["));
    const oben = this.obenFinden();
    if (oben) kette.push(oben); // zur Not: was oben im Bild ist
    const weiter = pfad.find((n) => n?.nodeType === 1 && n.hasAttribute?.("data-pebs-weiter"));
    const fest = weiter ? this.darueber(weiter) : null;
    if (fest) kette.splice(0, kette.length, fest);
    if (!kette.length) return;
    PebsPosition.alle.add(this);
    this.anschliessen();
    this.mindestEnde();
    this.halt = { kette, seit: jetzt, ende: jetzt + PebsPosition.FENSTER, max: jetzt + PebsPosition.MAX,
      hoehe: host.getBoundingClientRect().height || 0 };
    this.wecker();
  }

  // Was über einem Knopf „Weitere zeigen“ steht (am Knopf hochsteigen, bis davor etwas mit Merkmal kommt)
  darueber(knopf) {
    for (let n = knopf; n && n.getRootNode?.() === this.wurzel; n = n.parentElement) {
      const oben = n.getBoundingClientRect().top;
      for (let v = n.previousElementSibling; v; v = v.previousElementSibling) {
        const k = v.getBoundingClientRect().bottom <= oben + 1 ? this.eintrag(v) : null;
        if (k) return { ...k, danach: null, davor: null };
      }
    }
    return null;
  }

  eintrag(el) {
    const sel = PebsPosition.merkmal(el);
    if (!sel) return null;
    const r = el.getBoundingClientRect();
    if (!r.height && !r.width) return null;
    return { sel, nr: this.nummer(el, sel), top: r.top, danach: this.nachbar(el, "nextElementSibling"),
      davor: this.nachbar(el, "previousElementSibling") };
  }

  nachbar(el, richtung) {
    let n = el[richtung];
    for (let i = 0; n && i < 6; i += 1, n = n[richtung]) {
      const sel = PebsPosition.merkmal(n);
      const r = n.getBoundingClientRect();
      if (sel && (r.height || r.width)) return { sel, nr: this.nummer(n, sel), top: r.top };
    }
    return null;
  }

  nummer(el, sel) {
    try {
      return Math.max(0, [...this.wurzel.querySelectorAll(sel)].indexOf(el));
    } catch (_e) {
      return 0;
    }
  }

  finden(sel, nr) {
    try {
      return this.wurzel.querySelectorAll(sel)[nr] || null;
    } catch (_e) {
      return null;
    }
  }

  // Nach dem Neuzeichnen (MutationObserver – noch vor dem nächsten Bild)
  neu(versuch = 0) {
    const jetzt = Date.now();
    if (this.halt && jetzt > this.halt.ende) this.loslassen(false);
    const host = this.wurzel.host;
    if (!host?.isConnected) {
      this.mindestEnde();
      return;
    }
    const karte = versuch < 5 ? this.unfertig() : null;
    if (karte) { // erst messen, wenn die ha-card fertig ist – noch vor dem nächsten Bild, notfalls im nächsten
      const weiter = () => this.neu(versuch + 1);
      if (versuch < 4) Promise.resolve(karte.updateComplete).then(weiter, weiter);
      else requestAnimationFrame(weiter);
      return;
    }
    PebsPosition.alle.add(this);
    this.anschliessen(); // ab jetzt merkt sich der Baustein beim Rollen, was oben im Bild ist
    if (jetzt < this.frei) {
      // die Karte rollt gerade selbst (zeigen) – nichts festhalten
    } else if (this.halt) {
      this.halt.ende = Math.min(this.halt.max, Math.max(this.halt.ende, jetzt + PebsPosition.NACHLAUF));
      this.mindestHalten(); // erst die Höhe halten, dann messen – sonst rollt der Browser schon nach oben
      if (this.halten(this.halt.kette, true)) this.mindestEnde();
      this.wecker();
    } else if (this.oben && jetzt - this.bewegt > 400 && jetzt - this.gerollt > 200) {
      this.halten([this.oben], false); // nicht, während die Seite noch rollt (Schwung nach dem Wischen)
    }
    if (!this.halt) this.mindestEnde();
    this.oben = this.obenFinden();
  }

  halten(kette, tipp) {
    for (const k of kette) {
      let el = this.finden(k.sel, k.nr);
      let soll = k.top;
      if (!el && k.danach) el = this.finden(k.danach.sel, k.danach.nr); // das Nächste rückt an die Stelle
      if (!el && k.davor) {
        el = this.finden(k.davor.sel, k.davor.nr);
        soll = k.davor.top;
      }
      if (!el) continue;
      const r = el.getBoundingClientRect();
      if (!r.height && !r.width) continue;
      const dy = r.top - soll;
      if (Math.abs(dy) < 1) return true;
      const { s, bewegt } = PebsPosition.rollen(this.wurzel.host, dy, false);
      if (Math.abs(bewegt) >= 1 && Math.abs(el.getBoundingClientRect().top - r.top) < 0.5) {
        // bleibt beim Rollen stehen (z. B. in einem Fenster über der Seite): zurück, das Nächste versuchen
        try {
          s.scrollBy({ top: -bewegt, behavior: "instant" });
        } catch (_e) {
          s.scrollTop -= bewegt;
        }
        continue;
      }
      return true;
    }
    return !tipp;
  }

  // Was oben im Bild ist (nur wenn die Karte oben aus dem Bild ragt)
  obenFinden() {
    const host = this.wurzel.host;
    if (!host?.isConnected || typeof this.wurzel.elementFromPoint !== "function") return null;
    const kopf = PebsPosition.kopf(host);
    const h = host.getBoundingClientRect();
    if (h.top >= kopf || h.bottom <= kopf + 20) return null;
    const x = Math.min(Math.max(h.left + h.width / 2, 1), (window.innerWidth || 1) - 1);
    let el = this.wurzel.elementFromPoint(x, kopf + 12);
    for (; el && el.getRootNode?.() === this.wurzel; el = el.parentElement) {
      const k = this.eintrag(el);
      if (k) return k;
    }
    return null;
  }

  anschliessen() {
    const s = PebsPosition.rollbar(this.wurzel.host);
    if (s === this.box) return;
    const auf = s === document.scrollingElement || s === document.documentElement ? window : s;
    if (this.box) (this.box === document.scrollingElement || this.box === document.documentElement ? window : this.box)
      .removeEventListener("scroll", this.beimRollen);
    this.beimRollen = this.beimRollen || (() => {
      this.gerollt = Date.now();
      if (this.bild) return;
      this.bild = requestAnimationFrame(() => {
        this.bild = 0;
        if (!this.halt) this.oben = this.obenFinden();
      });
    });
    auf.addEventListener("scroll", this.beimRollen, { passive: true });
    this.box = s;
  }

  mindestHalten() {
    const host = this.wurzel.host;
    if (this.min || !host?.style || !this.halt?.hoehe) return;
    this.min = { alt: host.style.minHeight };
    host.style.minHeight = `${Math.round(this.halt.hoehe)}px`;
  }

  mindestEnde() {
    const host = this.wurzel.host;
    if (!this.min) return;
    if (host?.style) host.style.minHeight = this.min.alt;
    this.min = null;
  }

  wecker() {
    clearTimeout(this.uhr);
    const h = this.halt;
    if (!h) return;
    this.uhr = setTimeout(() => {
      if (this.halt === h && Date.now() >= h.ende) this.loslassen();
      else if (this.halt === h) this.wecker();
    }, Math.max(50, h.ende - Date.now() + 20));
  }

  loslassen(freigeben = true) {
    this.halt = null;
    clearTimeout(this.uhr);
    if (freigeben) this.mindestEnde();
  }
}
PebsPosition.gebunden = new WeakMap();
PebsPosition.alle = new Set();
PebsPosition.angemeldet = false;
PebsPosition.FENSTER = 2500; // so lange nach dem Tippen hält der Baustein fest …
PebsPosition.NACHLAUF = 1500; // … und nach jedem Neuzeichnen noch so lange (die Antwort des Diensts kommt später) …
PebsPosition.MAX = 10000; // … höchstens aber so lange

// ------------------------------------------------------------------ Rückmeldung beim Speichern (gleich in allen peBs-Karten)
// Der gedrückte Knopf blinkt „Wird gespeichert …“, danach steht dort „✓ Gespeichert“ oder „✗ Nicht gespeichert“ mit dem
// Grund darunter. Der Zustand hängt am Merkmal des Knopfs (Aktion, Formular, Kennung, Beschriftung) und übersteht so
// das Neuzeichnen der Karte. arbeit() meldet: false = nicht gespeichert, Text = nicht gespeichert mit Grund,
// Fehler werfen = nicht gespeichert mit Fehlertext, null = abgebrochen bzw. Rückfrage (keine Anzeige),
// alles andere = gespeichert.
class PebsSpeichern {
  constructor(wurzel) {
    this.wurzel = wurzel;
    this.stand = null;
    this.geaendert = new Set();
    try {
      const blatt = new CSSStyleSheet();
      blatt.replaceSync(PebsSpeichern.STIL);
      wurzel.adoptedStyleSheets = [...wurzel.adoptedStyleSheets, blatt];
    } catch (e) {
      /* ohne eigenen Stil: nur der Text am Knopf wechselt */
    }
    this.beobachter = typeof MutationObserver === "undefined" ? null : new MutationObserver(() => this.anwenden());
  }

  static merkmal(knopf) {
    const attr = (el) => [...el.attributes]
      .filter((a) => /^(data-|id$|name$|value$|type$)/.test(a.name))
      .map((a) => `${a.name}=${a.value}`).join(",");
    const teile = [`${knopf.tagName}[${attr(knopf)}]`];
    const form = knopf.closest("form");
    if (form) {
      teile.push(`form[${attr(form)}]`);
      form.querySelectorAll('input[type="hidden"]').forEach((i) => teile.push(`${i.name}=${i.value}`));
    }
    for (let el = knopf.parentElement; el; el = el.parentElement) {
      const d = el.dataset || {};
      if (el !== form && (d.id || d.key || d.uid)) {
        teile.push(`${el.tagName}[${d.id || ""},${d.key || ""},${d.uid || ""}]`);
        break;
      }
    }
    teile.push(knopf._pebsSp ? knopf._pebsSp.text : (knopf.textContent || "").trim());
    return teile.join("|");
  }

  // arbeit ausführen und den Stand am Knopf zeigen; texte: {laeuft, ok, fehler} ersetzt die Standardtexte
  async speichern(knopf, arbeit, texte = {}) {
    if (!knopf || !knopf.isConnected) return arbeit();
    const merkmal = PebsSpeichern.merkmal(knopf);
    if (this.stand && this.stand.merkmal === merkmal && this.stand.phase === "laeuft") return undefined; // läuft schon
    this.beenden();
    const s = {
      merkmal, phase: "laeuft", grund: "",
      texte: { laeuft: "Wird gespeichert …", ok: "✓ Gespeichert", fehler: "✗ Nicht gespeichert", ...texte },
    };
    this.stand = s;
    this.anwenden();
    const beginn = Date.now();
    let ergebnis;
    let grund = "";
    try {
      ergebnis = await arbeit();
    } catch (e) {
      ergebnis = false;
      grund = String(e?.message || e || "");
    }
    if (ergebnis === null && !grund) {
      if (this.stand === s) this.beenden();
      return null;
    }
    if (typeof ergebnis === "string") grund = ergebnis;
    const ok = ergebnis !== false && typeof ergebnis !== "string" && !grund;
    const rest = 450 - (Date.now() - beginn); // „Wird gespeichert …“ kurz sichtbar lassen
    if (rest > 0) await new Promise((fertig) => setTimeout(fertig, rest));
    if (this.stand !== s) return ergebnis;
    s.phase = ok ? "ok" : "fehler";
    s.grund = ok ? "" : grund;
    this.anwenden();
    clearTimeout(this.uhr);
    this.uhr = setTimeout(() => {
      if (this.stand === s) this.beenden();
    }, ok ? 2500 : 6000);
    return ergebnis;
  }

  anwenden() {
    const s = this.stand;
    if (!s || !this.wurzel) return;
    this.beobachter?.disconnect();
    try {
      for (const k of this.wurzel.querySelectorAll("button")) {
        const merk = k._pebsSp ? k._pebsSp.merkmal : PebsSpeichern.merkmal(k);
        if (merk === s.merkmal) this.zeigen(k, s);
      }
    } finally {
      this.beobachter?.observe(this.wurzel, { childList: true, subtree: true });
    }
  }

  zeigen(k, s) {
    if (!k._pebsSp) {
      k._pebsSp = { merkmal: s.merkmal, html: k.innerHTML, text: (k.textContent || "").trim(), phase: "" };
      this.geaendert.add(k);
    }
    if (k._pebsSp.phase === s.phase) return;
    k._pebsSp.phase = s.phase;
    k.classList.remove("pebs-sp-laeuft", "pebs-sp-ok", "pebs-sp-fehler");
    k.classList.add(`pebs-sp-${s.phase}`);
    k.textContent = s.texte[s.phase];
    if (s.phase === "laeuft") k.setAttribute("aria-busy", "true");
    else k.removeAttribute("aria-busy");
    // Liegt der Knopf nach dem Neuzeichnen in einem zugeklappten Bereich, steht der Stand an dessen Überschrift
    let zu = null;
    for (let el = k.parentElement; el && el !== this.wurzel; el = el.parentElement) {
      if (el.tagName === "DETAILS" && !el.open) zu = el;
    }
    const ueberschrift = zu && zu.querySelector(":scope > summary");
    k._pebsSpMarke?.remove();
    k._pebsSpMarke = null;
    if (ueberschrift) {
      const m = document.createElement("span");
      m.className = `pebs-sp-marke pebs-sp-${s.phase}`;
      m.textContent = s.texte[s.phase];
      ueberschrift.appendChild(m);
      k._pebsSpMarke = m;
    }
    k._pebsSpGrund?.remove();
    if (s.phase === "fehler" && s.grund) {
      const g = document.createElement("span");
      g.className = "pebs-sp-grund";
      g.setAttribute("role", "alert");
      g.textContent = s.grund;
      if (k.parentElement) k.parentElement.appendChild(g); // unter die Knopfreihe, nicht zwischen die Knöpfe
      else k.insertAdjacentElement("afterend", g);
      k._pebsSpGrund = g;
    }
  }

  beenden() {
    clearTimeout(this.uhr);
    this.stand = null;
    this.beobachter?.disconnect();
    for (const k of this.geaendert) {
      k._pebsSpGrund?.remove();
      k._pebsSpMarke?.remove();
      if (k.isConnected && k._pebsSp) {
        k.innerHTML = k._pebsSp.html;
        k.classList.remove("pebs-sp-laeuft", "pebs-sp-ok", "pebs-sp-fehler");
        k.removeAttribute("aria-busy");
      }
      delete k._pebsSp;
      delete k._pebsSpGrund;
      delete k._pebsSpMarke;
    }
    this.geaendert.clear();
  }
}
PebsSpeichern.STIL = `
  .pebs-sp-laeuft { pointer-events:none; cursor:progress; animation:pebs-sp-blinken .9s ease-in-out infinite; }
  .pebs-sp-ok { background:var(--success-color, #43a047) !important; border-color:var(--success-color, #43a047) !important; color:#fff !important; }
  .pebs-sp-fehler { background:var(--error-color, #db4437) !important; border-color:var(--error-color, #db4437) !important; color:#fff !important; }
  .pebs-sp-marke { display:inline-block; margin-left:8px; padding:1px 8px; border-radius:10px; font-size:.78rem; font-weight:600; vertical-align:middle; }
  .pebs-sp-grund { display:block; flex-basis:100%; margin-top:4px; color:var(--error-color, #db4437); font-size:.8rem; line-height:1.3; }
  @keyframes pebs-sp-blinken { 50% { opacity:.35; } }
  @media (prefers-reduced-motion: reduce) { .pebs-sp-laeuft { animation:none; opacity:.6; } }
`;

// ------------------------------------------------------------------ Animierter Aktualisieren-Knopf (gleich in allen peBs-Karten)
// Knöpfe, die Daten neu holen, tragen data-pebs-ak. Gedrückt dreht sich das ⟳, ein Lichtstreifen läuft über den Knopf und
// dort steht „Wird aktualisiert …“; danach steht kurz „Aktualisiert“ mit ✓ (grün) oder „Nicht aktualisiert“ (rot, Grund
// darunter). Läuft eine Aktualisierung im Hintergrund (Zeitplan, anderes Gerät), setzt die Karte data-pebs-ak="laeuft" –
// dann dreht sich der Knopf ebenso (ohne ✓ am Ende). Der Zustand hängt am Merkmal des Knopfs (Aktion,
// Kennung, Beschriftung) und übersteht das Neuzeichnen der Karte; die Drehung läuft dabei ohne Sprung weiter. Eigene
// Texte: data-pebs-ak-text="Wird eingelesen …|Eingelesen|Nicht eingelesen" am Knopf oder optionen beim Drücken.
// Einbinden: PebsAktualisieren.anbinden(shadowRoot) – auch für Fenster mit eigener Wurzel; mehrfaches Anbinden schadet nicht.
// Drücken: PebsAktualisieren.anbinden(wurzel).aktualisieren(knopf, arbeit, optionen). arbeit() meldet: false = nicht
// aktualisiert, Text = nicht aktualisiert mit Grund, Fehler werfen = nicht aktualisiert mit Fehlertext, null = abgebrochen
// (keine Anzeige), alles andere = aktualisiert. optionen: { laeuft, ok, fehler } ersetzt die Texte; warten (ms, Standard
// 15 s): so lange weiterdrehen, wie die Karte den Knopf danach noch als laufend zeigt.
class PebsAktualisieren {
  static anbinden(wurzel) {
    if (!wurzel) return null;
    let a = PebsAktualisieren.gebunden.get(wurzel);
    if (!a) {
      a = new PebsAktualisieren(wurzel);
      PebsAktualisieren.gebunden.set(wurzel, a);
    }
    return a;
  }

  constructor(wurzel) {
    this.wurzel = wurzel;
    this.staende = new Map(); // Merkmal → { phase, beginn, texte, grund }
    this.extern = new Map(); // Merkmal → Beginn einer Aktualisierung, die die Karte als laufend zeigt
    this.geaendert = new Set();
    try {
      const blatt = new CSSStyleSheet();
      blatt.replaceSync(PebsAktualisieren.STIL);
      wurzel.adoptedStyleSheets = [...wurzel.adoptedStyleSheets, blatt];
    } catch (e) {
      /* ohne eigenen Stil: nur Symbol und Text wechseln */
    }
    this.beobachter = typeof MutationObserver === "undefined" ? null : new MutationObserver(() => this.anwenden());
    this.anwenden();
  }

  static merkmal(knopf) {
    if (knopf._pebsAk) return knopf._pebsAk.merkmal;
    const attr = (el) => [...el.attributes]
      .filter((a) => /^(data-|id$|name$|value$|type$)/.test(a.name) && !a.name.startsWith("data-pebs-"))
      .map((a) => `${a.name}=${a.value}`).join(",");
    const teile = [`${knopf.tagName}[${attr(knopf)}]`];
    for (let el = knopf.parentElement; el; el = el.parentElement) {
      const d = el.dataset || {};
      if (d.id || d.key || d.uid) {
        teile.push(`${el.tagName}[${d.id || ""},${d.key || ""},${d.uid || ""}]`);
        break;
      }
    }
    teile.push((knopf.textContent || "").trim());
    return teile.join("|");
  }

  static texte(knopf, s) {
    const [laeuft, ok, fehler] = String(knopf.getAttribute("data-pebs-ak-text") || "").split("|");
    const eigen = Object.fromEntries(Object.entries({ laeuft, ok, fehler }).filter(([, t]) => t));
    return { ...PebsAktualisieren.TEXTE, ...eigen, ...(s ? s.texte : {}) };
  }

  // Zeigt die Karte den Knopf (nach dem Neuzeichnen) als laufend?
  laeuftExtern(merkmal) {
    if (typeof this.wurzel.querySelectorAll !== "function") return false;
    return [...this.wurzel.querySelectorAll('[data-pebs-ak="laeuft"]')].some((k) => PebsAktualisieren.merkmal(k) === merkmal);
  }

  // arbeit ausführen und den Stand am Knopf zeigen
  async aktualisieren(knopf, arbeit, optionen = {}) {
    if (!knopf || !knopf.isConnected) return arbeit();
    if (!knopf.hasAttribute("data-pebs-ak")) knopf.setAttribute("data-pebs-ak", "");
    const merkmal = PebsAktualisieren.merkmal(knopf);
    const alt = this.staende.get(merkmal);
    if (alt && alt.phase === "laeuft") return undefined; // läuft schon
    clearTimeout(alt?.uhr);
    const { warten = 15000, ...texte } = optionen || {};
    const s = { merkmal, phase: "laeuft", beginn: this.extern.get(merkmal) ?? Date.now(), grund: "", texte };
    this.staende.set(merkmal, s);
    this.anwenden();
    const start = Date.now();
    let ergebnis;
    let grund = "";
    try {
      ergebnis = await arbeit();
    } catch (e) {
      ergebnis = false;
      grund = String(e?.message || e || "");
    }
    if (ergebnis === null && !grund) {
      if (this.staende.get(merkmal) === s) this.loesen(merkmal);
      return null;
    }
    if (typeof ergebnis === "string") grund = ergebnis;
    const ok = ergebnis !== false && typeof ergebnis !== "string" && !grund;
    const rest = 1000 - (Date.now() - start); // mindestens eine Umdrehung – man sieht, dass der Druck ankam
    if (rest > 0) await new Promise((fertig) => setTimeout(fertig, rest));
    // Zeigt die Karte noch „läuft“ (Arbeit im Hintergrund), weiterdrehen, bis sie fertig meldet
    const bis = Date.now() + warten;
    while (ok && this.staende.get(merkmal) === s && Date.now() < bis && this.laeuftExtern(merkmal)) {
      await new Promise((fertig) => setTimeout(fertig, 250));
    }
    if (this.staende.get(merkmal) !== s) return ergebnis;
    this.extern.delete(merkmal); // das ✓ kommt von hier, nicht noch einmal vom Ende im Hintergrund
    s.phase = ok ? "ok" : "fehler";
    s.grund = ok ? "" : grund;
    this.anwenden();
    s.uhr = setTimeout(() => {
      if (this.staende.get(merkmal) === s) this.loesen(merkmal);
    }, ok ? 2200 : 6000);
    return ergebnis;
  }

  loesen(merkmal) {
    clearTimeout(this.staende.get(merkmal)?.uhr);
    this.staende.delete(merkmal);
    this.anwenden();
  }

  anwenden() {
    if (!this.wurzel || typeof this.wurzel.querySelectorAll !== "function") return;
    this.beobachter?.disconnect();
    try {
      const jetzt = Date.now();
      const knoepfe = [...this.wurzel.querySelectorAll("[data-pebs-ak]")];
      const gesehen = new Map(); // Merkmal → läuft laut Karte
      for (const k of knoepfe) {
        const m = PebsAktualisieren.merkmal(k);
        gesehen.set(m, gesehen.get(m) || k.getAttribute("data-pebs-ak") === "laeuft");
      }
      // Lauf im Hintergrund zu Ende (oder Knopf nicht mehr zu sehen): einfach wieder normal – das ✓ gibt es nur nach dem Drücken
      for (const m of this.extern.keys()) {
        if (!gesehen.get(m)) this.extern.delete(m);
      }
      for (const [m, laeuft] of gesehen) {
        if (laeuft && !this.extern.has(m)) this.extern.set(m, this.staende.get(m)?.beginn ?? jetzt);
      }
      for (const k of this.geaendert) {
        if (!k.isConnected) {
          k._pebsAkGrund?.remove();
          this.geaendert.delete(k);
        }
      }
      for (const k of knoepfe) {
        const m = PebsAktualisieren.merkmal(k);
        const s = this.staende.get(m);
        const phase = s ? s.phase : this.extern.has(m) ? "laeuft" : "";
        this.zeigen(k, phase, s, s?.beginn ?? this.extern.get(m) ?? jetzt);
      }
    } finally {
      this.beobachter?.observe(this.wurzel, { childList: true, subtree: true, attributes: true, attributeFilter: ["data-pebs-ak"] });
    }
  }

  zeigen(k, phase, s, beginn) {
    if (!phase) {
      if (k._pebsAk) this.zuruecksetzen(k);
      return;
    }
    const grund = phase === "fehler" && s ? s.grund : "";
    if (!k._pebsAk) {
      k._pebsAk = {
        merkmal: PebsAktualisieren.merkmal(k), html: k.innerHTML, phase: "", grund: "",
        titel: k.getAttribute("title"), aria: k.getAttribute("aria-label"),
      };
      this.geaendert.add(k);
    }
    if (k._pebsAk.phase === phase && k._pebsAk.grund === grund) return;
    if (phase === "laeuft" && k._pebsAk.phase !== "laeuft") {
      k.style.setProperty("--pebs-ak-phase", `-${(Date.now() - beginn) % 1000}ms`); // Drehung ohne Sprung fortsetzen
    }
    k._pebsAk.phase = phase;
    k._pebsAk.grund = grund;
    const texte = PebsAktualisieren.texte(k, s);
    const vorlage = document.createElement("template");
    vorlage.innerHTML = k._pebsAk.html;
    const inhalt = vorlage.content;
    const symbol = { laeuft: "mdi:refresh", ok: "mdi:check", fehler: "mdi:alert-circle-outline" }[phase];
    let ikon = inhalt.querySelector("ha-icon");
    if (!ikon) {
      ikon = document.createElement("ha-icon");
      const anderes = inhalt.querySelector("ha-svg-icon, svg");
      if (anderes) anderes.replaceWith(ikon);
      else inhalt.prepend(ikon);
    }
    ikon.setAttribute("icon", symbol);
    ikon.classList.add("pebs-ak-ikon");
    // Beschriftung: der erste Text außerhalb des Symbols bekommt den neuen Text (Leerzeichen davor und danach bleiben),
    // weitere Texte werden leer
    let beschriftet = false;
    const gang = document.createTreeWalker(inhalt, NodeFilter.SHOW_TEXT);
    for (let t = gang.nextNode(); t; t = gang.nextNode()) {
      if (ikon.contains(t) || !t.nodeValue.trim()) continue;
      const [, vor, , nach] = t.nodeValue.match(/^(\s*)([\s\S]*?)(\s*)$/);
      t.nodeValue = beschriftet ? "" : vor + texte[phase] + nach;
      beschriftet = true;
    }
    k.replaceChildren(inhalt);
    k.classList.remove("pebs-ak-laeuft", "pebs-ak-ok", "pebs-ak-fehler");
    k.classList.add(`pebs-ak-${phase}`);
    k.classList.toggle("pebs-ak-rund", !beschriftet);
    if (phase === "laeuft") k.setAttribute("aria-busy", "true");
    else k.removeAttribute("aria-busy");
    const titel = grund ? `${texte[phase]}: ${grund}` : texte[phase];
    k.setAttribute("title", titel);
    if (!beschriftet) k.setAttribute("aria-label", titel);
    k._pebsAkGrund?.remove();
    k._pebsAkGrund = null;
    if (grund && beschriftet) {
      const g = document.createElement("span");
      g.className = "pebs-ak-grund";
      g.setAttribute("role", "alert");
      g.textContent = grund;
      if (k.parentElement) k.parentElement.appendChild(g); // unter die Knopfreihe, nicht zwischen die Knöpfe
      else k.insertAdjacentElement("afterend", g);
      k._pebsAkGrund = g;
    }
  }

  zuruecksetzen(k) {
    const a = k._pebsAk;
    k._pebsAkGrund?.remove();
    k.innerHTML = a.html;
    k.classList.remove("pebs-ak-laeuft", "pebs-ak-ok", "pebs-ak-fehler", "pebs-ak-rund");
    k.removeAttribute("aria-busy");
    k.style.removeProperty("--pebs-ak-phase");
    if (a.titel === null) k.removeAttribute("title");
    else k.setAttribute("title", a.titel);
    if (a.aria === null) k.removeAttribute("aria-label");
    else k.setAttribute("aria-label", a.aria);
    delete k._pebsAk;
    delete k._pebsAkGrund;
    this.geaendert.delete(k);
  }
}
PebsAktualisieren.gebunden = new WeakMap();
PebsAktualisieren.TEXTE = { laeuft: "Wird aktualisiert …", ok: "Aktualisiert", fehler: "Nicht aktualisiert" };
PebsAktualisieren.STIL = `
  [data-pebs-ak] { transition:transform .12s ease, background-color .25s ease, border-color .25s ease, color .25s ease; }
  [data-pebs-ak]:active { transform:scale(.94); }
  [data-pebs-ak] ha-icon { display:inline-flex; transition:transform .45s ease; }
  @media (hover: hover) {
    [data-pebs-ak]:not(.pebs-ak-laeuft, .pebs-ak-ok, .pebs-ak-fehler, :disabled):hover ha-icon { transform:rotate(180deg); }
  }
  .pebs-ak-laeuft, .pebs-ak-ok, .pebs-ak-fehler { position:relative; overflow:hidden; opacity:1 !important; }
  .pebs-ak-laeuft { pointer-events:none; cursor:progress; }
  .pebs-ak-laeuft .pebs-ak-ikon { animation:pebs-ak-drehen 1s linear infinite; animation-delay:var(--pebs-ak-phase, 0ms); }
  .pebs-ak-laeuft:not(.pebs-ak-rund)::after {
    content:""; position:absolute; inset:0; border-radius:inherit; pointer-events:none;
    background:linear-gradient(105deg, transparent 30%, rgba(255,255,255,.5) 50%, transparent 70%) no-repeat;
    background:linear-gradient(105deg, transparent 30%, color-mix(in srgb, currentColor 40%, transparent) 50%, transparent 70%) no-repeat;
    background-size:250% 100%; animation:pebs-ak-streifen 1.4s ease-in-out infinite;
  }
  .pebs-ak-laeuft.pebs-ak-rund { color:var(--primary-color, #03a9f4) !important; animation:pebs-ak-puls 1.2s ease-out infinite; }
  .pebs-ak-ok { background:var(--success-color, #43a047) !important; border-color:var(--success-color, #43a047) !important; color:#fff !important; }
  .pebs-ak-fehler { background:var(--error-color, #db4437) !important; border-color:var(--error-color, #db4437) !important; color:#fff !important;
    animation:pebs-ak-wackeln .45s ease-in-out; }
  .pebs-ak-ok .pebs-ak-ikon { animation:pebs-ak-hupf .5s cubic-bezier(.3, 1.6, .5, 1) both; }
  .pebs-ak-grund { display:block; flex-basis:100%; margin-top:4px; color:var(--error-color, #db4437); font-size:.8rem; line-height:1.3; }
  @keyframes pebs-ak-drehen { to { transform:rotate(360deg); } }
  @keyframes pebs-ak-streifen { from { background-position:130% 0; } to { background-position:-30% 0; } }
  @keyframes pebs-ak-puls {
    from { box-shadow:0 0 0 0 rgba(3, 169, 244, .45); box-shadow:0 0 0 0 color-mix(in srgb, var(--primary-color, #03a9f4) 45%, transparent); }
    to { box-shadow:0 0 0 10px rgba(3, 169, 244, 0); box-shadow:0 0 0 10px color-mix(in srgb, var(--primary-color, #03a9f4) 0%, transparent); }
  }
  @keyframes pebs-ak-hupf { from { transform:scale(.2) rotate(-120deg); opacity:0; } to { transform:none; opacity:1; } }
  @keyframes pebs-ak-wackeln { 20%, 60% { transform:translateX(-3px); } 40%, 80% { transform:translateX(3px); } }
  @media (prefers-reduced-motion: reduce) {
    .pebs-ak-laeuft .pebs-ak-ikon { animation-duration:2.5s; }
    .pebs-ak-laeuft::after, .pebs-ak-laeuft.pebs-ak-rund, .pebs-ak-ok .pebs-ak-ikon, .pebs-ak-fehler { animation:none; }
  }
`;

// ------------------------------------------------------------------ Zeile „Zuletzt aktualisiert“ (gleich in allen peBs-Karten)
// Steht neben jedem Aktualisieren-Knopf: immer mit Datum und Uhrzeit, z. B. „Zuletzt aktualisiert: 27.12.2026, 17:13 Uhr“.
// zeit: ISO-Text, Millisekunden oder leer (dann „noch nie“). Reiner Text ohne HTML.
const pebsStand = (zeit) => {
  const d = new Date(typeof zeit === "string" ? zeit.trim().replace(/^(\d{4}-\d{2}-\d{2}) (?=\d)/, "$1T") : zeit || NaN);
  if (Number.isNaN(d.getTime())) return "Zuletzt aktualisiert: noch nie";
  const z = (n) => String(n).padStart(2, "0");
  return `Zuletzt aktualisiert: ${z(d.getDate())}.${z(d.getMonth() + 1)}.${d.getFullYear()}, ${z(d.getHours())}:${z(d.getMinutes())} Uhr`;
};
// ------------------------------------------------------------------ Ende „Animierter Aktualisieren-Knopf“

// ------------------------------------------------------------------ Suchfeld bleibt beim Tippen stehen
// Mit innerHTML verlor ein Suchfeld nach jedem Buchstaben den Cursor (die Tastatur schloss sich). Deshalb:
// einsetzen() lässt das Suchfeld, in das gerade getippt wird, samt seinen Vorfahren stehen und ersetzt nur alles daneben
// (passt der Aufbau nicht, wie bisher alles). setzen() wählt ein neu gezeichnetes Feld wieder aus – notfalls einen
// Schritt später, denn die neue ha-card zeigt ihren Inhalt erst, wenn Lit gezeichnet hat; vorher wirkt focus() nicht.
class PebsFeld {
  static einsetzen(w, html, sel) {
    const feld = sel ? w.activeElement : null;
    let vorlage = null;
    let neu = null;
    if (feld?.localName === "input" && feld.type === "search" && feld.matches(sel)) {
      vorlage = document.createElement("template");
      vorlage.innerHTML = html;
      neu = vorlage.content.querySelector(sel);
    }
    const kette = (el, wurzel) => { const k = []; for (let n = el; n && n !== wurzel; n = n.parentNode) k.unshift(n); return k; };
    const alt = neu ? kette(feld, w) : [];
    const ziel = neu ? kette(neu, vorlage.content) : [];
    if (!alt.length || alt.length !== ziel.length || alt.some((n, i) => n.localName !== ziel[i].localName)) {
      w.innerHTML = html;
      return;
    }
    let eltern = w;
    let neueEltern = vorlage.content;
    alt.forEach((bleibt, i) => {
      const ersatz = ziel[i];
      for (const n of [...eltern.childNodes]) if (n !== bleibt) n.remove();
      const kinder = [...neueEltern.childNodes];
      const stelle = kinder.indexOf(ersatz);
      for (const n of kinder.slice(0, stelle)) eltern.insertBefore(n, bleibt);
      for (const n of kinder.slice(stelle + 1)) eltern.appendChild(n);
      // Merkmale übernehmen; das Feld selbst bleibt, wie es ist, und eigene Elemente wie ha-card behalten ihre
      if (bleibt !== feld) {
        if (!bleibt.localName.includes("-")) for (const a of [...bleibt.attributes]) if (!ersatz.hasAttribute(a.name)) bleibt.removeAttribute(a.name);
        for (const a of [...ersatz.attributes]) if (bleibt.getAttribute(a.name) !== a.value) bleibt.setAttribute(a.name, a.value);
      }
      eltern = bleibt;
      neueEltern = ersatz;
    });
  }

  static setzen(w, el, a = null, b = a) {
    if (!el || w.activeElement === el) return;
    const versuch = () => {
      el.focus({ preventScroll: true });
      if (w.activeElement !== el) return false;
      try { if (a !== null && a !== undefined) el.setSelectionRange(a, b); } catch (_e) { /* nicht jedes Feld */ }
      return true;
    };
    if (versuch()) return;
    Promise.resolve(w.querySelector("ha-card")?.updateComplete).then(() => {
      if (el.isConnected && !w.activeElement) versuch();
    });
  }
}

// ------------------------------------------------------------------ Auswahllisten von A bis Z (gleich in allen peBs-Karten)
// Regel des Nutzers (30.12.2026): Auswahllisten sind alphabetisch von A bis Z sortiert – deutsch, Groß/klein egal, Umlaute
// beim Grundbuchstaben, Zahlen nach ihrem Wert. Sortiert werden alle <datalist> (Vorschläge beim Tippen) und jedes
// <select> mit dem Attribut data-pebs-az. Oben bleiben Einträge mit leerem Wert („alle“, „automatisch“, „bitte wählen“),
// unten Einträge zum Neuanlegen (Wert beginnt mit „+“ oder „__“, oder ist „-“). Die Auswahl bleibt erhalten. Kein
// data-pebs-az bekommen Listen mit eigener Reihenfolge: Zeiträume, Jahre, Sortierung, Zustand, Einheiten, Stufen.
// Eine <datalist> mit eigener Reihenfolge bekommt data-pebs-az="aus".
// Einbinden: PebsAz.anbinden(shadowRoot) – auch für Fenster mit eigener Wurzel; mehrfaches Anbinden schadet nicht.
class PebsAz {
  static vergleich(a, b) {
    return String(a ?? "").localeCompare(String(b ?? ""), "de", { sensitivity: "base", numeric: true });
  }

  static ordnen(wurzel) {
    for (const liste of wurzel.querySelectorAll("select[data-pebs-az], datalist")) {
      if (liste.getAttribute("data-pebs-az") === "aus") continue;
      const wahl = liste.tagName === "SELECT";
      const vorher = wahl ? liste.value : null;
      let bewegt = false;
      for (const eltern of [liste, ...liste.querySelectorAll("optgroup")]) {
        const alt = [...eltern.children].filter((o) => o.tagName === "OPTION");
        if (alt.length < 2) continue;
        const neu = alt.map((o, i) => {
          const wert = o.hasAttribute("value") ? o.getAttribute("value") : o.textContent.trim();
          const rang = !wahl ? 1 : wert === "" ? 0 : /^(\+|__)|^-$/.test(wert) ? 2 : 1;
          return { o, i, rang, text: (wahl ? o.textContent : wert || o.textContent).trim() };
        }).sort((a, b) => a.rang - b.rang || (a.rang === 1 ? PebsAz.vergleich(a.text, b.text) : 0) || a.i - b.i).map((x) => x.o);
        if (neu.every((o, i) => o === alt[i])) continue;
        const platz = alt.map((o) => { const p = document.createComment(""); eltern.replaceChild(p, o); return p; });
        platz.forEach((p, i) => eltern.replaceChild(neu[i], p));
        bewegt = true;
      }
      if (bewegt && wahl && liste.value !== vorher) liste.value = vorher;
    }
  }

  static anbinden(wurzel) {
    if (!wurzel || PebsAz.gebunden.has(wurzel) || typeof MutationObserver === "undefined") return;
    PebsAz.gebunden.add(wurzel);
    const beobachter = new MutationObserver(() => lauf());
    const lauf = () => {
      beobachter.disconnect(); // das eigene Umsortieren nicht wieder beobachten
      try { PebsAz.ordnen(wurzel); } catch (_e) { /* eine Liste, die sich nicht sortieren lässt, bleibt, wie sie ist */ }
      beobachter.observe(wurzel, { childList: true, subtree: true });
    };
    lauf();
  }
}
PebsAz.gebunden = new WeakSet();
// ------------------------------------------------------------------ Ende „Auswahllisten von A bis Z“

// ------------------------------------------------------------------ Auf- und Zuklappen (gleich in allen peBs-Karten)
// Jeder aufklappbare Bereich (<details>) zeigt rechts in seiner Überschrift einen Doppelpfeil als Markierung: nach unten =
// lässt sich aufklappen, nach oben = ist offen. Die ganze Zeile der Überschrift reagiert auf Tipp und Klick, ein Tipp auf
// eine offene Überschrift klappt den Bereich wieder zu. Ist ein Bereich offen, steht an seinem Ende die Zeile „Zuklappen“
// mit Doppelpfeil nach oben – auch sie reagiert auf ganzer Breite. Danach rollt die Überschrift wieder ins Bild, falls sie
// nach oben hinausgeschoben war. Am Aufbau der Karte ändert sich nichts: Pfeil und Zeile unten sind reine Gestaltung
// (::after), der Tipp auf die Zeile unten wird an der Wurzel abgefangen; die Karte erfährt das Zuklappen wie gewohnt über
// „toggle“. Ausnehmen: <details data-pebs-klapp="aus"> (z. B. Menüs, die nur wie ein Aufklapp-Bereich gebaut sind).
// Bereiche mit eigenem Verfahren (die Karte merkt sich selbst, was offen ist, und zeichnet neu; ab 02.01.2027): In die Zeile
// oben kommt ${PebsKlappen.kopf(offen)} – Doppelpfeil rechts, mit kopf(offen, true) steht davor „aufklappen“ bzw.
// „zuklappen“, mit kopf(offen, false, true) sitzt der Pfeil oben (der aufgeklappte Inhalt steckt in derselben Zeile). Ans
// Ende des offenen Bereichs kommt ${PebsKlappen.fuss(`data-aktion="…"`)} mit genau den data-Angaben der Zeile oben: eine
// Zeile über die ganze Breite, die dasselbe auslöst; danach rollt die Zeile oben wieder ins Bild. Ein kleiner Knopf oder Link,
// der darunter etwas aufklappt, bekommt ${PebsKlappen.kopfKlein(offen)}: kleiner Doppelpfeil hinter dem Text.
// Einbinden: PebsKlappen.anbinden(shadowRoot) – auch für Fenster mit eigener Wurzel; mehrfaches Anbinden schadet nicht.
class PebsKlappen {
  static anbinden(wurzel) {
    if (!wurzel) return null;
    let k = PebsKlappen.gebunden.get(wurzel);
    if (!k) {
      k = new PebsKlappen(wurzel);
      PebsKlappen.gebunden.set(wurzel, k);
    }
    return k;
  }

  constructor(wurzel) {
    this.wurzel = wurzel;
    try {
      const blatt = new CSSStyleSheet();
      blatt.replaceSync(PebsKlappen.stil());
      wurzel.adoptedStyleSheets = [...(wurzel.adoptedStyleSheets || []), blatt];
    } catch (e) {
      return; // ältere Browser oder Tests ohne echtes DOM: ohne Pfeil und ohne Zeile unten
    }
    if (typeof wurzel.addEventListener !== "function") return;
    wurzel.addEventListener("click", (e) => this.klick(e));
    wurzel.addEventListener("click", (e) => this.fussKlick(e), true);
    wurzel.addEventListener("keydown", (e) => {
      if (e.defaultPrevented || (e.key !== "Enter" && e.key !== " ") || !e.target?.classList?.contains("pebs-klapp-fuss")) return;
      e.preventDefault();
      e.target.click();
    });
  }

  // Angaben für die Zeile oben eines Bereichs mit eigenem Verfahren
  static kopf(auf, wort = false, innen = false) {
    return ` data-pebs-kopf="${auf ? "auf" : "zu"}"${wort ? " data-pebs-wort" : ""}${innen ? " data-pebs-innen" : ""}`;
  }

  // kleiner Doppelpfeil hinter einem Knopf oder Link, der darunter etwas aufklappt
  static kopfKlein(auf) {
    return ` data-pebs-auf="${auf ? "auf" : "zu"}"`;
  }

  // Zeile „Zuklappen“ unten; angaben = dieselben data-Angaben wie in der Zeile oben
  static fuss(angaben, text = "Zuklappen") {
    return `<div class="pebs-klapp-fuss" role="button" tabindex="0" ${angaben}>${text}</div>`;
  }

  // Tipp auf „Zuklappen“ unten: Die Karte klappt selbst zu (gleiche data-Angaben) – hier rollt nur die Zeile oben ins Bild
  fussKlick(e) {
    const f = e.target?.closest?.(".pebs-klapp-fuss");
    if (!f || typeof requestAnimationFrame !== "function") return;
    const daten = [...f.attributes].filter((a) => a.name.startsWith("data-") && !/^data-pebs-(kopf|auf|wort|innen|weiter)$/.test(a.name));
    if (!daten.length) return;
    const passt = (el) => daten.every((a) => el.getAttribute(a.name) === a.value);
    const wahl = daten.map((a) => `[${a.name}]`).join("");
    const zeigen = (rest) => {
      const kopf = [...this.wurzel.querySelectorAll(`[data-pebs-kopf]${wahl}, [data-pebs-auf]${wahl}`)].find(passt);
      if (kopf && (kopf.getAttribute("data-pebs-kopf") || kopf.getAttribute("data-pebs-auf")) === "zu") {
        if (typeof PebsPosition !== "undefined" && PebsPosition.zeigen) return PebsPosition.zeigen(kopf);
        const r = kopf.getBoundingClientRect();
        const hoehe = window.innerHeight || document.documentElement.clientHeight;
        if (r.top < 64 || r.top > hoehe - 40) kopf.scrollIntoView({ block: "center", behavior: "auto" });
      } else if (rest) setTimeout(() => zeigen(rest - 1), 120);
    };
    requestAnimationFrame(() => requestAnimationFrame(() => zeigen(5)));
  }

  // Ein Klick, der den Bereich selbst trifft (nicht seinen Inhalt), und zwar in der Zeile ganz unten
  klick(e) {
    const d = e.target;
    if (!d || d.localName !== "details" || !d.open || d.getAttribute("data-pebs-klapp") === "aus") return;
    if (!PebsKlappen.inZeileUnten(d, e.clientY)) return;
    e.preventDefault();
    d.open = false;
    const kopf = d.querySelector(":scope > summary") || d;
    const zeigen = () => {
      const r = kopf.getBoundingClientRect();
      const hoehe = window.innerHeight || document.documentElement.clientHeight;
      if (r.top < 64 || r.bottom > hoehe) kopf.scrollIntoView({ block: "center", behavior: "auto" });
    };
    if (typeof requestAnimationFrame === "function") requestAnimationFrame(zeigen);
    else zeigen();
  }

  static inZeileUnten(d, y) {
    const r = d.getBoundingClientRect();
    let hoehe = 40, rand = 0;
    try {
      const zeile = getComputedStyle(d, "::after"), eigen = getComputedStyle(d);
      const px = (v) => parseFloat(v) || 0;
      hoehe = (px(zeile.height) || 20) + px(zeile.paddingTop) + px(zeile.paddingBottom) + px(zeile.borderTopWidth);
      rand = px(eigen.paddingBottom) + px(eigen.borderBottomWidth);
    } catch (e) {
      /* dann mit den üblichen Maßen */
    }
    return y >= r.bottom - rand - hoehe - 1 && y <= r.bottom;
  }

  static pfeil(pfad) {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="#8a8a8a" d="${pfad}"/></svg>`;
    return `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
  }

  static stil() {
    const K = `details:not([data-pebs-klapp="aus"])`;
    const runter = PebsKlappen.pfeil("M16.59,5.59L18,7L12,13L6,7L7.41,5.59L12,10.17L16.59,5.59M16.59,11.59L18,13L12,19L6,13L7.41,11.59L12,16.17L16.59,11.59Z");
    const hoch = PebsKlappen.pfeil("M7.41,18.41L6,17L12,11L18,17L16.59,18.41L12,13.83L7.41,18.41M7.41,12.41L6,11L12,5L18,11L16.59,12.41L12,7.83L7.41,12.41Z");
    return `
      ${K} > summary { cursor: pointer; list-style: none; position: relative; box-sizing: border-box; padding-right: 30px;
        min-height: 28px; -webkit-tap-highlight-color: transparent; }
      ${K} > summary::-webkit-details-marker { display: none; }
      ${K} > summary::marker { content: ""; }
      ${K} > summary::after { content: ""; position: absolute; right: 4px; top: 50%; width: 22px; height: 22px;
        margin: -11px 0 0; padding: 0; border: 0; transform: none; background: ${runter} center / 22px 22px no-repeat; }
      ${K}[open] > summary::after { background-image: ${hoch}; }
      ${K}[open]::after { content: "Zuklappen"; display: block; box-sizing: content-box; height: 20px; line-height: 20px;
        margin: 8px 0 0; padding: 10px 30px 10px 4px; border-top: 1px solid var(--divider-color, rgba(127, 127, 127, 0.3));
        color: var(--secondary-text-color, #727272); font-size: 13px; font-weight: 400; text-align: left; cursor: pointer;
        background: ${hoch} right 4px center / 22px 22px no-repeat; -webkit-tap-highlight-color: transparent; }
      [data-pebs-kopf] { position: relative; box-sizing: border-box; cursor: pointer; padding-right: 34px !important;
        -webkit-tap-highlight-color: transparent; }
      [data-pebs-kopf][data-pebs-innen] { padding-right: 0 !important; }
      [data-pebs-kopf]::after { content: ""; position: absolute; right: 6px; top: 50%; width: 22px; height: 22px; margin: -11px 0 0;
        padding: 0; border: 0; transform: none; background: #8a8a8a; pointer-events: none;
        -webkit-mask: ${runter} center / 22px 22px no-repeat; mask: ${runter} center / 22px 22px no-repeat; }
      [data-pebs-kopf="auf"]::after { -webkit-mask-image: ${hoch}; mask-image: ${hoch}; }
      [data-pebs-kopf][data-pebs-innen]::after { top: 10px; margin: 0; }
      [data-pebs-kopf][data-pebs-wort] { padding-right: 112px !important; }
      [data-pebs-kopf][data-pebs-wort]::before { content: "aufklappen"; position: absolute; right: 31px; top: 50%; height: 20px;
        margin: -10px 0 0; line-height: 20px; font-size: 12px; font-weight: 600; color: var(--primary-color, #03a9f4);
        white-space: nowrap; pointer-events: none; }
      [data-pebs-kopf="auf"][data-pebs-wort]::before { content: "zuklappen"; }
      [data-pebs-kopf][data-pebs-wort]::after { background: var(--primary-color, #03a9f4); }
      [data-pebs-auf]::after { content: ""; display: inline-block; flex: none; width: 16px; height: 16px; margin: 0 -2px 0 4px; padding: 0;
        border: 0; vertical-align: -3px; background: currentColor; -webkit-mask: ${runter} center / 16px 16px no-repeat;
        mask: ${runter} center / 16px 16px no-repeat; }
      [data-pebs-auf="auf"]::after { -webkit-mask-image: ${hoch}; mask-image: ${hoch}; }
      :is(.kpi, .kachel)[data-pebs-auf] { position: relative; }
      :is(.kpi, .kachel)[data-pebs-auf]::after { position: absolute; top: 7px; right: 8px; margin: 0; background: #8a8a8a; }
      .pebs-klapp-fuss { display: block; box-sizing: border-box; width: 100%; margin: 8px 0 2px; padding: 8px 34px 8px 10px;
        min-height: 36px; line-height: 20px; border: 0; border-radius: 8px; font-size: 13px; font-weight: 600; text-align: left;
        color: var(--secondary-text-color, #727272); cursor: pointer; user-select: none; -webkit-user-select: none;
        background: ${hoch} right 6px center / 22px 22px no-repeat rgba(127, 127, 127, 0.14);
        -webkit-tap-highlight-color: transparent; }
      @media (max-width: 480px) {
        [data-pebs-kopf][data-pebs-wort] { padding-right: 34px !important; }
        [data-pebs-kopf][data-pebs-wort]::before { display: none; }
      }
    `;
  }
}
PebsKlappen.gebunden = new WeakMap();
// ------------------------------------------------------------------ Ende „Auf- und Zuklappen“

// ------------------------------------------------------------------ An Ort und Stelle aufklappen (gleich in allen peBs-Karten)
// Was früher in einen anderen Reiter oder eine andere Karte sprang, öffnet sich direkt unter der angetippten Stelle (Regel vom
// 02.01.2027: „so wenig wie möglich rumspringen“, springen darf nur der Weg in den Persönlichen Berater). Ein zweiter Tipp oder
// „Zuklappen“ unten schließt wieder. Karte:
// - PebsEinblenden.fuer(this) gibt die Instanz der Karte; im Konstruktor einmal .orte = "…" setzen (Selektoren, hinter deren
//   nächstem Vorfahren des Auslösers der Bereich stehen soll) und .aktionen = (el) => true/false (wer bekommt den Doppelpfeil).
// - Beim Antippen: .umschalten(el, () => html, laden) – html wird bei jedem Zeichnen neu geholt; laden (freiwillig, async) läuft
//   einmal beim Öffnen, danach wird gezeichnet.
// - Nach jedem Zeichnen der Karte, vor dem Anbinden der Klicks: .zeichnen(). Beim Wechsel des Reiters: .leeren().
// Der Auslöser wird an seinen data-Angaben und seiner Nummer unter gleichen wiedererkannt, in Bereichen mit dem äußeren.
class PebsEinblenden {
  static fuer(karte) {
    let e = PebsEinblenden.alle.get(karte);
    if (!e) {
      e = new PebsEinblenden(karte);
      PebsEinblenden.alle.set(karte, e);
    }
    return e;
  }

  constructor(karte) {
    this.karte = karte;
    this.offen = new Map();
    this.nr = 0;
    this.orte = ".knoepfe, .links, .chips, li, .klein, p";
    this.aktionen = null;
    try {
      const blatt = new CSSStyleSheet();
      blatt.replaceSync(`.pebs-ein { margin: 6px 0 10px; padding: 8px 10px; border: 2px solid var(--primary-color, #03a9f4); border-radius: 10px;
          background: var(--card-background-color, #fff); color: var(--primary-text-color, #212121); cursor: default; grid-column: 1 / -1; min-width: 0;
          box-sizing: border-box; text-align: left; }
        .pebs-ein .pebs-ein { border-width: 1px; } tr.pebs-ein-zeile > td { padding: 0 !important; }`);
      const w = karte.shadowRoot;
      w.adoptedStyleSheets = [...(w.adoptedStyleSheets || []), blatt];
    } catch (e) {
      /* ohne eigenen Stil (Tests ohne echtes DOM) */
    }
  }

  static daten(el) {
    return [...el.attributes].filter((a) => a.name.startsWith("data-") && !a.name.startsWith("data-pebs")).map((a) => [a.name, a.value]);
  }

  static merkmal(el) {
    return PebsEinblenden.daten(el).map((x) => x.join("=")).join("\n");
  }

  gleiche(innen, merkmal) {
    const w = innen || this.karte.shadowRoot;
    return [...w.querySelectorAll("[data-aktion], [data-a]")].filter((x) => !x.classList.contains("pebs-klapp-fuss") && (x.closest(".pebs-ein") || null) === (innen || null) && PebsEinblenden.merkmal(x) === merkmal);
  }

  neuZeichnen() {
    const k = this.karte;
    const f = k._darstellen || k._render || k._zeichnen;
    if (f) f.call(k);
  }

  zu(nr) {
    const weg = new Set([nr]);
    for (const [k, e] of this.offen) if (weg.has(e.innen)) weg.add(k);
    weg.forEach((k) => this.offen.delete(k));
  }

  leeren() {
    this.offen.clear();
  }

  umschalten(el, inhalt, laden = null) {
    const innen = el.closest(".pebs-ein");
    const in_ = innen ? Number(innen.getAttribute("data-pebs-ein")) : 0;
    if (innen && el.classList.contains("pebs-klapp-fuss")) {
      this.zu(in_);
      this.neuZeichnen();
      return;
    }
    const merkmal = PebsEinblenden.merkmal(el);
    const n = Math.max(0, this.gleiche(innen, merkmal).indexOf(el));
    const da = [...this.offen].find(([, e]) => e.innen === in_ && e.merkmal === merkmal && e.n === n);
    if (da) {
      this.zu(da[0]);
      this.neuZeichnen();
      return;
    }
    this.nr += 1;
    const nr = this.nr;
    this.offen.set(nr, { innen: in_, merkmal, n, inhalt, daten: PebsEinblenden.daten(el) });
    this.neuZeichnen();
    if (typeof PebsPosition !== "undefined") PebsPosition.zeigen(this.karte.shadowRoot.querySelector(`.pebs-ein[data-pebs-ein="${nr}"]`));
    if (laden) Promise.resolve(laden()).then(() => { if (this.offen.has(nr)) this.neuZeichnen(); });
  }

  zeichnen() {
    const w = this.karte.shadowRoot;
    if (!w || typeof w.querySelectorAll !== "function") return;
    w.querySelectorAll(".pebs-ein, tr.pebs-ein-zeile").forEach((x) => x.remove());
    this.marken(w);
    for (const [nr, e] of this.offen) {
      const innen = e.innen ? w.querySelector(`.pebs-ein[data-pebs-ein="${e.innen}"]`) : null;
      if (e.innen && !innen) continue;
      const el = this.gleiche(innen, e.merkmal)[e.n];
      if (!el) continue;
      for (const a of ["data-pebs-kopf", "data-pebs-auf"]) if (el.hasAttribute(a)) el.setAttribute(a, "auf");
      el.setAttribute("aria-expanded", "true");
      let html = "";
      try {
        html = e.inhalt();
      } catch (x) {
        html = `<div>Nicht darstellbar: ${String(x.message || x).replace(/[<&]/g, "")}</div>`;
      }
      const angaben = e.daten.map(([a, v]) => `${a}="${String(v).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;")}"`).join(" ");
      const ruhig = e.daten.some(([a]) => a === "data-a") ? "data-a" : "data-aktion"; // Tipp auf den Inhalt löst außen nichts aus
      const kasten = `<div class="pebs-ein" data-pebs-ein="${nr}" ${ruhig}="nichts">${html}${PebsKlappen.fuss(angaben)}</div>`;
      const zeile = el.closest("tr");
      if (zeile) zeile.insertAdjacentHTML("afterend", `<tr class="pebs-ein-zeile"><td colspan="${zeile.children.length}">${kasten}</td></tr>`);
      else (el.hasAttribute("data-pebs-kopf") ? el : el.closest(this.orte) || el).insertAdjacentHTML("afterend", kasten);
      this.marken(w.querySelector(`.pebs-ein[data-pebs-ein="${nr}"]`));
    }
  }

  marken(ort) {
    if (!this.aktionen || !ort) return;
    for (const el of ort.querySelectorAll("[data-aktion], [data-a]")) {
      if (el.classList.contains("pebs-klapp-fuss") || el.hasAttribute("data-pebs-kopf") || el.hasAttribute("data-pebs-auf") || !this.aktionen(el)) continue;
      el.setAttribute("data-pebs-auf", "zu");
      el.setAttribute("aria-expanded", "false");
    }
  }
}
PebsEinblenden.alle = new WeakMap();
// ------------------------------------------------------------------ Ende „An Ort und Stelle aufklappen“

// ------------------------------------------------------------------ Fragezeichen und Zahnrad (gleich in allen peBs-Karten)
// Über der Karte steht rechts außen eine schmale Zeile mit zwei Zeichen: Fragezeichen = Erklärungen (grün umrandet),
// Zahnrad = Einstellungen (blau umrandet). Nur die Zeichen öffnen (nicht die Zeile, kein Pfeil nach unten); der Bereich
// geht direkt darunter auf und schiebt die Karte nach unten. Oben und unten hat er je eine Zeile in der Rahmenfarbe mit
// Pfeil nach oben, die auf ganzer Breite schließt. Die Erklärungen sind nach Abschnitten gegliedert (Balken über die
// ganze Breite): „Zu den Einstellungen“ (nur solange sie offen sind), „Zum Reiter …“ (nur der gerade offene), „Allgemein“.
// Muster: peBs FRITZ!Box-Infos 1.14.0 (Wünsche des Nutzers vom 30.12.2026); Stand des Bausteins: 30.12.2026.
//
// Einbinden (Karten, die alles neu zeichnen – shadowRoot.innerHTML = …):
//   direkt nach dem Zeichnen, vor dem Anbinden der Klicks:
//     PebsLeiste.zeichnen(this, { hilfe: () => [[titel, html], …], einst: () => html, geaendert: bool, neu: () => this._render() });
//   hilfe  – Abschnitte der Erklärungen; leere fallen weg. Fehlt hilfe, gibt es kein Fragezeichen.
//   einst  – eigene Einstellungen der Karte als HTML (wird in den blauen Bereich gesetzt). Fehlt einst, zeigt die Karte
//            das Zahnrad nur, wenn „peBs Menü-Zahlen“ Schalter für sie hat (es fragt dann pebsEinstellungenPlatz() ab).
//   einstHilfe – Erklärung zu den Einstellungen (HTML), steht bei offenen Einstellungen als erster Abschnitt.
//   geaendert – oranger Punkt am Zahnrad (nicht gespeicherte Änderungen).
//   schonen – true: Erklärungen und Einstellungen nur bei Änderung neu setzen, die Einstellungen nie, während darin
//            getippt wird (für Karten, die nur Teile neu zeichnen und ihre Klicks an der Wurzel abfangen).
//   neu    – zeichnet die Karte neu, wenn ein Bereich auf- oder zugeht. Fehlt neu (Karten, die ihr Gerüst nur einmal bauen),
//            zeichnet nur der Baustein seine Zeile und Bereiche neu.
//   In der Karte außerdem: pebsEinstellungenPlatz() { return PebsLeiste.platz(this); }
// Der Baustein hält seine Zeile und die beiden Bereiche in einem eigenen Knoten und setzt ihn nach jedem Zeichnen wieder
// an den Anfang – so überleben die Schalter von „peBs Menü-Zahlen“ das Neuzeichnen. Offen/zu merkt er sich selbst:
// PebsLeiste.offen(karte, "einst" | "hilfe") und PebsLeiste.oeffnen(karte, name, auf = true, zeichnen = true).
class PebsLeiste {
  static stand(karte) {
    return (karte._pl ||= { hilfe: false, einst: false, mz: 0, knoten: null, opt: {}, gebunden: false });
  }

  static offen(karte, name) { return !!PebsLeiste.stand(karte)[name === "hilfe" ? "hilfe" : "einst"]; }

  static oeffnen(karte, name, auf = true, zeichnen = true) {
    const p = PebsLeiste.stand(karte), n = name === "hilfe" ? "hilfe" : "einst";
    if (p[n] === !!auf) return;
    p[n] = !!auf;
    if (!zeichnen) return;
    if (typeof p.opt.neu === "function") p.opt.neu(); else PebsLeiste.zeichnen(karte, p.opt); // ohne „neu“ zeichnet nur der Baustein neu
  }

  // Für „peBs Menü-Zahlen“ (ab 2.14.0): Platz für seine Schalter, solange die Einstellungen offen sind
  static platz(karte) {
    const p = PebsLeiste.stand(karte), neu = !PebsLeiste.mzDa(p);
    p.mz = Date.now();
    if (neu && p.knoten) PebsLeiste.leiste(karte); // jetzt ist bekannt, dass es Schalter gibt: Zahnrad zeigen
    return p.einst && p.knoten ? p.knoten.querySelector("#pl-mz") : null;
  }

  static mzDa(p) { return Date.now() - p.mz < 20000; }

  static esc(s) { return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

  static bauen(karte) {
    const p = PebsLeiste.stand(karte);
    if (p.knoten) return p.knoten;
    const k = p.knoten = document.createElement("div");
    k.id = "pl";
    const zu = (name, icon, text) => `<div id="pl-${name}" class="pl pl-${name}" hidden><button type="button" class="pl-zu" data-pl="${name}-zu" title="${text} schließen"><ha-icon icon="${icon}"></ha-icon><span>${text}</span><i class="pl-version"></i><b>▴</b></button><div id="pl-${name}-inhalt" class="pl-inhalt"></div>${name === "einst" ? `<div id="pl-mz" class="pl-inhalt pl-mz"></div>` : ""}<button type="button" class="pl-zu unten" data-pl="${name}-zu" data-unten="1" title="${text} schließen"><b>▴</b>${text} schließen</button></div>`;
    k.innerHTML = `<style>${PebsLeiste.stil()}</style><div id="pl-leiste"></div>${zu("hilfe", "mdi:help-circle-outline", "Erklärungen")}${zu("einst", "mdi:cog-outline", "Einstellungen")}`;
    return k;
  }

  static binden(karte) {
    const p = PebsLeiste.stand(karte), w = karte.shadowRoot;
    if (p.gebunden || !w || typeof w.addEventListener !== "function") return;
    p.gebunden = true;
    w.addEventListener("click", (ev) => {
      const el = (ev.composedPath?.() || []).find((x) => x?.dataset?.pl);
      if (!el || !p.knoten?.contains(el)) return;
      ev.stopPropagation();
      const a = el.dataset.pl;
      if (a === "hilfe") PebsLeiste.oeffnen(karte, "hilfe", !p.hilfe);
      else if (a === "einst") PebsLeiste.oeffnen(karte, "einst", !p.einst);
      else if (a === "hilfe-zu" || a === "einst-zu") {
        PebsLeiste.oeffnen(karte, a.startsWith("hilfe") ? "hilfe" : "einst", false);
        // unten geschlossen: die Zeile mit den Zeichen wieder ins Bild holen (nur so weit wie nötig)
        if (el.dataset.unten) {
          const z = p.knoten.querySelector("#pl-leiste");
          if (typeof PebsPosition !== "undefined" && PebsPosition.zeigen) PebsPosition.zeigen(z);
        }
      }
    }, true);
  }

  static leiste(karte) {
    const p = PebsLeiste.stand(karte), o = p.opt, ziel = p.knoten.querySelector("#pl-leiste");
    const mitHilfe = typeof o.hilfe === "function", mitEinst = typeof o.einst === "function" || PebsLeiste.mzDa(p);
    if (!mitEinst && p.einst) p.einst = false;
    const html = !mitHilfe && !mitEinst ? "" : `<div class="pl-leiste">${mitHilfe ? `<button type="button" class="pl-knopf pl-k-hilfe${p.hilfe ? " an" : ""}" data-pl="hilfe" aria-expanded="${p.hilfe}" aria-label="Erklärungen" title="Erklärungen zu dem, was gerade offen ist"><ha-icon icon="mdi:help-circle-outline"></ha-icon></button>` : ""}${mitEinst ? `<button type="button" class="pl-knopf pl-k-einst${p.einst ? " an" : ""}" data-pl="einst" aria-expanded="${p.einst}" aria-label="Einstellungen" title="Einstellungen${o.geaendert ? " – nicht gespeicherte Änderungen" : ""}"><ha-icon icon="mdi:cog-outline"></ha-icon>${o.geaendert ? `<span class="pl-punkt">•</span>` : ""}</button>` : ""}</div>`;
    if (p.leisteHtml !== html) { ziel.innerHTML = html; p.leisteHtml = html; }
  }

  static zeichnen(karte, opt = {}) {
    const w = karte.shadowRoot;
    if (!w || typeof document === "undefined" || typeof w.insertBefore !== "function") return; // Tests ohne echtes DOM: ohne Zeile
    const p = PebsLeiste.stand(karte);
    p.opt = opt;
    const k = PebsLeiste.bauen(karte);
    PebsLeiste.binden(karte);
    if (w.firstChild !== k) w.insertBefore(k, w.firstChild);
    // Versionsnummer der Karte rechts in der Kopfzeile beider Bereiche (opt.version), statt unten in den Erklärungen
    k.querySelectorAll(".pl-version").forEach((v) => { const nr = opt.version || karte.pebsVersion; const s = nr ? `Version ${nr}` : ""; if (v.textContent !== s) v.textContent = s; });
    PebsLeiste.leiste(karte);
    const teil = (titel, html) => (html ? `<div class="pl-teil"><div class="pl-titel">${titel}</div>${html}</div>` : "");
    const hilfe = k.querySelector("#pl-hilfe"), einst = k.querySelector("#pl-einst");
    // zuerst die Einstellungen: Ihre Erklärung („Zu den Einstellungen“) kann dabei erst entstehen
    einst.hidden = !p.einst;
    const eigen = p.einst && typeof opt.einst === "function" ? opt.einst() || "" : "";
    const ziel = k.querySelector("#pl-einst-inhalt");
    // schonen: Bereich nur bei Änderung neu setzen und nie, während darin getippt wird (Karten, die nur Teile neu zeichnen)
    const aktiv = w.activeElement, tippt = opt.schonen && aktiv && ziel.contains(aktiv) && /^(INPUT|TEXTAREA|SELECT)$/.test(aktiv.tagName);
    if (!(opt.schonen && (tippt || p.einstHtml === eigen))) { ziel.innerHTML = eigen; p.einstHtml = eigen; }
    ziel.hidden = !eigen;
    const hilfeAuf = p.hilfe && typeof opt.hilfe === "function";
    hilfe.hidden = !hilfeAuf;
    const hilfeHtml = hilfeAuf
      ? (p.einst && opt.einstHilfe ? teil("Zu den Einstellungen", typeof opt.einstHilfe === "function" ? opt.einstHilfe() : opt.einstHilfe) : "")
        + (opt.hilfe() || []).filter(Boolean).map(([t, h]) => teil(t, h)).join("")
      : "";
    // schonen: Aufgeklapptes bleibt offen, solange sich der Text nicht ändert
    if (!(opt.schonen && p.hilfeHtml === hilfeHtml)) { k.querySelector("#pl-hilfe-inhalt").innerHTML = hilfeHtml; p.hilfeHtml = hilfeHtml; }
  }

  static stil() {
    const grund = "var(--card-background-color, var(--ha-card-background, #fff))";
    return `
      #pl { display: block; color: var(--primary-text-color); font-size: 14px; }
      .pl-leiste { display: flex; justify-content: flex-end; align-items: center; gap: 2px; min-height: 32px; padding: 0 8px; }
      .pl-knopf { position: relative; flex: none; display: flex; align-items: center; justify-content: center; width: 40px; height: 32px; padding: 0; border: 0; border-radius: 8px; background: none; color: var(--secondary-text-color); cursor: pointer; --mdc-icon-size: 20px; }
      .pl-knopf:hover, .pl-knopf:focus-visible { color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 10%, transparent); outline: none; }
      .pl-knopf.pl-k-einst.an { color: #1976d2; } .pl-knopf.pl-k-hilfe.an { color: var(--success-color, #43a047); }
      .pl-punkt { position: absolute; top: -2px; right: 4px; font-size: 20px; line-height: 1; color: var(--accent-color, #ff9800); }
      .pl { --pl-farbe: #1976d2; --pl-grund: color-mix(in srgb, var(--primary-text-color) 7%, ${grund}); --pl-kopf: color-mix(in srgb, var(--primary-text-color) 28%, ${grund});
        margin: 0 8px 8px; border: 2px solid var(--pl-farbe); border-radius: 12px; overflow: hidden; background: var(--pl-grund); color: var(--primary-text-color); }
      .pl[hidden], .pl-inhalt[hidden] { display: none; }
      .pl-hilfe { --pl-farbe: var(--success-color, #43a047); --pl-grund: color-mix(in srgb, var(--success-color, #43a047) 9%, ${grund}); --pl-kopf: color-mix(in srgb, var(--success-color, #43a047) 46%, ${grund}); }
      .pl-zu { display: flex; align-items: center; gap: 8px; width: 100%; min-height: 26px; margin: 0; padding: 2px 12px; border: 0; border-radius: 0; background: var(--pl-farbe); font: inherit; font-size: 13px; font-weight: 600; color: #fff; cursor: pointer; text-align: left; --mdc-icon-size: 16px; }
      .pl-zu span { flex: 1; min-width: 0; } .pl-zu .pl-version { flex: none; font-style: normal; font-weight: 400; font-size: 12px; opacity: .9; } .pl-zu b { flex: none; font-size: 13px; padding: 0 6px; }
      .pl-zu.unten { justify-content: center; font-weight: 500; } .pl-zu.unten b { padding: 0 6px 0 0; }
      .pl-inhalt { padding: 6px 12px 8px; } .pl-mz:empty { display: none; } .pl-inhalt:not([hidden]) + .pl-mz { border-top: 1px solid var(--divider-color); }
      .pl-titel { margin: 10px -12px 4px; padding: 6px 12px; background: var(--pl-kopf); font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; color: var(--primary-text-color); }
      .pl-hilfe .pl-inhalt { padding-top: 0; } .pl-hilfe .pl-teil:first-child > .pl-titel { margin-top: 0; }
      .pl-einst #pl-einst-inhalt h3, .pl-einst #pl-einst-inhalt h4 { margin: 14px -12px 8px; padding: 6px 12px; background: var(--pl-kopf); font-size: 13.5px; font-weight: 700; display: flex; align-items: center; gap: 6px; }
      .pl-einst #pl-einst-inhalt > :first-child > h4:first-child, .pl-einst #pl-einst-inhalt > h4:first-child { margin-top: -6px; }
      /* Einstellungen, die die Karte bisher als eigenen Kasten (.einst) in sich zeigte: ohne dessen Rahmen */
      #pl .pl-einst .einst { border: 0; border-radius: 0; padding: 0; margin: 0; background: none; }
      /* Einstellungen, die die Karte bisher als Fenster (.dialog) zeigte: hier ohne Kasten, Schatten und feste Breite */
      #pl .pl-einst .dialog { position: static; width: auto; max-width: none; max-height: none; margin: 0; padding: 0; border: 0; border-radius: 0; box-shadow: none; background: none; overflow: visible; transform: none; animation: none; }
      /* … oder als Kasten in der Kopfzeile (.panel.settings mit eigener Überschrift .p-title) */
      #pl .pl-einst .panel { max-width: none; margin: 0; padding: 0; border: 0; border-radius: 0; box-shadow: none; background: none; }
      #pl .pl-einst .panel > .p-title:first-child { display: none; }
      /* Erklärungen als Zeilen – gleich, wie die Karte ihre zugeklappten Erklärungen baut (details.pebs-hilfe, .hilfe, .erkl …) */
      #pl .pl-hilfe details { margin: 0; padding: 0; border: 0; border-radius: 0; background: none; box-shadow: none; }
      #pl .pl-hilfe details + details { border-top: 1px solid color-mix(in srgb, var(--pl-farbe) 18%, transparent); }
      #pl .pl-hilfe details > summary { display: flex; align-items: center; gap: 6px; margin: 0; padding: 8px 0; font-size: 14px; font-weight: 400; color: var(--primary-text-color); cursor: pointer; list-style: none; }
      #pl .pl-hilfe details > summary::-webkit-details-marker { display: none; }
      #pl .pl-hilfe details > summary ha-icon { --mdc-icon-size: 18px; flex: none; color: var(--secondary-text-color); transform: none; }
      #pl .pl-hilfe details > summary .pebs-hilfe-pfeil, #pl .pl-hilfe details > summary .pfeil, #pl .pl-hilfe details > summary ha-icon[icon^="mdi:chevron"] { display: none; }
      #pl .pl-hilfe details > :not(summary) { font-size: 13.5px; line-height: 1.45; color: var(--primary-text-color); }
      #pl .pl-hilfe details ul { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 5px; }
      #pl .pl-hilfe details p { margin: 6px 0 0; }
      /* Aufklappbare Zeilen hinterlegt: zugeklappt grau, aufgeklappt oben und unten in der Farbe des Bereichs (hellgrün bzw. hellblau) */
      .pl { --pl-zeile: color-mix(in srgb, var(--primary-text-color) 9%, var(--pl-grund)); --pl-zeile-offen: color-mix(in srgb, var(--pl-farbe) 26%, var(--pl-grund)); }
      #pl .pl details > summary { background-color: var(--pl-zeile); }
      #pl .pl details[open] > summary, #pl .pl details[open]::after { background-color: var(--pl-zeile-offen); }
      #pl .pl details[open]::after { border-top: 0; color: var(--primary-text-color); }
      #pl .pl-hilfe details > summary { margin: 0 -12px; padding: 4px 42px 4px 12px; min-height: 0; }
      #pl .pl-hilfe details > summary::after { right: 12px; }
      #pl .pl-hilfe details[open]::after { margin: 10px -12px 0; padding: 2px 42px 2px 12px; background-position: right 12px center; }
      #pl .pl-einst details[open]::after { padding-top: 2px; padding-bottom: 2px; }
      /* Keine feinen Trennlinien zwischen den Abschnitten der Einstellungen: Die Überschriften-Balken trennen schon */
      #pl .pl-einst #pl-einst-inhalt section { border-top: 0; border-bottom: 0; margin: 0; padding: 0; }
      /* Kein Leerraum vor den Überschriften-Balken: oben direkt unter der Kopfzeile, dazwischen nur 6 px Luft zum Inhalt davor */
      #pl .pl-einst .pl-inhalt { padding-top: 0; }
      #pl .pl-einst #pl-einst-inhalt h3, #pl .pl-einst #pl-einst-inhalt h4 { margin-top: 6px; }
      #pl .pl-einst #pl-einst-inhalt > :first-child > h3:first-child, #pl .pl-einst #pl-einst-inhalt > :first-child > h4:first-child, #pl .pl-einst #pl-einst-inhalt > h3:first-child, #pl .pl-einst #pl-einst-inhalt > h4:first-child { margin-top: 0; }
      #pl .pl-einst #pl-einst-inhalt section > :last-child { margin-bottom: 0; }
      #pl .pl-einst #pl-einst-inhalt hr { display: none; }
      #pl .pl-hilfe details > :not(summary) { margin-top: 8px; }
      @media print { #pl { display: none; } }
    `;
  }
}
// ------------------------------------------------------------------ Ende „Fragezeichen und Zahnrad“

// ─── Auswahl als helles Feld mit Liste (gemeinsamer Baustein „PebsAuswahl“, Fassung 2 vom 1.1.2027) ───────────────────────────
// Wunsch des Nutzers (1.1.2027): Auswahlfelder sollen überall aussehen wie „Gerätekategorie“ in peBs Geräteverwaltung –
// helles Feld mit dem jetzigen Wert und Pfeil, antippen klappt darunter die Liste auf (ab 9 Einträgen mit Suchfeld).
// Gleich in allen peBs-Karten; Änderungen in allen Karten mitziehen.
// Einbinden: PebsAuswahl.anbinden(shadowRoot, "select.st-wahl") – das <select> bleibt im HTML der Karte (und in den
// Tests) unverändert; der Baustein blendet es aus, setzt beim Antippen einer Zeile seinen Wert und löst „change“ aus,
// die Karte merkt also nichts. Nach dem Neuzeichnen der Karte wird eine offene Liste wieder geöffnet.
// Fassung 2: (a) auch für <input list="…"> (Feld mit Vorschlägen): die Vorschläge stehen als Liste da, ein neuer Text
// wird über das Suchfeld angelegt („… neu anlegen“), der Baustein setzt den Wert und löst „input“ und „change“ aus
// (data-pebs-aw-neu="aus": nur Vorhandenes). (b) <select data-pebs-aw-neu>: Neues über das Suchfeld – der Baustein hängt
// eine <option> mit dem Text an und wählt sie; der Wert des Attributs nennt eine Option, die dann nicht gezeigt wird
// (z. B. „Neuer Grund …“). (c) Felder ohne st-wahl füllen die Zeile (pebs-aw-feld); data-pebs-aw-schmal: nur so breit
// wie der Text.
class PebsAuswahl {
  static anbinden(wurzel, auswahl = "select[data-pebs-auswahl]") {
    if (!wurzel || typeof wurzel.querySelectorAll !== "function" || typeof document === "undefined") return null;
    if (!wurzel.__pebsAuswahl) wurzel.__pebsAuswahl = new PebsAuswahl(wurzel, auswahl);
    return wurzel.__pebsAuswahl;
  }

  constructor(wurzel, auswahl) {
    this.wurzel = wurzel;
    this.auswahl = auswahl;
    this.offen = null; // { key, text, rollen }
    this.geplant = false;
    const an = (art, f) => { if (typeof wurzel.addEventListener === "function") wurzel.addEventListener(art, f, true); };
    an("click", (e) => this.klick(e));
    an("input", (e) => this.tippen(e));
    an("keydown", (e) => this.taste(e));
    if (typeof MutationObserver === "function") new MutationObserver(() => this.planen()).observe(wurzel, { childList: true, subtree: true });
    this.planen();
  }

  planen() {
    if (this.geplant) return;
    this.geplant = true;
    Promise.resolve().then(() => { this.geplant = false; try { this.pruefen(); } catch (e) { /* die Karte bleibt bedienbar */ } });
  }

  stil() {
    const w = this.wurzel;
    if (w.querySelector && w.querySelector("style[data-pebs-auswahl]")) return;
    const s = document.createElement("style");
    s.setAttribute("data-pebs-auswahl", "");
    s.textContent = PebsAuswahl.CSS;
    w.appendChild(s);
  }

  schluessel(sel, nr) {
    const teile = [...sel.attributes].filter((a) => a.name.startsWith("data-") && !["data-vorher", "data-spaeter", "data-pebs-aw", "data-pebs-x"].includes(a.name)).map((a) => `${a.name}=${a.value}`);
    return `${teile.join("|") || sel.name || sel.className.replace(/\s*pebs-aw-quelle/, "").replace(/\bst-(?!wahl)\S+/g, "").trim()}#${nr}`;
  }

  istFeld(sel) { return sel.tagName === "INPUT"; }

  // Einträge der Quelle: [{ gruppe }] und [{ wert, text, an, aus }]
  eintraege(sel) {
    if (this.istFeld(sel)) {
      const id = sel.getAttribute("list");
      const dl = id ? [...this.wurzel.querySelectorAll("datalist")].find((d) => d.id === id) : null;
      const werte = dl ? [...dl.querySelectorAll("option")].map((o) => o.value).filter(Boolean) : [];
      if (sel.value && !werte.some((w) => w.toLowerCase() === sel.value.toLowerCase())) werte.push(sel.value);
      const leer = sel.value && !sel.required ? [{ wert: "", text: (sel.getAttribute("placeholder") || "").trim() || "– kein Eintrag –", an: false }] : [];
      return [...leer, ...[...new Set(werte)].map((w) => ({ wert: w, text: w, an: w === sel.value }))];
    }
    const weg = sel.hasAttribute("data-pebs-aw-neu") ? sel.getAttribute("data-pebs-aw-neu") : null;
    const aus = [];
    const eine = (o) => { if (!o.hidden && !(weg && o.value === weg)) aus.push({ wert: o.value, text: o.textContent, an: o.selected, aus: o.disabled }); };
    for (const kind of sel.children) {
      if (kind.tagName === "OPTGROUP") { aus.push({ gruppe: kind.label }); [...kind.children].forEach(eine); } else if (kind.tagName === "OPTION") eine(kind);
    }
    return aus;
  }

  neuErlaubt(sel) { return this.istFeld(sel) ? sel.getAttribute("data-pebs-aw-neu") !== "aus" && !sel.readOnly : sel.hasAttribute("data-pebs-aw-neu"); }

  text(sel) {
    if (this.istFeld(sel)) return sel.value;
    const o = sel.options && sel.options[sel.selectedIndex];
    return o ? o.textContent : "";
  }

  pruefen() {
    const w = this.wurzel;
    const alle = [...w.querySelectorAll(this.auswahl)];
    if (!alle.length) { this.offen = null; return; }
    this.stil();
    const zahl = new Map();
    for (const sel of alle) {
      const roh = this.schluessel(sel, 0);
      const nr = zahl.get(roh) || 0;
      zahl.set(roh, nr + 1);
      const key = this.schluessel(sel, nr);
      let k = sel.nextElementSibling;
      if (!k || !k.classList || !k.classList.contains("pebs-aw-knopf")) {
        k = document.createElement("button");
        k.type = "button";
        k.innerHTML = `<span></span><ha-icon icon="mdi:chevron-down"></ha-icon>`;
        sel.classList.add("pebs-aw-quelle");
        sel.after(k);
      }
      const feld = !sel.classList.contains("st-wahl");
      const klassen = `pebs-aw-knopf ${feld ? (sel.hasAttribute("data-pebs-aw-schmal") ? "pebs-aw-schmal" : "pebs-aw-feld") : ""} ${[...sel.classList].filter((c) => /^st-/.test(c) && c !== "st-wahl").join(" ")}`.replace(/\s+/g, " ").trim();
      if (k.className !== klassen) k.className = klassen;
      if (k.dataset.pebsAw !== key) k.dataset.pebsAw = key;
      if (sel.dataset.pebsAw !== key) sel.dataset.pebsAw = key;
      const t = this.text(sel);
      const zeigen = t || (this.istFeld(sel) ? (sel.getAttribute("placeholder") || "").trim() || "Auswählen …" : "");
      if (k.firstElementChild.textContent !== zeigen) k.firstElementChild.textContent = zeigen;
      if (k.firstElementChild.classList.contains("pebs-aw-leer") !== !t) k.firstElementChild.classList.toggle("pebs-aw-leer", !t);
      const titel = sel.getAttribute("aria-label") || sel.title || "Auswahl";
      if (k.title !== (sel.title || "")) k.title = sel.title || "";
      if (k.getAttribute("aria-label") !== `${titel}: ${t}`) k.setAttribute("aria-label", `${titel}: ${t}`);
      if (k.disabled !== !!sel.disabled) k.disabled = !!sel.disabled;
      const auf = !!this.offen && this.offen.key === key;
      if (k.getAttribute("aria-expanded") !== String(auf)) {
        k.setAttribute("aria-expanded", String(auf));
        k.lastElementChild.setAttribute("icon", `mdi:chevron-${auf ? "up" : "down"}`);
      }
      const box = k.nextElementSibling && k.nextElementSibling.classList && k.nextElementSibling.classList.contains("pebs-aw-box") ? k.nextElementSibling : null;
      if (auf && !box) this.kasten(sel, k);
      if (!auf && box) box.remove();
    }
    if (this.offen && !alle.some((s) => s.dataset.pebsAw === this.offen.key)) this.offen = null;
  }

  zeilen(sel, text) {
    const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
    const klein = String(text || "").trim().toLowerCase();
    const alle = this.eintraege(sel);
    let html = "";
    let kopf = "";
    for (const o of alle) {
      if (o.gruppe !== undefined) { kopf = `<div class="pebs-aw-gruppe">${esc(o.gruppe)}</div>`; continue; }
      if (klein && !o.text.toLowerCase().includes(klein)) continue;
      html += `${kopf}<button type="button" class="pebs-aw-zeile${o.an ? " an" : ""}" data-wert="${esc(o.wert)}"${o.aus ? " disabled" : ""}>${esc(o.text)}</button>`;
      kopf = "";
    }
    const neu = String(text || "").trim().replace(/\s+/g, " ");
    if (neu && this.neuErlaubt(sel) && !alle.some((o) => o.gruppe === undefined && o.wert !== "" && o.text.trim().toLowerCase() === klein)) html += `<button type="button" class="pebs-aw-zeile pebs-aw-neu" data-wert="${esc(neu)}" data-neu="1">„${esc(neu)}“ neu anlegen</button>`;
    if (!html && this.istFeld(sel) && !klein) return `<div class="pebs-aw-gruppe">noch nichts vorhanden – oben eintippen</div>`;
    return html || `<div class="pebs-aw-gruppe">nichts gefunden</div>`;
  }

  kasten(sel, k) {
    const o = this.offen;
    const box = document.createElement("div");
    box.className = "pebs-aw-box";
    box.dataset.pebsAwBox = o.key;
    const neu = this.neuErlaubt(sel);
    const viele = neu || this.eintraege(sel).length > 8;
    box.innerHTML = `${viele ? `<input type="search" class="pebs-aw-suche" maxlength="${Number(sel.getAttribute("maxlength")) || 80}" placeholder="${neu ? "Suchen oder neu …" : "Suchen …"}" aria-label="${neu ? "In der Liste suchen oder neu eingeben" : "In der Liste suchen"}" autocomplete="off">` : ""}<div class="pebs-aw-liste"></div>`;
    const liste = box.lastElementChild;
    if (viele) box.firstElementChild.value = o.text || "";
    liste.innerHTML = this.zeilen(sel, o.text);
    k.after(box);
    if (o.rollen) liste.scrollTop = o.rollen;
    liste.addEventListener("scroll", () => { if (this.offen) this.offen.rollen = liste.scrollTop; }, { passive: true });
    if (o.fokus && viele) { try { box.firstElementChild.focus({ preventScroll: true }); } catch (e) { /* ohne Fokus weiter */ } }
  }

  quelle(el) {
    const key = el && el.dataset && (el.dataset.pebsAw || (el.closest(".pebs-aw-box") || {}).dataset?.pebsAwBox);
    return key ? [...this.wurzel.querySelectorAll(this.auswahl)].find((s) => s.dataset.pebsAw === key) : null;
  }

  ziel(e) {
    const weg = typeof e.composedPath === "function" ? e.composedPath() : [e.target];
    for (const el of weg) {
      if (el === this.wurzel) break;
      if (el && el.classList && (el.classList.contains("pebs-aw-knopf") || el.classList.contains("pebs-aw-zeile") || el.classList.contains("pebs-aw-box"))) return el;
    }
    return null;
  }

  klick(e) {
    const el = this.ziel(e);
    if (!el) return;
    e.stopPropagation();
    if (el.classList.contains("pebs-aw-box")) return; // Suchfeld und Zwischenraum: nichts weiter
    e.preventDefault();
    if (el.classList.contains("pebs-aw-knopf")) {
      if (el.disabled) return;
      const key = el.dataset.pebsAw;
      this.offen = this.offen && this.offen.key === key ? null : { key, text: "", rollen: 0 };
      this.pruefen();
      const box = this.offen && el.nextElementSibling;
      if (box && typeof PebsPosition !== "undefined" && typeof PebsPosition.zeigen === "function") { try { PebsPosition.zeigen(box, { ganz: true }); } catch (x) { /* bleibt, wo es ist */ } }
      return;
    }
    const sel = this.quelle(el);
    if (!sel || el.disabled) return;
    this.waehlen(sel, el.dataset.wert);
  }

  waehlen(sel, wert) {
    const anders = sel.value !== wert;
    this.offen = null;
    if (!this.istFeld(sel) && ![...sel.options].some((o) => o.value === wert)) { // neu angelegt
      const o = document.createElement("option");
      o.value = wert;
      o.textContent = wert;
      o.setAttribute("data-pebs-aw-eigen", ""); // die Karte erkennt daran: eben neu angelegt
      sel.appendChild(o);
    }
    sel.value = wert;
    this.pruefen();
    if (anders && this.istFeld(sel)) sel.dispatchEvent(new Event("input", { bubbles: true }));
    if (anders) sel.dispatchEvent(new Event("change", { bubbles: true }));
    this.planen();
  }

  tippen(e) {
    const feld = e.target && e.target.classList && e.target.classList.contains("pebs-aw-suche") ? e.target : (typeof e.composedPath === "function" ? e.composedPath()[0] : null);
    if (!feld || !feld.classList || !feld.classList.contains("pebs-aw-suche") || !this.offen) return;
    e.stopPropagation();
    const sel = this.quelle(feld);
    if (!sel) return;
    this.offen.text = feld.value;
    this.offen.fokus = true;
    this.offen.rollen = 0;
    feld.nextElementSibling.innerHTML = this.zeilen(sel, feld.value);
  }

  taste(e) {
    const feld = typeof e.composedPath === "function" ? e.composedPath()[0] : e.target;
    if (!feld || !feld.classList || !feld.classList.contains("pebs-aw-suche") || !this.offen) return;
    if (e.key === "Escape") { e.stopPropagation(); this.offen = null; this.pruefen(); return; }
    if (e.key !== "Enter") return;
    e.preventDefault();
    e.stopPropagation();
    const z = feld.nextElementSibling.querySelectorAll("button.pebs-aw-zeile:not([disabled])");
    const sel = this.quelle(feld);
    if (z.length === 1 && sel) this.waehlen(sel, z[0].dataset.wert);
  }
}
PebsAuswahl.CSS = `
  select.pebs-aw-quelle, input.pebs-aw-quelle { display:none !important; }
  button.pebs-aw-knopf.pebs-aw-feld { display:flex; width:100%; justify-content:space-between; min-height:36px; font-size:inherit; }
  button.pebs-aw-knopf.pebs-aw-schmal { font-size:inherit; min-height:36px; }
  button.pebs-aw-knopf > span.pebs-aw-leer { color:var(--secondary-text-color, #727272); }
  button.pebs-aw-zeile.pebs-aw-neu { color:var(--primary-color, #257de0); font-weight:600; }
  button.pebs-aw-knopf { display:inline-flex; align-items:center; gap:6px; max-width:100%; min-height:30px; box-sizing:border-box; margin:0; font:inherit; font-size:.86rem; line-height:1.2; font-weight:400; text-align:left; padding:5px 8px 5px 10px; border-radius:10px; border:1px solid var(--divider-color, rgba(127,127,127,.35)); background:var(--card-background-color, #fff); color:var(--primary-text-color, #212121); cursor:pointer; }
  button.pebs-aw-knopf > span { min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  button.pebs-aw-knopf ha-icon { --mdc-icon-size:18px; flex:none; color:var(--secondary-text-color, #727272); }
  button.pebs-aw-knopf[disabled] { opacity:.55; cursor:default; }
  button.pebs-aw-knopf:focus-visible, button.pebs-aw-zeile:focus-visible { outline:2px solid var(--primary-color, #257de0); outline-offset:1px; }
  button.pebs-aw-knopf.st-zu_pruefen > span { color: color-mix(in srgb, var(--warning-color, #ffa600) 70%, var(--primary-text-color, #212121)); font-weight:600; }
  button.pebs-aw-knopf.st-zu_klaeren > span { color: color-mix(in srgb, #e65100 75%, var(--primary-text-color, #212121)); font-weight:600; }
  button.pebs-aw-knopf.st-wartet > span, button.pebs-aw-knopf.st-spaeter > span { color: var(--primary-color, #257de0); font-weight:600; }
  button.pebs-aw-knopf.st-erledigt > span { color: var(--success-color, #43a047); }
  .pebs-aw-box { flex:1 1 100%; width:100%; box-sizing:border-box; border:1px solid var(--divider-color, rgba(127,127,127,.35)); border-radius:12px; padding:8px 10px; margin:6px 0; background:var(--secondary-background-color, rgba(127,127,127,.04)); color:var(--primary-text-color, #212121); font-size:.86rem; font-weight:400; font-style:normal; text-align:left; white-space:normal; cursor:default; }
  input.pebs-aw-suche { display:block; width:100%; box-sizing:border-box; font:inherit; font-size:.88rem; padding:7px 9px; margin:0 0 6px; border-radius:10px; border:1px solid var(--divider-color, rgba(127,127,127,.35)); background:var(--card-background-color, #fff); color:var(--primary-text-color, #212121); }
  .pebs-aw-liste { max-height:min(70vh, 560px); overflow-y:auto; overscroll-behavior:contain; }
  button.pebs-aw-zeile { display:block; width:100%; box-sizing:border-box; margin:0; text-align:left; font:inherit; color:inherit; background:none; border:0; border-top:1px solid var(--divider-color, rgba(127,127,127,.35)); border-radius:0; padding:9px 8px; cursor:pointer; overflow-wrap:anywhere; }
  button.pebs-aw-zeile:first-child, .pebs-aw-gruppe + button.pebs-aw-zeile { border-top:0; }
  button.pebs-aw-zeile.an { background:rgba(37,125,224,.12); }
  button.pebs-aw-zeile:hover { background:rgba(127,127,127,.12); }
  button.pebs-aw-zeile[disabled] { opacity:.5; cursor:default; }
  .pebs-aw-gruppe { font-size:.72rem; letter-spacing:.04em; text-transform:uppercase; color:var(--secondary-text-color, #727272); padding:8px 8px 3px; }
`;

// ------------------------------------------------------------------ Mit zwei Fingern zoomen (gleich in allen peBs-Karten)
// Jede angezeigte Datei (Seiten eines PDFs, Bild, Foto) lässt sich mit zwei Fingern größer und kleiner ziehen – die Stelle
// zwischen den Fingern bleibt dabei stehen. Am Rechner dasselbe mit Strg + Mausrad bzw. der Zwei-Finger-Geste am Touchpad.
// Gezoomt wird nur die Datei in ihrem Rahmen (der Behälter mit eigenem Rollbalken), nie die ganze Seite.
// Einbinden: PebsZoom.anbinden(shadowRoot, { wahl, stand, ende, min, max }) – mehrfaches Anbinden schadet nicht.
//   wahl   CSS-Auswahl der Behälter (rollbar, enthalten <img> bzw. <canvas>), z. B. ".ent-dok-seiten"
//   stand  (behaelter) → jetziger Zoom der Karte (1 = so breit wie der Platz); fehlt er, merkt sich der Baustein den Zoom
//   ende   (behaelter, zoom) → nach der Geste: die Karte übernimmt den Zoom (Knöpfe, Prozent, PDF scharf neu zeichnen)
// Während der Geste setzt der Baustein nur die Breite der Bilder/Seiten (Höhe folgt) und hält die Stelle fest; der Behälter
// trägt solange die Klasse „pebs-zoomt“, mit Zoom über 1 die Klasse „pebs-gezoomt“ (z. B. für align-items: flex-start).
// Im CSS der Karte für die Behälter: touch-action: pan-x pan-y (sonst zoomt mancher Browser die ganze Seite).
// Einzelnes Foto ohne Zoom-Knöpfe: <div class="pebs-zb"><img …></div>, dazu { wahl: ".pebs-zb", min: 1 } ohne stand/ende und
// im CSS .pebs-zb { overflow: auto; max-height: …; touch-action: pan-x pan-y; } – bei 100 % sieht es aus wie vorher.
// PDF nach der Geste: PebsZoom.scharf(…) zeichnet die Seiten in der neuen Größe nach und tauscht sie erst aus, wenn sie
// fertig sind (kein weißes Aufblitzen, der Ausschnitt bleibt). PebsZoom.skala(…) begrenzt die Bildpunkte je Seite.
const PebsZoom = {
  MIN: 0.5,
  MAX: 5, // gleiche Grenzen wie in der Vorschau des peBs Assistenten (dort eigenes Verfahren: _fingerZoom)
  PIXEL: 16000000, // höchstens so viele Bildpunkte je gezeichneter Seite – mehr zeigt das Gerät als leere Fläche
  PIXEL_ALLE: 80000000, // und für alle gezeichneten Seiten zusammen (Arbeitsspeicher am Handy)
  /* Maßstab für pdf.js: Seite v1 (Maßstab 1) in css Pixel Breite, scharf für die Pixeldichte, aber nie zu groß */
  skala(v1, css, seiten = 1) {
    const dichte = Math.min(window.devicePixelRatio || 1, 3);
    const grenze = Math.min(PebsZoom.PIXEL, PebsZoom.PIXEL_ALLE / Math.max(1, seiten));
    return Math.min((css / v1.width) * dichte, Math.sqrt(grenze / Math.max(1, v1.width * v1.height)));
  },
  /* Gezeichnete Seiten (canvas 1 = Seite 1 …) in ihrer jetzigen Breite scharf neu zeichnen. gilt() = false bricht ab. */
  async scharf(pdf, behaelter, gilt, aufgaben = []) {
    const alte = [...behaelter.querySelectorAll("canvas")];
    for (let i = 0; i < alte.length; i++) {
      if (!gilt()) return;
      try {
        const seite = await pdf.getPage(i + 1);
        const alt = alte[i];
        const viewport = seite.getViewport({ scale: PebsZoom.skala(seite.getViewport({ scale: 1 }), alt.offsetWidth, alte.length) });
        const neu = document.createElement("canvas");
        neu.width = Math.floor(viewport.width);
        neu.height = Math.floor(viewport.height);
        neu.className = alt.className;
        neu.style.cssText = alt.style.cssText;
        const aufgabe = seite.render({ canvas: neu, viewport });
        aufgaben.push(aufgabe);
        await aufgabe.promise;
        if (!gilt()) return;
        neu.style.cssText = alt.style.cssText;
        alt.replaceWith(neu);
      } catch (_err) { return; } // abgebrochen: die bisherigen Seiten bleiben stehen
    }
  },
  anbinden(wurzel, wahlen = {}) {
    if (!wurzel || !wahlen.wahl) return;
    const liste = wurzel.__pebsZoom || (wurzel.__pebsZoom = []);
    if (liste.some((w) => w.wahl === wahlen.wahl)) return;
    liste.push(wahlen);
    if (liste.length > 1) return; // die Hörer gibt es schon
    let g = null; // laufende Geste
    const finde = (ziel) => {
      for (const w of liste) {
        const el = ziel?.closest?.(w.wahl);
        if (el) return { el, w };
      }
      return null;
    };
    const teile = (el) => [...el.querySelectorAll("img, canvas")].filter((t) => t.offsetWidth > 0);
    const beginnen = (el, w, x, y) => {
      const jetzt = Number(w.stand ? w.stand(el) : el.__pebsZ) || 1;
      const alle = teile(el);
      // die Stelle unter den Fingern: das Bild bzw. die Seite dort und der Punkt darin als Anteil
      const weg = (t) => { const q = t.getBoundingClientRect(); return Math.max(q.top - y, y - q.bottom, 0); };
      const bei = alle.length ? alle.reduce((m, t) => (weg(t) < weg(m) ? t : m)) : null;
      const q = bei?.getBoundingClientRect();
      return {
        el, w, z0: jetzt, z: jetzt, bei,
        rx: q ? (x - q.left) / q.width : 0, ry: q ? (y - q.top) / q.height : 0,
        teile: alle.map((t) => ({ t, basis: t.offsetWidth / jetzt })),
      };
    };
    const setzen = (z, x, y) => {
      z = Math.min(g.w.max || PebsZoom.MAX, Math.max(g.w.min || PebsZoom.MIN, z));
      g.z = z; g.x = x; g.y = y;
      const normal = !g.w.ende && z <= 1.01; // einzelnes Foto: bei 100 % wieder genau wie vorher
      for (const { t, basis } of g.teile) {
        t.style.maxWidth = t.style.maxHeight = normal ? "" : "none";
        t.style.width = normal ? "" : `${Math.round(basis * z)}px`;
        t.style.height = normal ? "" : "auto";
      }
      g.el.classList.add("pebs-zoomt");
      g.el.classList.toggle("pebs-gezoomt", z > 1.01);
      const q = g.bei?.getBoundingClientRect();
      if (!q) return;
      g.el.scrollLeft += q.left + g.rx * q.width - x;
      g.el.scrollTop += q.top + g.ry * q.height - y;
    };
    const beenden = () => {
      if (!g) return;
      if (g.x !== undefined && g.z !== 1 && Math.abs(g.z - 1) < 0.06) setzen(1, g.x, g.y); // knapp daneben: wieder volle Breite
      const fertig = g;
      g = null;
      fertig.el.classList.remove("pebs-zoomt");
      const z = Math.round(fertig.z * 100) / 100;
      fertig.el.__pebsZ = z;
      if (Math.abs(z - fertig.z0) < 0.005) return;
      try { fertig.w.ende?.(fertig.el, z); } catch (_err) { /* die Ansicht bleibt, wie sie ist */ }
    };
    const mitte = (a, b) => [(a.clientX + b.clientX) / 2, (a.clientY + b.clientY) / 2];
    const abstand = (a, b) => Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY) || 1;

    wurzel.addEventListener("touchstart", (ev) => {
      if (ev.touches.length !== 2) { if (ev.touches.length > 2) beenden(); return; }
      const f = finde(ev.target);
      if (!f) return;
      const [a, b] = ev.touches;
      const [x, y] = mitte(a, b);
      g = beginnen(f.el, f.w, x, y);
      g.d0 = abstand(a, b);
      if (ev.cancelable) ev.preventDefault();
    }, { passive: false });
    wurzel.addEventListener("touchmove", (ev) => {
      if (!g || ev.touches.length !== 2) return;
      if (ev.cancelable) ev.preventDefault();
      const [a, b] = ev.touches;
      const [x, y] = mitte(a, b);
      setzen(g.z0 * (abstand(a, b) / g.d0), x, y);
    }, { passive: false });
    const los = (ev) => { if (g && ev.touches.length < 2) beenden(); };
    wurzel.addEventListener("touchend", los);
    wurzel.addEventListener("touchcancel", los);

    // Rechner: Strg + Mausrad, Zwei-Finger-Geste am Touchpad (kommt als Mausrad mit Strg an)
    let radZeit = 0;
    wurzel.addEventListener("wheel", (ev) => {
      if (!ev.ctrlKey) return;
      const f = finde(ev.target);
      if (!f) return;
      ev.preventDefault();
      if (!g || g.el !== f.el || g.rad !== true) {
        beenden();
        g = beginnen(f.el, f.w, ev.clientX, ev.clientY);
        g.rad = true;
      }
      const schritt = Math.max(-60, Math.min(60, ev.deltaY));
      setzen(g.z * Math.exp(-schritt / 300), ev.clientX, ev.clientY);
      clearTimeout(radZeit);
      radZeit = setTimeout(() => { if (g?.rad) beenden(); }, 260);
    }, { passive: false });
  },
};

// ------------------------------------------------------------------ Dokument laden, ohne hängen zu bleiben (gemeinsamer Baustein)
// Gleich in allen peBs-Karten, die Dokumente selbst anzeigen (Wunsch des Nutzers vom 2.1.2027: Ein Dokument blieb öfter bei
// „Wird geladen …“ stehen, und nur das Neuladen der ganzen Seite half – danach war alles zu, was offen war).
// Ursache: Der Abruf hatte keine Zeitgrenze, hing er, hing er für immer – auch nach Zu- und Aufklappen, und er hielt eine der
// wenigen gleichzeitigen Verbindungen des Browsers besetzt. Deshalb:
//   - „Neu laden“ steht beim Laden daneben und lädt nur dieses Dokument neu; nichts klappt zu, nichts rollt weg.
//   - Kommt STUFEN[n] Sekunden lang nichts an, bricht der Baustein den Abruf wirklich ab und versucht es von selbst noch einmal.
//     Solange Daten ankommen, läuft er weiter (große Dateien, langsames Netz). War das Gerät im Schlaf, beginnt er neu.
//   - Nach dem letzten Versuch steht da, woran es hing (Anmelden, Abholen, Öffnen) – mit „Neu laden“.
// Einbinden: PebsLaden.los(c, arbeit, fehler, knopf) und beim Entfernen der Vorschau PebsLaden.stopp(c).
//   c       Objekt der Vorschau mit c.el (das Element bleibt beim Neuzeichnen bestehen); der Baustein merkt sich c.laden
//   arbeit  async (v) → PebsLaden.holen(v, hass, pfad) → {typ, daten}, PebsLaden.pdf(v, basis, stand, daten) → PDF;
//           vor dem Zeichnen v.fertig() aufrufen – das Zeichnen selbst hat keine Zeitgrenze
//   fehler  (err) → Anzeige der Karte; err.haengt ist true, wenn auch der letzte Versuch hing
//   knopf   HTML des Knopfs „Neu laden“ im Stil der Karte
const PebsLaden = {
  STUFEN: [20, 40, 90], // Sekunden ohne Lebenszeichen je Versuch
  SCHLAF: 10, // so viele Sekunden zwischen zwei Takten: das Gerät war im Schlaf
  PAUSE: 1500, // Millisekunden bis zum nächsten Versuch, wenn die Verbindung abgerissen ist
  _bib: null,
  _bibNr: 0,
  STIL: `<style>.pebs-laden { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; padding: 8px 4px; font-size: 13.5px; color: var(--secondary-text-color); }
    .pebs-laden > ha-icon { --mdc-icon-size: 20px; flex: none; animation: pebs-laden-dreht 1.1s linear infinite; } .pebs-laden-text { min-width: 9em; }
    @keyframes pebs-laden-dreht { to { transform: rotate(360deg); } }</style>`,

  async los(c, arbeit, fehler, knopf = "") {
    PebsLaden.stopp(c);
    const lauf = { v: null };
    c.laden = lauf;
    const hoehe = c.el.offsetHeight; // beim Neuladen die Höhe halten, damit darunter nichts springt
    if (hoehe > 80) c.el.style.minHeight = `${hoehe}px`;
    // einmal aufgebaut, danach ändert sich nur der Text – sonst ginge ein Tipp auf den Knopf ins Leere
    c.el.innerHTML = `${PebsLaden.STIL}<div class="pebs-laden"><ha-icon icon="mdi:loading"></ha-icon><span class="pebs-laden-text">Wird geladen …</span>${knopf}</div>`;
    let hing = "";
    for (let nr = 0; ; nr += 1) {
      const v = PebsLaden._versuch(c, nr, hing);
      lauf.v = v;
      try {
        await Promise.race([arbeit(v), v.haengt]);
        v.ende(false);
        if (c.laden === lauf) { c.laden = null; c.el.style.minHeight = ""; }
        return;
      } catch (err) {
        v.ende(true);
        if (c.laden !== lauf) return; // neu gestartet oder geschlossen
        // Verbindung abgerissen: „Failed to fetch“ bzw. Websocket von Home Assistant getrennt (Fehlercode 3)
        const netz = (err instanceof TypeError && v.was === "Abholen") || (err?.error?.code ?? err?.code) === 3;
        if (err?.geweckt) { nr = -1; hing = ""; continue; }
        if ((err?.haengt || netz) && nr < PebsLaden.STUFEN.length - 1) {
          hing = netz ? "Verbindung abgerissen" : `Hing beim ${v.was}`;
          if (netz) await new Promise((ok) => { setTimeout(ok, PebsLaden.PAUSE); });
          if (c.laden !== lauf) return;
          continue;
        }
        c.laden = null;
        c.el.style.minHeight = "";
        fehler(netz ? new Error(`Die Verbindung ist beim ${v.was} abgerissen.`) : err);
        return;
      }
    }
  },

  /* Laufenden Versuch wirklich abbrechen (Vorschau geschlossen oder neu gestartet). */
  stopp(c) {
    const lauf = c?.laden;
    if (!lauf) return;
    c.laden = null;
    lauf.v?.ende(true);
  },

  _versuch(c, nr, hing) {
    const abbruch = new AbortController();
    const beginn = Date.now();
    let takt = 0;
    let letzter = beginn;
    const v = {
      nr, signal: abbruch.signal, was: "Anmelden", zeit: beginn, hat: 0, von: 0, tot: false, weg: [],
      lebt() { if (v.tot) throw new Error("abgebrochen"); v.zeit = Date.now(); },
      schritt(was) { v.lebt(); v.was = was; },
      fertig() { v.lebt(); clearInterval(takt); },
      ende(abbrechen) {
        clearInterval(takt);
        if (v.tot) return;
        v.tot = true;
        if (!abbrechen) return;
        try { abbruch.abort(); } catch (_err) { /* schon fertig */ }
        for (const f of v.weg) { try { f(); } catch (_err) { /* egal */ } }
      },
    };
    v.haengt = new Promise((_ok, nein) => {
      takt = setInterval(() => {
        const jetzt = Date.now();
        const pause = (jetzt - letzter) / 1000;
        letzter = jetzt;
        if (document.hidden) { v.zeit = jetzt; return; } // im Hintergrund läuft die Zeit nicht
        if (pause > PebsLaden.SCHLAF) { nein(Object.assign(new Error("geweckt"), { geweckt: true })); return; }
        if ((jetzt - v.zeit) / 1000 >= PebsLaden.STUFEN[nr]) {
          nein(Object.assign(new Error(`Es kam auch beim ${nr + 1}. Versuch nichts mehr an (hing beim ${v.was}).`), { haengt: true }));
          return;
        }
        const el = c.el.querySelector(".pebs-laden-text");
        if (!el) return;
        const s = Math.round((jetzt - beginn) / 1000);
        const mb = (b) => (b / 1048576).toLocaleString("de-DE", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
        const stand = v.hat > 524288 ? ` ${mb(v.hat)}${v.von > v.hat ? ` von ${mb(v.von)}` : ""} MB` : s >= 3 ? ` ${s} s` : "";
        el.textContent = nr ? `${hing} – ${nr + 1}. Versuch …${stand}` : `Wird geladen …${stand}`;
      }, 1000);
    });
    v.haengt.catch(() => { /* wertet los() aus */ });
    return v;
  },

  /* Datei über einen signierten Link holen (gilt eine Stunde – nie kürzer, sonst sperrt Home Assistant die Adresse). */
  async holen(v, hass, pfad) {
    v.schritt("Anmelden");
    const s = await hass.callWS({ type: "auth/sign_path", path: pfad, expires: 3600 });
    v.schritt("Abholen");
    const antwort = await fetch(s.path, { signal: v.signal });
    v.lebt();
    if (!antwort.ok) {
      const text = (await antwort.text().catch(() => "")).trim().slice(0, 200);
      throw new Error(text && !text.startsWith("<") ? text : `Fehler ${antwort.status}`);
    }
    const typ = (antwort.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase();
    if (!antwort.body?.getReader) {
      const daten = new Uint8Array(await antwort.arrayBuffer());
      v.schritt("Öffnen");
      return { typ, daten };
    }
    v.von = antwort.headers.get("Content-Encoding") ? 0 : Number(antwort.headers.get("Content-Length")) || 0;
    const leser = antwort.body.getReader();
    const teile = [];
    for (;;) {
      const { done, value } = await leser.read();
      v.lebt();
      if (done) break;
      teile.push(value);
      v.hat += value.length;
    }
    const daten = new Uint8Array(v.hat);
    let stelle = 0;
    for (const t of teile) { daten.set(t, stelle); stelle += t.length; }
    v.schritt("Öffnen");
    return { typ, daten };
  },

  /* PDF mit pdf.js öffnen. Hing schon das Laden von pdf.js, holt der nächste Versuch es unter neuer Adresse – der Browser
     gäbe für dieselbe sonst denselben hängenden Abruf zurück. */
  async pdf(v, basis, stand, daten) {
    if (!PebsLaden._bib) {
      const neu = PebsLaden._bibNr ? `&n=${PebsLaden._bibNr}` : "";
      const b = { da: false };
      b.lib = import(`${basis}pdf.min.js?v=${stand}${neu}`).then((m) => {
        m.GlobalWorkerOptions.workerSrc = `${basis}pdf.worker.min.js?v=${stand}${neu}`;
        b.da = true;
        return m;
      });
      b.weg = () => { if (PebsLaden._bib === b && !b.da) { PebsLaden._bib = null; PebsLaden._bibNr += 1; } };
      b.lib.catch(b.weg);
      PebsLaden._bib = b;
    }
    const b = PebsLaden._bib;
    v.weg.push(b.weg);
    const lib = await b.lib;
    v.schritt("Öffnen");
    const aufgabe = lib.getDocument({ data: daten, wasmUrl: `${basis}wasm/`, useSystemFonts: true, enableXfa: false });
    v.weg.push(() => { Promise.resolve(aufgabe.destroy()).catch(() => { /* egal */ }); });
    const pdf = await aufgabe.promise;
    v.lebt();
    v.weg = []; // ab jetzt gehört das PDF der Karte
    return pdf;
  },
};
// ------------------------------------------------------------------ Ende „Dokument laden, ohne hängen zu bleiben“

// ------------------------------------------------------------------ ✕ zum Leeren (gleich in allen peBs-Karten)
// Jedes Eingabe- und Suchfeld (Text, Zahl, Suche, E-Mail, Telefon, Passwort, mehrzeilig) zeigt rechts ein ✕, sobald etwas
// drinsteht: in Suchfeldern immer, in den anderen Feldern, solange man darin schreibt (am Rechner auch beim Darüberfahren).
// Ein Tipp aufs ✕ leert das Feld und meldet das der Karte wie getippt: „input“ sofort, „change“ beim Verlassen des Felds –
// oder sofort, wenn das Feld nicht ausgewählt war. Ein Suchfeld, das nicht ausgewählt war, wird dabei nicht ausgewählt
// (am Handy geht keine Tastatur auf). Strg+Z direkt danach holt den Text zurück. Am Aufbau der Karte ändert sich nichts:
// Das ✕ ist ein Hintergrundbild im Feld, ein Tipp in seinen Bereich wird abgefangen. Ohne ✕ bleiben Datum und Uhrzeit,
// schreibgeschützte Felder und Felder mit data-pebs-x="aus" (z. B. mit eigenem Knopf zum Leeren).
// Einbinden: PebsLeeren.anbinden(shadowRoot) – auch für Fenster mit eigener Wurzel; mehrfaches Anbinden schadet nicht.
class PebsLeeren {
  static anbinden(wurzel) {
    if (!wurzel) return null;
    let l = PebsLeeren.gebunden.get(wurzel);
    if (!l) {
      l = new PebsLeeren(wurzel);
      PebsLeeren.gebunden.set(wurzel, l);
    }
    return l;
  }

  constructor(wurzel) {
    this.wurzel = wurzel;
    this.treffer = null;
    this.ueber = null;
    try {
      const blatt = new CSSStyleSheet();
      blatt.replaceSync(PebsLeeren.stil());
      wurzel.adoptedStyleSheets = [...(wurzel.adoptedStyleSheets || []), blatt];
    } catch (e) {
      return; // ältere Browser oder Tests ohne echtes DOM: ohne ✕
    }
    if (typeof wurzel.addEventListener !== "function") return;
    this.markieren(wurzel);
    if (typeof MutationObserver !== "undefined") {
      new MutationObserver((liste) => {
        for (const m of liste) for (const n of m.addedNodes) if (n.nodeType === 1) this.markieren(n);
      }).observe(wurzel, { childList: true, subtree: true });
    }
    const an = (art, f) => wurzel.addEventListener(art, f, true);
    an("pointerdown", (e) => this.runter(e));
    an("mousedown", (e) => {
      // Ohne frisches pointerdown hier prüfen: Am Handy schluckt der Griff zum Vergrößern niedriger Textfelder (unten rechts,
      // für Finger größer) die Berührung, nur mousedown und click kommen an (seit 28.12.2026).
      const t = this.treffer;
      if (!t || t.el !== e.target || Date.now() - t.zeit > 2500) this.runter(e);
      if (this.treffer && this.treffer.el === e.target) e.preventDefault(); // Fokus und Einfügemarke bleiben, wo sie sind
    });
    an("click", (e) => this.klick(e));
    an("pointerover", (e) => {
      if (e.pointerType === "mouse") this.breite(e.target);
    });
    an("pointermove", (e) => this.zeiger(e));
    an("pointerout", (e) => {
      if (e.target === this.ueber) this.zeiger(null);
    });
    an("focusin", (e) => this.breite(e.target));
    an("focusout", (e) => this.verlassen(e.target));
    an("input", (e) => {
      if (e.isTrusted && e.target) delete e.target._pebsLeerAlt; // danach selbst getippt: Strg+Z wie gewohnt
      if (e.target && e.target.localName === "textarea") this.breite(e.target); // Rollbalken kann dazukommen
    });
    an("change", (e) => {
      if (e.target) delete e.target._pebsLeerOffen;
    });
    an("keydown", (e) => this.taste(e));
  }

  static feld(el) {
    if (!el || el.nodeType !== 1) return false;
    if (el.localName === "textarea") return true;
    return el.localName === "input" && PebsLeeren.TYPEN.includes(el.type);
  }

  static suche(el) {
    if (el.type === "search" || el.getAttribute("role") === "searchbox") return true;
    const d = el.dataset ? Object.values(el.dataset) : [];
    const text = [el.name, el.getAttribute("class"), el.getAttribute("aria-label"), el.getAttribute("placeholder"), ...d].join(" ");
    return /such|search|filter/i.test(text);
  }

  // Felder kennzeichnen; ohne Platzhalter bekommen sie einen leeren, damit :placeholder-shown „leer“ anzeigt
  markieren(knoten) {
    const liste = PebsLeeren.feld(knoten) ? [knoten] : knoten.querySelectorAll ? knoten.querySelectorAll("input, textarea") : [];
    for (const el of liste) {
      if (!PebsLeeren.feld(el) || el.hasAttribute("data-pebs-x")) continue;
      const suche = PebsLeeren.suche(el);
      el.setAttribute("data-pebs-x", suche ? "suche" : "");
      if (!(el.getAttribute("placeholder") || "").trim()) el.setAttribute("placeholder", " ");
      if (suche && el.isConnected) this.breite(el);
    }
  }

  aktiv(el) {
    const a = el && el.getAttribute("data-pebs-x");
    return a !== null && a !== undefined && a !== "aus";
  }

  // Schmale Felder bekommen ein kleineres ✕; in mehrzeiligen Feldern rückt es links neben den Rollbalken
  breite(el) {
    if (!PebsLeeren.feld(el) || !this.aktiv(el)) return;
    if (el.localName === "textarea") {
      const st = getComputedStyle(el);
      const rb = el.offsetWidth - el.clientWidth - (parseFloat(st.borderLeftWidth) || 0) - (parseFloat(st.borderRightWidth) || 0);
      const neu = rb > 0 ? `${rb}px` : "";
      if (el.style.getPropertyValue("--pebs-x-rb") !== neu) {
        if (neu) el.style.setProperty("--pebs-x-rb", neu);
        else el.style.removeProperty("--pebs-x-rb");
      }
      return;
    }
    const w = el.offsetWidth;
    if (w) el.toggleAttribute("data-pebs-x-eng", w < 110);
  }

  leer(el) {
    try {
      return el.matches(":placeholder-shown");
    } catch (e) {
      return !el.value;
    }
  }

  // Ist das ✕ gerade zu sehen?
  sichtbar(el, e) {
    if (!this.aktiv(el) || el.readOnly || el.disabled || this.leer(el)) return false;
    if (el.getAttribute("data-pebs-x") === "suche" || this.wurzel.activeElement === el) return true;
    if (!e || e.pointerType !== "mouse") return false;
    try {
      return matchMedia("(any-hover: hover)").matches;
    } catch (x) {
      return true;
    }
  }

  // Liegt der Zeiger auf dem ✕? Rechts im Feld, bei mehrzeiligen Feldern oben rechts
  imX(el, e) {
    const r = el.getBoundingClientRect();
    if (!r.width) return false;
    const st = getComputedStyle(el);
    const rechts = el.localName === "textarea" // mehrzeilig: links vom Rollbalken
      ? r.left + (parseFloat(st.borderLeftWidth) || 0) + el.clientWidth
      : r.right - (parseFloat(st.borderRightWidth) || 0);
    const breite = el.hasAttribute("data-pebs-x-eng") ? 26 : 34;
    if (e.clientX < rechts - breite || e.clientX > rechts + 1) return false;
    if (el.localName === "textarea") return e.clientY <= r.top + (parseFloat(st.borderTopWidth) || 0) + 34;
    return true;
  }

  runter(e) {
    this.treffer = null;
    const el = e.target;
    if (e.button || !PebsLeeren.feld(el) || !this.sichtbar(el, e) || !this.imX(el, e)) return;
    this.treffer = { el, fokus: this.wurzel.activeElement === el, zeit: Date.now() };
  }

  klick(e) {
    const t = this.treffer;
    this.treffer = null;
    if (!t || t.el !== e.target || e.button || Date.now() - t.zeit > 2500 || !this.imX(t.el, e)) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    this.leeren(t.el, t.fokus);
  }

  leeren(el, fokus) {
    el._pebsLeerAlt = el.value;
    el.value = "";
    this.melden(el, fokus);
    if (fokus && !el.isConnected) this.wiederfinden(el); // die Karte hat das Feld neu gezeichnet: dort weiterschreiben
  }

  // input sofort; change beim Verlassen des Felds wie beim Tippen – oder sofort, wenn es nicht ausgewählt ist
  melden(el, fokus) {
    let ereignis;
    try {
      ereignis = new InputEvent("input", { bubbles: true, composed: true, inputType: "deleteContentBackward" });
    } catch (x) {
      ereignis = new Event("input", { bubbles: true, composed: true });
    }
    el.dispatchEvent(ereignis);
    if (fokus && el.isConnected && this.wurzel.activeElement === el) el._pebsLeerOffen = true;
    else el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  verlassen(el) {
    if (!el || !el._pebsLeerOffen) return;
    delete el._pebsLeerOffen;
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  wiederfinden(alt) {
    const merkmal = (el) => [el.localName, el.type, el.name, el.getAttribute("class"),
      ...[...el.attributes].filter((a) => a.name.startsWith("data-") && !a.name.startsWith("data-pebs-x")).map((a) => `${a.name}=${a.value}`)].join("|");
    const m = merkmal(alt);
    const gleich = [...this.wurzel.querySelectorAll("input, textarea")].filter((el) => merkmal(el) === m);
    if (gleich.length === 1) {
      try {
        gleich[0].focus({ preventScroll: true });
      } catch (x) {
        /* nichts */
      }
    }
  }

  // Strg+Z gleich nach dem Leeren holt den Text zurück
  taste(e) {
    const el = e.target;
    if (!el || el._pebsLeerAlt === undefined || el.value !== "") return;
    if (!(e.ctrlKey || e.metaKey) || e.shiftKey || e.altKey || String(e.key).toLowerCase() !== "z") return;
    e.preventDefault();
    const alt = el._pebsLeerAlt;
    delete el._pebsLeerAlt;
    el.value = alt;
    const offen = el._pebsLeerOffen;
    delete el._pebsLeerOffen;
    el.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    if (!offen) el.dispatchEvent(new Event("change", { bubbles: true })); // war das Leeren schon gemeldet, auch das Zurückholen
  }

  // Maus über dem ✕: Hand als Zeiger, ✕ dunkler
  zeiger(e) {
    const el = e && e.pointerType === "mouse" && PebsLeeren.feld(e.target) && this.sichtbar(e.target, e) && this.imX(e.target, e)
      ? e.target : null;
    if (el === this.ueber) return;
    if (this.ueber) this.ueber.removeAttribute("data-pebs-x-ueber");
    this.ueber = el;
    if (el) el.setAttribute("data-pebs-x-ueber", "");
  }

  static stil() {
    const bild = (deckung) => `url("data:image/svg+xml,${encodeURIComponent(
      `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><circle cx='12' cy='12' r='10' fill='#7a7a7a' fill-opacity='${deckung}'/>`
      + "<path d='M8.2 8.2l7.6 7.6M15.8 8.2l-7.6 7.6' stroke='#fff' stroke-width='2.2' stroke-linecap='round'/></svg>")}")`;
    const v = '[data-pebs-x]:not([data-pebs-x="aus"]):not(:placeholder-shown):read-write';
    const zu = (z) => [`${v}:is(:focus, [data-pebs-x="suche"])${z}`];
    const ueber = (z) => [`${v}:hover${z}`];
    const regel = (sel, inhalt) => `${sel.join(", ")} { ${inhalt} }`;
    const an = `padding-right:30px !important; background-image:${bild(0.6)} !important; background-repeat:no-repeat !important;
      background-size:18px 18px !important; background-position:right 7px center !important; background-origin:padding-box !important;`;
    const eng = "padding-right:24px !important; background-size:15px 15px !important; background-position:right 5px center !important;";
    const oben = "background-position:right calc(7px + var(--pebs-x-rb, 0px)) top 7px !important;";
    const ohneDreher = "-webkit-appearance:none; appearance:none; margin:0;";
    return `
      ${regel(zu(""), an)}
      ${regel(zu("[data-pebs-x-eng]"), eng)}
      ${regel(zu("").map((s) => `textarea${s}`), oben)}
      ${regel(zu("[data-pebs-x-eng]").map((s) => `input[type="number"]${s}::-webkit-inner-spin-button`), ohneDreher)}
      @media (any-hover: hover) {
        ${regel(ueber(""), an)}
        ${regel(ueber("[data-pebs-x-eng]"), eng)}
        ${regel(ueber("").map((s) => `textarea${s}`), oben)}
        ${regel(ueber("[data-pebs-x-eng]").map((s) => `input[type="number"]${s}::-webkit-inner-spin-button`), ohneDreher)}
        ${v}[data-pebs-x-ueber] { cursor:pointer !important; background-image:${bild(0.9)} !important; }
      }
      textarea[data-pebs-x]:not([data-pebs-x="aus"]):read-write { padding-right:30px !important; }
      input[type="search"][data-pebs-x]:not([data-pebs-x="aus"])::-webkit-search-cancel-button { -webkit-appearance:none; appearance:none; display:none; }
    `;
  }
}
PebsLeeren.TYPEN = ["text", "search", "number", "email", "url", "tel", "password"];
PebsLeeren.gebunden = new WeakMap();
// ------------------------------------------------------------------ Ende „✕ zum Leeren“

// ------------------------------------------------------------------ Markieren und kopieren (gleich in allen peBs-Karten)
// Home Assistant sperrt im Dashboard das Markieren (hui-root: user-select:none). Der Baustein macht Texte und Zahlen der
// Karte wieder markierbar (am Handy lange drücken, am Rechner ziehen oder doppelklicken); Knöpfe, Reiter und Schalter
// bleiben ausgenommen. Solange etwas markiert oder ein Zettel offen ist, hält halten() das Neuzeichnen an und holt es
// danach nach. Der Klick am Ende einer Markierung löst nichts aus. In Diagrammen öffnet ein Tipp auf einen Teil mit
// data-tip (HTML) oder SVG-<title> einen Zettel mit den Werten: Er bleibt stehen, bis woanders getippt wird, lässt sich
// markieren und kopiert mit „Kopieren“ alles. zeigen(html|{text}, ereignis, element[, behaelter]) öffnet ihn auch für eigene Tooltips.
// Optionen: nurIn = nur diese Teile markierbar, tips = eigene Tooltips der Karte (bei offenem Zettel ausgeblendet),
// aktionen = weitere Teile, die selbst etwas tun (dort kein Zettel), titel = auch der Hinweistext (title) von HTML-Teilen.
class PebsMarkieren {
  constructor(wurzel, optionen = {}) {
    this.wurzel = wurzel;
    this.opt = optionen;
    this.wartet = new Map(); // aufgeschobenes Neuzeichnen, je Aufruf nur das letzte
    this.zettelEl = null;
    this.tippsBlatt = null;
    try {
      const blatt = new CSSStyleSheet();
      blatt.replaceSync(PebsMarkieren.stil(optionen));
      const neu = [blatt];
      if (optionen.tips) {
        this.tippsBlatt = new CSSStyleSheet();
        this.tippsBlatt.replaceSync(`${optionen.tips} { visibility:hidden !important; }`);
        this.tippsBlatt.disabled = true;
        neu.push(this.tippsBlatt);
      }
      wurzel.adoptedStyleSheets = [...(wurzel.adoptedStyleSheets || []), ...neu];
    } catch (e) {
      /* ältere Browser: ohne eigenen Stil */
    }
    if (!wurzel || typeof wurzel.addEventListener !== "function") return; // ohne echtes DOM (Tests)
    wurzel.addEventListener("pointerdown", (e) => this._runter(e), true);
    wurzel.addEventListener("click", (e) => this._klickVorher(e), true);
    wurzel.addEventListener("click", (e) => this._klickNachher(e));
    PebsMarkieren.global();
  }

  static stil(o) {
    return `${o.nurIn || ":host"} { -webkit-user-select:text; user-select:text; -webkit-touch-callout:default; }
    ${PebsMarkieren.NICHT_MARKIERBAR} { -webkit-user-select:none; user-select:none; }
    input, textarea, [contenteditable]:not([contenteditable="false"]) { -webkit-user-select:text; user-select:text; }
    .pebs-mk-zettel { position:absolute; z-index:30; box-sizing:border-box; min-width:130px; max-width:min(300px, calc(100% - 8px));
      padding:8px 10px 6px; border-radius:10px; border:1px solid var(--divider-color, #ddd); text-align:left; white-space:normal;
      background:var(--card-background-color, var(--ha-card-background, #fff)); color:var(--primary-text-color, #212121);
      box-shadow:0 4px 14px rgba(0,0,0,.22); font-size:.82rem; line-height:1.4; font-weight:normal; letter-spacing:normal;
      -webkit-user-select:text; user-select:text; pointer-events:auto; cursor:auto; }
    .pebs-mk-inhalt { overflow-wrap:anywhere; }
    .pebs-mk-inhalt.pebs-mk-text { white-space:pre-line; }
    .pebs-mk-leiste { display:flex; justify-content:flex-end; gap:6px; margin-top:6px; }
    .pebs-mk-zettel button { all:unset; display:inline-flex; align-items:center; box-sizing:border-box; padding:3px 10px; min-height:26px;
      border-radius:13px; border:1px solid var(--divider-color, #ddd); font:inherit; font-size:.78rem; line-height:1.2;
      color:var(--primary-color, #03a9f4); background:transparent; cursor:pointer; -webkit-user-select:none; user-select:none; }
    .pebs-mk-zettel button:focus-visible { outline:2px solid var(--primary-color, #03a9f4); outline-offset:1px; }
    .pebs-mk-zettel button.pebs-mk-zu { color:var(--secondary-text-color, #727272); }`;
  }

  // Markierter Text in dieser Karte?
  markiert() {
    let s = null;
    try {
      s = this.wurzel.getSelection ? this.wurzel.getSelection() : document.getSelection();
    } catch (e) {
      s = null;
    }
    if (!s || s.isCollapsed || !s.rangeCount || !String(s).trim()) return false;
    const drin = (n) => !!n && (n === this.wurzel.host || this.wurzel.contains(n));
    if (drin(s.anchorNode) || drin(s.focusNode)) return true;
    try {
      const r = s.getComposedRanges ? s.getComposedRanges({ shadowRoots: [this.wurzel] })[0] : null;
      return !!r && (drin(r.startContainer) || drin(r.endContainer));
    } catch (e) {
      return false;
    }
  }

  belegt() {
    if (this.zettelEl && !this.zettelEl.isConnected) this.zettelZu(false);
    return !!this.zettelEl || this.markiert();
  }

  // Am Anfang des Neuzeichnens: if (this._mk.halten(() => this._render())) return; – später kommt jeder Aufruf einmal dran
  halten(weiter) {
    if (!this.belegt()) return false;
    const k = String(weiter);
    this.wartet.delete(k);
    this.wartet.set(k, weiter);
    PebsMarkieren.wartende.add(this);
    return true;
  }

  nachholen() {
    if (PebsMarkieren.unten || this.belegt()) return;
    PebsMarkieren.wartende.delete(this);
    const alle = [...this.wartet.values()];
    this.wartet.clear();
    alle.forEach((f) => {
      try {
        f();
      } catch (e) {
        console.error(e);
      }
    });
  }

  // Knopf antippen beendet die Markierung, damit er wirkt; in Text tippen erledigt der Browser selbst
  _runter(e) {
    if (e.button || !this.markiert()) return;
    let weg = !!this.opt.nurIn;
    for (const el of e.composedPath()) {
      if (el === this.wurzel) break;
      if (!el || el.nodeType !== 1) continue;
      if (el.matches(PebsMarkieren.STEUERUNG)) {
        weg = true;
        break;
      }
      const st = getComputedStyle(el);
      const us = st.userSelect || st.webkitUserSelect;
      if (us && us !== "auto") {
        weg = us === "none";
        break;
      }
    }
    if (weg) {
      try {
        document.getSelection().removeAllRanges();
      } catch (e2) {
        /* nichts */
      }
    }
  }

  // Ende einer Markierung (ziehen, doppelt oder dreifach klicken): nicht auf- und zuklappen oder auswählen
  _klickVorher(e) {
    if (e.button || !this.markiert()) return;
    let zusammenfassung = false;
    for (const el of e.composedPath()) {
      if (el === this.wurzel) break;
      if (!el || el.nodeType !== 1) continue;
      if (el.matches(PebsMarkieren.STEUERUNG)) return;
      if (el.localName === "summary") zusammenfassung = true;
    }
    e.stopImmediatePropagation();
    e.stopPropagation();
    if (zusammenfassung) e.preventDefault();
  }

  _klickNachher(e) {
    if (e.button || this.markiert()) return;
    let quelle = null;
    for (const el of e.composedPath()) {
      if (el === this.wurzel) break;
      if (!el || el.nodeType !== 1) continue;
      if (el.classList.contains("pebs-mk-zettel") || el.matches(PebsMarkieren.AKTION)) return;
      if (this.opt.aktionen && el.matches(this.opt.aktionen)) return;
      if (!quelle) quelle = PebsMarkieren.quelle(el, this.opt.titel);
    }
    if (!quelle) return;
    // erst nach den Klick-Handlern der Karte: zeichnet sie dabei neu, war es eine Aktion – dann kein Zettel
    const pfad = e.composedPath();
    const ort = { clientX: e.clientX, clientY: e.clientY, composedPath: () => pfad };
    setTimeout(() => {
      if (quelle.el.isConnected && !this.markiert()) {
        this.zeigen(quelle.html != null ? quelle.html : { text: quelle.text }, ort, quelle.el);
      }
    }, 0);
  }

  static quelle(el, mitTitel) {
    const tip = el.getAttribute("data-tip");
    if (tip && tip.trim()) return { el, html: tip };
    if (typeof SVGElement !== "undefined" && el instanceof SVGElement) {
      const t = [...el.children].find((k) => k.localName === "title");
      const text = t ? t.textContent.trim() : "";
      if (text) return { el, text };
    }
    const titel = mitTitel ? (el.getAttribute("title") || "").trim() : "";
    return titel ? { el, text: titel } : null;
  }

  // Zettel mit den Werten (html: Text mit HTML der Karte, sonst { text }); behaelter: wohin (auch die Wurzel selbst)
  zeigen(inhaltWert, ereignis, el, behaelter) {
    this.zettelZu(false);
    const pfad = ereignis && ereignis.composedPath ? ereignis.composedPath() : [];
    // Kind ohne eigenes Schatten-DOM (dort würde der Zettel nicht gezeigt), sonst die Wurzel selbst
    const ohne = (x) => x && x.nodeType === 1 && !x.shadowRoot && !/^(style|link|script|template)$/.test(x.localName);
    behaelter = behaelter
      || pfad.find((x) => x && x.localName === "ha-card" && this.wurzel.contains(x))
      || (el && el.closest && el.closest("ha-card"))
      || this.wurzel.querySelector("ha-card")
      || [...this.wurzel.children].find(ohne)
      || this.wurzel;
    const mass = behaelter.host || behaelter; // an der Wurzel selbst: an der Karte messen
    const z = document.createElement("div");
    z.className = "pebs-mk-zettel";
    z.setAttribute("role", "dialog");
    z.setAttribute("aria-label", "Werte");
    z.innerHTML = '<div class="pebs-mk-inhalt"></div><div class="pebs-mk-leiste">'
      + '<button type="button" class="pebs-mk-kopieren">Kopieren</button>'
      + '<button type="button" class="pebs-mk-zu" title="Schließen" aria-label="Schließen">✕</button></div>';
    const inhalt = z.firstElementChild;
    if (typeof inhaltWert === "string") inhalt.innerHTML = inhaltWert;
    else {
      inhalt.textContent = (inhaltWert && inhaltWert.text) || "";
      inhalt.classList.add("pebs-mk-text");
    }
    z.querySelector(".pebs-mk-kopieren").addEventListener("click", async (ev) => {
      ev.stopPropagation();
      const k = ev.currentTarget;
      const ok = await PebsMarkieren.kopieren(inhalt.innerText.trim());
      k.textContent = ok ? "✓ Kopiert" : "✗ Nicht kopiert";
      clearTimeout(k._uhr);
      k._uhr = setTimeout(() => { k.textContent = "Kopieren"; }, 1800);
    });
    z.querySelector(".pebs-mk-zu").addEventListener("click", (ev) => {
      ev.stopPropagation();
      this.zettelZu();
    });
    if (getComputedStyle(mass).position === "static") mass.style.position = "relative";
    behaelter.appendChild(z);
    this.zettelEl = z;
    PebsMarkieren.offen.add(this);
    if (this.tippsBlatt) this.tippsBlatt.disabled = false;
    this._legen(z, mass, ereignis, el);
  }

  _legen(z, b, e, el) {
    const er = el && el.getBoundingClientRect ? el.getBoundingClientRect() : b.getBoundingClientRect();
    const x = e && e.clientX ? e.clientX : er.left + er.width / 2;
    const y = e && e.clientY ? e.clientY : er.top + er.height / 2;
    const br = b.getBoundingClientRect();
    const ox = br.left + b.clientLeft;
    const oy = br.top + b.clientTop;
    const zb = z.offsetWidth;
    const zh = z.offsetHeight;
    const bb = b.clientWidth;
    const bh = b.clientHeight;
    const links = Math.max(4, Math.min(x - ox - zb / 2, bb - zb - 4));
    let oben = y - oy + 16;
    if (oben + zh > bh - 4 && y - oy - zh - 16 >= 4) oben = y - oy - zh - 16;
    const st = getComputedStyle(b);
    const schneidet = st.overflowX !== "visible" || st.overflowY !== "visible";
    if (schneidet && (oben + zh > bh - 2 || oben < 2 || zb > bb - 8)) {
      // Karte zu klein und schneidet ab: über allem am Bildschirm festmachen
      z.style.position = "fixed";
      const fl = Math.max(4, Math.min(x - zb / 2, window.innerWidth - zb - 4));
      const fo = y + 16 + zh > window.innerHeight - 4 ? Math.max(4, y - zh - 16) : y + 16;
      z.style.left = `${fl}px`;
      z.style.top = `${fo}px`;
      const ist = z.getBoundingClientRect(); // ein Vorfahr mit transform verschiebt „fixed“ – ausgleichen
      z.style.left = `${2 * fl - ist.left}px`;
      z.style.top = `${2 * fo - ist.top}px`;
      return;
    }
    z.style.left = `${links}px`;
    z.style.top = `${oben}px`;
  }

  zettelZu(nachholen = true) {
    if (this.zettelEl) this.zettelEl.remove();
    this.zettelEl = null;
    PebsMarkieren.offen.delete(this);
    if (this.tippsBlatt) this.tippsBlatt.disabled = true;
    if (nachholen) PebsMarkieren.spaeter();
  }

  static async kopieren(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch (e) {
      /* weiter mit dem alten Weg */
    }
    const feld = document.createElement("textarea");
    feld.value = text;
    feld.setAttribute("readonly", "");
    feld.style.cssText = "position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;";
    document.body.appendChild(feld);
    feld.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (e) {
      ok = false;
    }
    feld.remove();
    return ok;
  }

  static spaeter(ms = 150) {
    clearTimeout(PebsMarkieren.uhr);
    PebsMarkieren.uhr = setTimeout(() => [...PebsMarkieren.wartende].forEach((m) => m.nachholen()), ms);
  }

  static global() {
    if (PebsMarkieren.bereit || typeof document === "undefined" || typeof document.addEventListener !== "function") return;
    PebsMarkieren.bereit = true;
    document.addEventListener("selectionchange", () => PebsMarkieren.spaeter());
    window.addEventListener("pointerdown", (e) => {
      PebsMarkieren.unten = true;
      const pfad = e.composedPath();
      [...PebsMarkieren.offen].forEach((m) => {
        if (!pfad.includes(m.zettelEl)) m.zettelZu();
      });
      // Tipp außerhalb einer wartenden Karte beendet deren Markierung – wo nichts markierbar ist, hebt der Browser
      // sie sonst nicht auf und die Karte bliebe angehalten
      if (!e.button) {
        [...PebsMarkieren.wartende].forEach((m) => {
          if (!pfad.includes(m.wurzel.host) && m.markiert()) {
            try {
              document.getSelection().removeAllRanges();
            } catch (e2) {
              /* nichts */
            }
          }
        });
      }
    }, true);
    const hoch = () => {
      PebsMarkieren.unten = false;
      PebsMarkieren.spaeter(300);
    };
    window.addEventListener("pointerup", hoch, true);
    window.addEventListener("pointercancel", hoch, true);
    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape") [...PebsMarkieren.offen].forEach((m) => m.zettelZu());
    }, true);
  }
}
PebsMarkieren.wartende = new Set();
PebsMarkieren.offen = new Set();
PebsMarkieren.unten = false;
PebsMarkieren.LEER = { halten: () => false, zeigen() {}, zettelZu() {}, markiert: () => false };
PebsMarkieren.STEUERUNG = "button, a[href], input, select, textarea, label, option, [role=tab], [role=link], [role=menuitem], "
  + "[role=option], [role=checkbox], [role=switch], [role=slider], [contenteditable]:not([contenteditable=false]), ha-icon-button, "
  + "ha-button, mwc-button, ha-switch, ha-checkbox, ha-radio, ha-select, ha-textfield, ha-slider, ha-formfield";
PebsMarkieren.AKTION = `${PebsMarkieren.STEUERUNG}, summary, [role=button], [data-aktion], [data-action], [data-a], [data-tab], [data-pick], [onclick]`;
PebsMarkieren.NICHT_MARKIERBAR = "button, label, select, option, [role=tab], [role=switch], [role=checkbox], [draggable=true], "
  + "ha-icon, ha-svg-icon, ha-state-icon, ha-icon-button, ha-button, mwc-button, ha-switch, ha-checkbox, ha-radio, ha-slider, ha-select";
// ------------------------------------------------------------------ Ende „Markieren und kopieren“

// ------------------------------------------------------------------ Weitergeben (gleich in allen peBs-Karten)
// Unter jeder Einschätzung und jedem Eintrag – Befunden, Hinweisen, Empfehlungen, Fristen, Buchungen, Antworten von
// Claude … – stehen vier Knöpfe: „Kopieren“ legt Titel und Text in die Zwischenablage (auch ohne HTTPS). „Teilen“ schickt
// sie an eine App: in der Android-App von Home Assistant über die Android-Auswahl „Teilen mit …“ (ein intent:-Link, den
// die App an Android weiterreicht), im Browser mit HTTPS über die Teilen-Funktion des Systems, sonst wird kopiert.
// „Als Aufgabe“ öffnet das Formular „Neue Aufgabe“ von peBs Familienaufgaben vorausgefüllt über der Seite (ohne
// Familienaufgaben fehlt der Knopf). „Claude fragen“ schickt eine Frage samt Text des Eintrags an den peBs Assistenten
// (Dienst frage); dieselbe Claude-Aufgabe, die dort die Dokumente auswertet, beantwortet sie. Frage, Stand und Antwort
// stehen danach unter dem Eintrag (Websocket pebs_assistent/fragen) – die Antwort wieder mit Kopieren, Teilen, Als
// Aufgabe. Unter der letzten Antwort steht „Antworten“: Das Feld öffnet sich genau dort, die Antwort geht mit
// antwort_auf als weitere Frage zum selben Eintrag (Assistent ab 1.68.0). Mit erledigen = { domain, ziel, was } – nur
// bei Einträgen, die sich abhaken lassen, z. B. offenen Hinweisen – darf Claude den Eintrag abhaken, wenn die Frage
// sagt, dass er erledigt ist: Der Assistent ruft dann <domain>.eintrag_erledigt auf (ziel, auftrag, grund, antwort →
// ok, text, ziele); das Ergebnis steht unter der Antwort, mit „Rückgängig“ (Dienst auftrag, aktion erledigt_zurueck).
// Angelegte Aufgaben merkt sich peBs Familienaufgaben (ab 1.13.0, Feld „verweis“ = Schlüssel des Eintrags,
// Dienst verweise): Unter dem Eintrag steht dann auf jedem Gerät „Als Aufgabe angelegt: …“ mit Link, erledigte mit
// „erledigt“, gelöschte nicht mehr (bei älteren Fassungen nur auf dem Gerät, das sie angelegt hat).
// Karte: PebsWeitergeben.knoepfe(this, { id, titel, text, quelle, tags, aufgabe, notiz, kopieren, betreff, frist,
// geplant, fragen, dom }[, { klasse, kompakt }]) gibt die Leiste als HTML zurück – id = fester Schlüssel des Eintrags
// (sonst der Titel), quelle = Name der Integration, aufgabe = Titel der Aufgabe (sonst titel), notiz = Notiz der Aufgabe
// (sonst Titel, Text und Herkunft), kopieren = nur dieser Text beim Kopieren, frist bzw. geplant = Frist bzw. Termin der
// Aufgabe (JJJJ-MM-TT; vergangene Daten bleiben leer), fragen: false = ohne „Claude fragen“ (z. B. wo die Karte eigene
// Rückfragen hat), dom: true bzw. ein CSS-Selektor = den Text erst beim Tippen aus dem umgebenden Bereich lesen (was
// dort zu sehen ist, ohne Knöpfe und Eingabefelder) – für Abschnitte, deren Text sich schwer zusammensetzen lässt.
// Klicks und Eingaben fängt der Baustein selbst an this.shadowRoot ab, in der Erfassungsphase – so klappt ein
// umgebender Klick-Bereich nichts auf oder zu. PebsWeitergeben.text(...teile) setzt Zeilen ohne leere Teile zusammen.
class PebsWeitergeben {
  static knoepfe(karte, e, opt = {}) {
    if (!karte || !e || !(e.titel || e.text)) return "";
    const k = PebsWeitergeben.schluessel(e);
    PebsWeitergeben.ablegen(karte, k, e);
    PebsWeitergeben.binden(karte);
    if (!PebsWeitergeben.karten) PebsWeitergeben.karten = new Set();
    PebsWeitergeben.karten.add(karte);
    PebsWeitergeben.verweiseLaden(karte);
    const esc = PebsWeitergeben.esc;
    const knopf = (art, icon, text, hinweis) => `<button type="button" class="pebs-wg-knopf" data-pebs-wg="${art}" data-pebs-wg-k="${k}" title="${esc(hinweis)}"><ha-icon icon="${icon}"></ha-icon><span>${text}</span></button>`;
    const fragen = PebsWeitergeben.fragenDa(karte, e);
    if (fragen) PebsWeitergeben.fragenLaden(karte, e.quelle);
    const klassen = ["pebs-wg", opt.klasse || "", opt.kompakt ? "pebs-wg-kompakt" : ""].filter(Boolean).join(" ");
    return `<div class="${esc(klassen)}" data-pebs-wg-leiste="${k}">`
      + knopf("kopieren", "mdi:content-copy", "Kopieren", "Text in die Zwischenablage kopieren")
      + knopf("teilen", "mdi:share-variant", "Teilen", "An eine App senden, z. B. WhatsApp oder E-Mail")
      + (PebsWeitergeben.aufgabenDa(karte) ? knopf("aufgabe", "mdi:clipboard-plus-outline", "Als Aufgabe", "Als Aufgabe in peBs Familienaufgaben anlegen – das Formular öffnet sich vorausgefüllt") : "")
      + (fragen ? knopf("fragen", "mdi:chat-question-outline", "Claude fragen", "Frage zu diesem Eintrag an Claude – die Antwort erscheint hier") : "")
      + `<div class="pebs-wg-unten" data-pebs-wg-unten="${k}">${PebsWeitergeben.untenHtml(karte, k, e)}</div></div>`;
  }

  // Zeilen zusammensetzen: leere Teile fallen weg, Listen werden aufgelöst
  static text(...teile) {
    return teile.flat(3).map((t) => (t === null || t === undefined || t === false ? "" : String(t).trim())).filter(Boolean).join("\n");
  }

  static schluessel(e) {
    const s = `${e.quelle || ""}|${e.id || e.titel || e.text || ""}`;
    let h = 0x811c9dc5;
    for (let i = 0; i < s.length; i += 1) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return `w${h.toString(36)}`;
  }

  static ablegen(karte, k, e) {
    if (!karte.__pebsWg) karte.__pebsWg = new Map();
    const m = karte.__pebsWg;
    m.delete(k);
    m.set(k, e);
    if (m.size > 800) [...m.keys()].slice(0, 400).forEach((alt) => m.delete(alt));
  }

  static binden(karte) {
    const w = karte.shadowRoot;
    if (!w || typeof w.addEventListener !== "function") return;
    if (!w.__pebsWgBlatt) {
      try {
        w.__pebsWgBlatt = new CSSStyleSheet();
        w.__pebsWgBlatt.replaceSync(PebsWeitergeben.STIL);
      } catch (x) {
        w.__pebsWgBlatt = "ohne"; // ältere Browser: ohne eigenen Stil
      }
    }
    // Setzt eine Karte ihre Stile später neu, den eigenen wieder dazunehmen
    if (w.__pebsWgBlatt !== "ohne" && Array.isArray(w.adoptedStyleSheets) && !w.adoptedStyleSheets.includes(w.__pebsWgBlatt)) {
      try {
        w.adoptedStyleSheets = [...w.adoptedStyleSheets, w.__pebsWgBlatt];
      } catch (x) {
        /* ohne eigenen Stil */
      }
    }
    if (w.__pebsWgAn) return;
    w.__pebsWgAn = true;
    w.addEventListener("click", (ev) => {
      const el = ev.target && ev.target.closest ? ev.target.closest("[data-pebs-wg]") : null;
      if (el) {
        ev.preventDefault();
        ev.stopPropagation();
        PebsWeitergeben.klick(karte, el);
      } else if (ev.target && ev.target.closest && ev.target.closest(".pebs-wg-form")) {
        ev.stopPropagation(); // Tipp ins Frage-Feld: nichts auf- oder zuklappen
      }
    }, true);
    // Eingaben im Frage-Feld merken (übersteht das Neuzeichnen der Karte) und nicht an die Karte weitergeben
    const eingabe = (ev) => {
      const el = ev.target;
      if (!el || !el.dataset || !el.dataset.pebsWgFeld) return;
      ev.stopPropagation();
      const f = karte.__pebsWgFrage;
      if (f) f[el.dataset.pebsWgFeld] = el.value;
      PebsWeitergeben.schreibmarke(karte, el);
    };
    w.addEventListener("input", eingabe, true);
    w.addEventListener("change", eingabe, true);
    w.addEventListener("keydown", (ev) => {
      if (ev.target && ev.target.dataset && ev.target.dataset.pebsWgFeld) ev.stopPropagation();
    }, true);
    ["focusin", "keyup", "pointerup"].forEach((art) => w.addEventListener(art, (ev) => PebsWeitergeben.schreibmarke(karte, ev.target), true));
    // Verlässt man das Frage-Feld selbst (es ist danach noch da), bleibt es beim Neuzeichnen unausgewählt
    w.addEventListener("focusout", (ev) => {
      const el = ev.target;
      if (!el || !el.dataset || el.dataset.pebsWgFeld !== "text") return;
      setTimeout(() => {
        const f = karte.__pebsWgFrage;
        if (f && el.isConnected && w.activeElement !== el) f.tippt = 0;
      }, 0);
    }, true);
    // Zeichnet die Karte neu, während im Frage-Feld getippt wird: Feld wieder auswählen, Schreibmarke an dieselbe Stelle
    if (!w.__pebsWgBeobachter && typeof MutationObserver === "function") {
      w.__pebsWgBeobachter = new MutationObserver(() => {
        const f = karte.__pebsWgFrage;
        if (!f || !f.tippt || Date.now() - f.tippt > 300000) return;
        const feld = w.querySelector(`[data-pebs-wg-unten="${f.k}"] textarea`);
        if (!feld || w.activeElement === feld || (w.activeElement && w.activeElement !== feld)) return;
        const pos = Math.min(typeof f.pos === "number" ? f.pos : feld.value.length, feld.value.length);
        try {
          feld.focus({ preventScroll: true }); // löst „focusin“ aus und würde die Stelle überschreiben – daher vorher gemerkt
          feld.setSelectionRange(pos, pos);
          f.pos = pos;
        } catch (x) {
          /* Feld nicht auswählbar */
        }
      });
      w.__pebsWgBeobachter.observe(w, { childList: true, subtree: true });
    }
  }

  // Merkt, dass im Frage-Feld getippt wird, und wo die Schreibmarke steht
  static schreibmarke(karte, el) {
    if (!el || !el.dataset || el.dataset.pebsWgFeld !== "text") return;
    const f = karte.__pebsWgFrage;
    if (!f) return;
    f.tippt = Date.now();
    if (typeof el.selectionStart === "number") f.pos = el.selectionStart;
  }

  static async klick(karte, el) {
    const art = el.dataset.pebsWg;
    if (art === "oeffnen") {
      PebsWeitergeben.navigieren(el.getAttribute("href"));
      return;
    }
    if (el.disabled) return;
    const k = el.dataset.pebsWgK;
    const e = karte.__pebsWg && karte.__pebsWg.get(k);
    if (art === "frage-weg") {
      await PebsWeitergeben.frageWeg(karte, el);
      return;
    }
    if (art === "erledigt-zurueck") {
      await PebsWeitergeben.erledigtZurueck(karte, el);
      return;
    }
    if (!e) return;
    if (e.dom) {
      e.text = PebsWeitergeben.bereichText(el, e);
      if (e.text.startsWith(`${e.titel}\n`)) e.text = e.text.slice(e.titel.length + 1);
    }
    if (art === "kopieren") {
      const ok = await PebsWeitergeben.kopieren(PebsWeitergeben.kopierText(e));
      PebsWeitergeben.meldung(karte, el, ok ? "Kopiert" : "Kopieren ging nicht", ok);
    } else if (art === "teilen") {
      await PebsWeitergeben.teilen(karte, el, e);
    } else if (art === "aufgabe") {
      await PebsWeitergeben.alsAufgabe(karte, el, e, k);
    } else if (art === "fragen") {
      PebsWeitergeben.fragenFormular(karte, k);
    } else if (art === "antworten") {
      PebsWeitergeben.fragenFormular(karte, k, el.dataset.pebsWgQ || "");
    } else if (art === "fragen-zu") {
      karte.__pebsWgFrage = null;
      PebsWeitergeben.aktualisieren(karte, k);
    } else if (art === "senden") {
      await PebsWeitergeben.fragenSenden(karte, el, e, k);
    }
  }

  // Sichtbarer Text des Bereichs um die Leiste (ohne Knöpfe, Felder, Symbole und Erklärungen)
  static bereichText(el, e) {
    const leiste = el && el.closest ? el.closest("[data-pebs-wg-leiste]") : null;
    if (!leiste) return e.text || "";
    const wurzel = (typeof e.dom === "string" && leiste.closest(e.dom)) || leiste.parentElement;
    return PebsWeitergeben.domText(wurzel);
  }

  static domText(wurzel) {
    if (!wurzel) return "";
    const BLOCK = /^(DIV|P|LI|TR|H[1-6]|SECTION|TABLE|THEAD|TBODY|UL|OL|DL|DT|DD|DETAILS|SUMMARY|FIGURE|ARTICLE|HEADER|FOOTER|BLOCKQUOTE|PRE|HA-CARD)$/;
    const WEG = /^(BUTTON|SELECT|OPTION|INPUT|TEXTAREA|SCRIPT|STYLE|SVG|HA-ICON|DATALIST|TEMPLATE|CANVAS|IMG)$/;
    // Anzeigeart laut Stil: Ausgeblendetes fällt weg; Kästchen in der Zeile (Chips, Marken) bekommen Abstand
    const anzeige = (n) => {
      try {
        return typeof getComputedStyle === "function" && n.isConnected ? getComputedStyle(n).display || "" : "";
      } catch (_) {
        return "";
      }
    };
    let aus = "";
    const gehe = (n) => {
      if (n.nodeType === 3) {
        aus += n.nodeValue.replace(/\s+/g, " ");
        return;
      }
      if (n.nodeType !== 1) return;
      const t = String(n.tagName).toUpperCase();
      const kl = n.classList;
      if (WEG.test(t) || (kl && (kl.contains("pebs-wg") || kl.contains("pebs-hilfe") || kl.contains("pebs-mk-zettel")))) return;
      if (t === "BR") {
        aus += "\n";
        return;
      }
      const d = n === wurzel ? "" : anzeige(n);
      if (d === "none") return;
      const block = BLOCK.test(t);
      const kaestchen = !block && d !== "" && d !== "inline" && d !== "contents" && !/^table-/.test(d);
      if (block) aus += "\n";
      else if (kaestchen) aus += " ";
      if (t === "DETAILS" && !n.open) {
        const kopf = [...n.children].find((c) => String(c.tagName).toUpperCase() === "SUMMARY");
        if (kopf) gehe(kopf);
        aus += "\n";
        return;
      }
      n.childNodes.forEach(gehe);
      if (t === "TH") aus += ": ";
      else if (t === "TD") aus += "  ";
      if (block) aus += "\n";
      else if (kaestchen) aus += " ";
    };
    gehe(wurzel);
    return aus.split("\n").map((z) => z.replace(/[ \t]+/g, " ").trim()).filter(Boolean).join("\n");
  }

  static kopierText(e) {
    if (e.kopieren !== undefined && e.kopieren !== null) return String(e.kopieren);
    return [e.titel, e.text].map((x) => String(x || "").trim()).filter(Boolean).join("\n\n");
  }

  static teilText(e) {
    const teile = [e.titel, e.text].map((x) => String(x || "").trim()).filter(Boolean);
    if (e.quelle) teile.push(`– aus ${e.quelle} (Home Assistant)`);
    return teile.join("\n\n");
  }

  static kuerzen(t, n) {
    const x = String(t || "").trim();
    return x.length <= n ? x : `${x.slice(0, n - 1).trimEnd()}…`;
  }

  // Zwischenablage – ohne HTTPS (lokale Adresse, VPN) gibt es navigator.clipboard nicht, dann über ein Textfeld
  static async kopieren(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch (x) {
      /* weiter mit dem alten Weg */
    }
    const feld = document.createElement("textarea");
    feld.value = text;
    feld.setAttribute("readonly", "");
    feld.style.cssText = "position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;";
    document.body.appendChild(feld);
    feld.select();
    try {
      feld.setSelectionRange(0, text.length);
    } catch (x) {
      /* nicht überall nötig */
    }
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (x) {
      ok = false;
    }
    feld.remove();
    return ok;
  }

  // Android-App von Home Assistant (WebView mit der Schnittstelle „externalApp“)
  static androidApp() {
    const ua = (typeof navigator !== "undefined" && navigator.userAgent) || "";
    return !!window.externalApp || (/Android/i.test(ua) && /Home ?Assistant\//i.test(ua));
  }

  // Die WebView der Android-App kennt navigator.share nicht – dort öffnet ein intent:-Link die Auswahl „Teilen mit …“
  static async teilen(karte, el, e) {
    const titel = e.betreff || e.titel || "";
    const text = PebsWeitergeben.teilText(e);
    if (PebsWeitergeben.androidApp()) {
      const k = encodeURIComponent;
      window.location.href = `intent:#Intent;action=android.intent.action.SEND;type=text/plain;S.android.intent.extra.SUBJECT=${k(titel)};S.android.intent.extra.TEXT=${k(text)};end`;
      return;
    }
    if (navigator.share) {
      try {
        await navigator.share({ title: titel, text });
        return;
      } catch (err) {
        if (err && err.name === "AbortError") return; // Auswahl geschlossen
      }
    }
    const ok = await PebsWeitergeben.kopieren(text);
    PebsWeitergeben.meldung(karte, el, ok ? "Kopiert – in der App einfügen" : "Teilen geht hier nicht", ok);
  }

  static aufgabenDa(karte) {
    const h = karte && karte._hass;
    return !!((h && h.services && h.services.familienaufgaben)
      || (typeof customElements !== "undefined" && customElements.get(PebsWeitergeben.FA_KARTE)));
  }

  // Sprunglink zur Aufgabe auf der Seite mit der Karte von peBs Familienaufgaben (Option „Link“ der Integration)
  static faLink(hass, id) {
    const st = (hass && hass.states) || {};
    let s = st["sensor.familienaufgaben"];
    if (!s) {
      const n = Object.keys(st).find((x) => x.startsWith("sensor.familienaufgaben") && "in_planung" in ((st[x] && st[x].attributes) || {}));
      s = n ? st[n] : null;
    }
    const basis = (s && s.attributes && s.attributes.link) || "/familienaufgaben";
    return `${basis}${basis.includes("?") ? "&" : "?"}aufgabe=${encodeURIComponent(id)}`;
  }

  // Formular von peBs Familienaufgaben vorausgefüllt über dieser Seite (ab Familienaufgaben 1.10.0); ältere Fassungen
  // legen nach Rückfrage direkt an. Abbrechen, Schließen oder die Zurück-Taste legen nichts an.
  static async alsAufgabe(karte, el, e, k) {
    const hass = karte._hass;
    const vorlage = {
      titel: PebsWeitergeben.kuerzen(String(e.aufgabe || e.titel || e.text || "").replace(/\s+/g, " "), 120),
      notiz: PebsWeitergeben.kuerzen(e.notiz || PebsWeitergeben.teilText(e), 5000),
      tags: Array.isArray(e.tags) ? e.tags : e.tags ? [e.tags] : [],
      quelle: e.quelle || "",
      verweis: k,
    };
    const tag = (x) => (/^\d{4}-\d{2}-\d{2}$/.test(String(x || "")) ? String(x) : "");
    if (tag(e.frist)) vorlage.frist = tag(e.frist);
    if (tag(e.geplant)) vorlage.geplant = tag(e.geplant);
    const K = typeof customElements !== "undefined" ? customElements.get(PebsWeitergeben.FA_KARTE) : null;
    let r = null;
    el.disabled = true;
    try {
      if (K && typeof K.neueAufgabe === "function") {
        r = await K.neueAufgabe(hass, vorlage); // null = abgebrochen
      } else if (hass && hass.services && hass.services.familienaufgaben && hass.services.familienaufgaben.speichern) {
        // eslint-disable-next-line no-alert
        if (!confirm(`Aufgabe „${vorlage.titel}“ in peBs Familienaufgaben anlegen?`)) return;
        const aufgabe = { titel: vorlage.titel, notiz: vorlage.notiz, tags: vorlage.tags, verweis: k };
        if (vorlage.frist && vorlage.frist >= PebsWeitergeben.heute()) aufgabe.frist = vorlage.frist;
        if (vorlage.geplant && vorlage.geplant >= PebsWeitergeben.heute()) aufgabe.geplant = vorlage.geplant;
        const w = await hass.callWS({ type: "call_service", domain: "familienaufgaben", service: "speichern", service_data: { aufgabe }, return_response: true });
        const a = (w && w.response) || {};
        if (!a.ok || !a.aufgabe) throw new Error(a.fehler || "Speichern ging nicht.");
        r = { id: a.aufgabe.id, titel: a.aufgabe.titel };
        PebsWeitergeben.meldung(karte, el, "Aufgabe angelegt", true);
      } else {
        PebsWeitergeben.meldung(karte, el, "peBs Familienaufgaben fehlt", false);
      }
    } catch (err) {
      PebsWeitergeben.meldung(karte, el, `Ging nicht: ${(err && err.message) || err}`, false);
    } finally {
      el.disabled = false;
    }
    if (r && r.id) {
      const mitVerweis = !!(hass && hass.services && hass.services.familienaufgaben && hass.services.familienaufgaben.verweise);
      PebsWeitergeben.merken(k, { id: r.id, titel: r.titel || vorlage.titel, link: r.link || PebsWeitergeben.faLink(hass, r.id), verweis: mitVerweis });
      PebsWeitergeben.aktualisieren(karte, k);
      PebsWeitergeben.verweiseLaden(karte, true);
    }
  }

  static heute() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  // Angelegte Aufgaben aus peBs Familienaufgaben (ab 1.13.0): Verweis → { id, titel, status, link } – für alle Karten
  // der Seite zusammen, höchstens einmal je Minute (sofort = nach dem Anlegen); ohne den Dienst bleibt es beim Gerät
  static async verweiseLaden(karte, sofort = false) {
    const hass = karte && karte._hass;
    if (!hass || !hass.services || !hass.services.familienaufgaben || !hass.services.familienaufgaben.verweise) return;
    if (typeof hass.callWS !== "function") return;
    const s = PebsWeitergeben.server || (PebsWeitergeben.server = { zeit: 0, laeuft: null, liste: null });
    if (s.laeuft) {
      if (!sofort) return;
      await s.laeuft;
    }
    if (!sofort && Date.now() - s.zeit < 60000) return;
    const start = Date.now();
    s.zeit = start;
    s.laeuft = (async () => {
      try {
        const w = await hass.callWS({ type: "call_service", domain: "familienaufgaben", service: "verweise", service_data: {}, return_response: true });
        const v = w && w.response && w.response.verweise;
        if (v && typeof v === "object") {
          s.liste = v;
          s.stand = start;
        }
      } catch (x) {
        /* ohne Liste: nur, was dieses Gerät sich gemerkt hat */
      }
    })();
    await s.laeuft;
    s.laeuft = null;
    for (const kk of [...(PebsWeitergeben.karten || [])]) {
      if (!kk.isConnected) PebsWeitergeben.karten.delete(kk);
      else if (kk.shadowRoot && typeof kk.shadowRoot.querySelectorAll === "function") {
        kk.shadowRoot.querySelectorAll("[data-pebs-wg-unten]").forEach((u) => PebsWeitergeben.angelegtZeigen(kk, u.dataset.pebsWgUnten));
      }
    }
  }

  // Aufgabe zu einem Eintrag: aus peBs Familienaufgaben (jedes Gerät), sonst was sich dieses Gerät gemerkt hat
  static angelegt(k) {
    const liste = PebsWeitergeben.server && PebsWeitergeben.server.liste;
    const a = liste && liste[k];
    if (a && a.id) return { id: a.id, titel: a.titel, link: a.link, erledigt: a.status === "erledigt" };
    const g = PebsWeitergeben.gemerkt()[k] || null;
    // mit Verweis angelegt, laut der Liste (geholt nach dem Anlegen) aber nicht mehr da: inzwischen gelöscht
    if (g && (g.verweis || g.server) && liste && (PebsWeitergeben.server.stand || 0) > (g.zeit || 0)) return null;
    return g;
  }

  static angelegtHtml(k) {
    const a = PebsWeitergeben.angelegt(k);
    if (!a || !a.link) return "";
    const esc = PebsWeitergeben.esc;
    return `<span class="pebs-wg-angelegt"><ha-icon icon="mdi:clipboard-check-outline"></ha-icon><span>Als Aufgabe angelegt: <a href="${esc(a.link)}" data-pebs-wg="oeffnen" title="In peBs Familienaufgaben öffnen">${esc(a.titel || "öffnen")}</a>${a.erledigt ? " · erledigt" : ""}</span></span>`;
  }

  // Nur den Hinweis „Als Aufgabe angelegt“ unter einer Leiste erneuern (das Frage-Feld bleibt, wie es ist)
  static angelegtZeigen(karte, k) {
    const w = karte.shadowRoot;
    if (!w || typeof w.querySelectorAll !== "function") return;
    const neu = PebsWeitergeben.angelegtHtml(k);
    w.querySelectorAll(`[data-pebs-wg-unten="${k}"]`).forEach((u) => {
      const alt = u.querySelector(".pebs-wg-angelegt");
      if ((alt ? alt.outerHTML : "") === neu) return;
      if (alt) alt.remove();
      if (neu) u.insertAdjacentHTML("afterbegin", neu);
    });
  }

  // Angelegte Aufgaben je Eintrag auf diesem Gerät (Browser bzw. App) – peBs Familienaufgaben gleicht den Speicher ab,
  // daher nach 20 Sekunden neu lesen
  static gemerkt() {
    if (!PebsWeitergeben.liste || Date.now() - (PebsWeitergeben.listeZeit || 0) > 20000) {
      PebsWeitergeben.listeZeit = Date.now();
      let d = {};
      try {
        d = JSON.parse(window.localStorage.getItem(PebsWeitergeben.SPEICHER) || "{}") || {};
      } catch (x) {
        d = {};
      }
      PebsWeitergeben.liste = d && typeof d === "object" ? d : {};
    }
    return PebsWeitergeben.liste;
  }

  static merken(k, a) {
    PebsWeitergeben.liste = null; // andere Karten haben vielleicht inzwischen etwas gemerkt
    const d = PebsWeitergeben.gemerkt();
    d[k] = { ...a, zeit: Date.now() };
    const alle = Object.entries(d);
    if (alle.length > 300) alle.sort((x, y) => (x[1].zeit || 0) - (y[1].zeit || 0)).slice(0, alle.length - 300).forEach(([n]) => delete d[n]);
    try {
      window.localStorage.setItem(PebsWeitergeben.SPEICHER, JSON.stringify(d));
    } catch (x) {
      /* ohne Speicher nur bis zum Neuladen */
    }
  }

  // Unter den Knöpfen: angelegte Aufgabe, Hinweis nach dem Senden, Frage-Feld, Fragen mit Antworten
  static untenHtml(karte, k, e) {
    const esc = PebsWeitergeben.esc;
    let html = PebsWeitergeben.angelegtHtml(k);
    if (!e || e.fragen === false) return html;
    const h = PebsWeitergeben.hinweise.get(k);
    if (h && Date.now() - h.zeit < 120000) html += `<div class="pebs-wg-klein">${esc(h.text)}</div>`;
    const f = karte.__pebsWgFrage;
    if (f && f.k === k && !f.auf) html += PebsWeitergeben.formularHtml(f, k, e); // „Antworten“: unter der Antwort
    return html + PebsWeitergeben.fragenHtml(karte, k, e);
  }

  // Nach einer Änderung nur die Teile unter den Knöpfen neu zeichnen (die Karte selbst bleibt, wie sie ist)
  static aktualisieren(karte, k) {
    const w = karte.shadowRoot;
    if (!w || typeof w.querySelectorAll !== "function") return;
    const e = karte.__pebsWg && karte.__pebsWg.get(k);
    w.querySelectorAll(`[data-pebs-wg-unten="${k}"]`).forEach((u) => {
      u.innerHTML = PebsWeitergeben.untenHtml(karte, k, e);
    });
  }

  // ---- Claude fragen (über den peBs Assistenten)

  static fragenDa(karte, e) {
    if (!e || e.fragen === false || !e.quelle) return false;
    const h = karte && karte._hass;
    if (!(h && h.services && h.services.pebs_assistent && h.services.pebs_assistent.frage)) return false;
    const c = PebsWeitergeben.fragenCache.get(e.quelle);
    return !(c && c.darf === false);
  }

  static fragenLaden(karte, herkunft, jetzt = false) {
    const hass = karte && karte._hass;
    if (!hass || typeof hass.callWS !== "function") return Promise.resolve();
    let c = PebsWeitergeben.fragenCache.get(herkunft);
    if (!c) {
      c = { zeit: 0, liste: [], darf: true, laedt: null, karten: new Set() };
      PebsWeitergeben.fragenCache.set(herkunft, c);
    }
    c.karten.add(karte);
    if (c.laedt) return c.laedt;
    if (!jetzt && Date.now() - c.zeit < 120000) return Promise.resolve();
    c.laedt = hass.callWS({ type: "pebs_assistent/fragen", herkunft }).then((r) => {
      c.liste = (r && r.fragen) || [];
      c.sofort = !!(r && r.sofort);
      c.naechster = (r && r.naechster_lauf) || "";
      c.darf = true;
    }).catch((err) => {
      if (err && (err.code === "unauthorized" || /unauthori/i.test(String(err.message || err.code || "")))) c.darf = false;
    }).finally(() => {
      c.zeit = Date.now();
      c.laedt = null;
      [...c.karten].forEach((kt) => {
        if (kt.isConnected === false) {
          c.karten.delete(kt);
          return;
        }
        (kt.__pebsWg ? [...kt.__pebsWg.entries()] : []).forEach(([k, e]) => {
          if (e.quelle === herkunft) PebsWeitergeben.aktualisieren(kt, k);
        });
      });
      // Offene Fragen: in einer Minute wieder nachsehen
      clearTimeout(c.uhr);
      if (c.karten.size && c.liste.some((f) => (f.auftraege || []).some((x) => PebsWeitergeben.OFFEN.includes(x.status)))) {
        c.uhr = setTimeout(() => {
          const kt = [...c.karten].find((x) => x.isConnected !== false);
          if (kt) PebsWeitergeben.fragenLaden(kt, herkunft, true);
        }, 60000);
      }
    });
    return c.laedt;
  }

  // auf = Kennung der Antwort von Claude, auf die man antwortet („Antworten“) – das Feld steht dann unter ihr
  static fragenFormular(karte, k, auf = "") {
    const alt = karte.__pebsWgFrage;
    karte.__pebsWgFrage = alt && alt.k === k && (alt.auf || "") === auf ? null : { k, text: "", wann: "sofort", auf };
    if (alt && alt.k !== k) PebsWeitergeben.aktualisieren(karte, alt.k);
    PebsWeitergeben.aktualisieren(karte, k);
    if (karte.__pebsWgFrage) {
      const feld = karte.shadowRoot && karte.shadowRoot.querySelector(`[data-pebs-wg-unten="${k}"] textarea`);
      if (feld) feld.focus();
    }
  }

  static formularHtml(f, k, e) {
    const esc = PebsWeitergeben.esc;
    const c = PebsWeitergeben.fragenCache.get(e.quelle) || {};
    const optionen = [["sofort", c.sofort === false ? "Sofort (ohne Token: beim nächsten Lauf)" : "Sofort"], ["stunden:1", "In 1 Stunde"],
      ["stunden:3", "In 3 Stunden"], ["morgen", "Morgen früh"], ["lauf", "Mit dem nächsten Lauf"]];
    const platz = f.auf ? "Deine Antwort – z. B. „Passt so, ist für mich in Ordnung“"
      : "Frage an Claude zu diesem Eintrag – z. B. „Was ist das?“ oder „Was soll ich tun?“";
    const abhaken = e.erledigen ? " Schreibst du, dass die Sache für dich erledigt oder in Ordnung ist, hakt Claude den Eintrag selbst ab – mit „Rückgängig“ darunter." : "";
    return `<div class="pebs-wg-form${f.auf ? " pebs-wg-antwort" : ""}"><textarea data-pebs-wg-feld="text" rows="2" placeholder="${esc(platz)}">${esc(f.text || "")}</textarea>`
      + `<div class="pebs-wg-zeile"><select data-pebs-wg-feld="wann">${optionen.map(([w, t]) => `<option value="${w}"${w === f.wann ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`
      + `<button type="button" class="pebs-wg-knopf" data-pebs-wg="senden" data-pebs-wg-k="${k}"><ha-icon icon="mdi:send"></ha-icon><span>Senden</span></button>`
      + `<button type="button" class="pebs-wg-knopf pebs-wg-leise" data-pebs-wg="fragen-zu" data-pebs-wg-k="${k}"><span>Abbrechen</span></button></div>`
      + `<div class="pebs-wg-klein">${f.auf ? "Claude sieht dazu seine Antwort darüber und den Text dieses Eintrags." : "Claude bekommt dazu den Text dieses Eintrags (wie bei „Kopieren“) und kann in peBs Kontoauszüge und Paperless nachsehen – nur lesend."}${abhaken} Beantwortet wird über die Claude-Aufgabe des peBs Assistenten.</div></div>`;
  }

  static async fragenSenden(karte, el, e, k) {
    const f = karte.__pebsWgFrage || {};
    const feld = karte.shadowRoot && karte.shadowRoot.querySelector(`[data-pebs-wg-unten="${k}"] textarea`);
    const text = String((feld && feld.value) || f.text || "").trim();
    if (!text) {
      PebsWeitergeben.meldung(karte, el, "Bitte eine Frage eingeben", false);
      return;
    }
    const [wann, stunden] = String(f.wann || "sofort").split(":");
    if (e.dom) e.text = PebsWeitergeben.bereichText(el, e);
    el.disabled = true;
    try {
      const r = await karte._hass.callWS({
        type: "call_service", domain: "pebs_assistent", service: "frage", return_response: true,
        service_data: {
          herkunft: e.quelle, schluessel: k, titel: PebsWeitergeben.kuerzen(e.titel || "", 160),
          kontext: PebsWeitergeben.kuerzen([e.titel, e.text].filter(Boolean).join("\n\n"), 4000), text, wann,
          ...(stunden ? { stunden: Number(stunden) } : {}), pfad: `${window.location.pathname}${window.location.search}`.slice(0, 300),
          ...(f.auf ? { antwort_auf: f.auf } : {}), ...(e.erledigen ? { erledigen: e.erledigen } : {}),
          ...(PebsWeitergeben.reiterVon(karte) ? { reiter: PebsWeitergeben.reiterVon(karte) } : {}),
        },
      });
      const a = (r && r.response) || {};
      if (!a.ok) throw new Error(a.fehler || "Senden ging nicht.");
      karte.__pebsWgFrage = null;
      PebsWeitergeben.hinweise.set(k, { text: a.hinweis || "Gesendet.", zeit: Date.now() });
      PebsWeitergeben.aktualisieren(karte, k);
      await PebsWeitergeben.fragenLaden(karte, e.quelle, true);
    } catch (err) {
      PebsWeitergeben.meldung(karte, el, `Ging nicht: ${(err && err.message) || err}`, false);
    } finally {
      el.disabled = false;
    }
  }

  // ---- Fragen an Claude zählen (orange Zahl am Eintrag, am Bereich und am Reiter)

  static reiterVon(karte) {
    try {
      const r = karte && typeof karte.pebsReiter === "function" ? karte.pebsReiter() : "";
      const t = String(r || "").trim();
      return /^[^\s<>"'`\\/?#&]{1,40}$/.test(t) ? t : "";
    } catch (x) {
      return "";
    }
  }

  static claudeWerte(karte) {
    const h = karte && karte._hass;
    const st = h && h.states && h.states[PebsWeitergeben.CLAUDE_SENSOR];
    return (st && st.attributes) || {};
  }

  static claudeOffen(karte, ...eintraege) {
    const s = PebsWeitergeben.claudeWerte(karte).claude_schluessel;
    if (!s || typeof s !== "object") return 0;
    return eintraege.flat(4).filter(Boolean).reduce((n, e) => {
      const k = typeof e === "string" ? e : PebsWeitergeben.schluessel(e);
      return n + (Number(s[k]) || 0);
    }, 0);
  }

  static claudeAnzahl(karte, quelle, ...ids) {
    return PebsWeitergeben.claudeOffen(karte, ids.flat(4).filter((id) => id !== undefined && id !== null && id !== "").map((id) => ({ id: String(id), quelle })));
  }

  static claudeJeReiter(karte, quelle, reiter = [], rest = reiter[0]) {
    const r = PebsWeitergeben.claudeWerte(karte).claude_reiter;
    const q = r && typeof r === "object" && r[quelle] && typeof r[quelle] === "object" ? r[quelle] : {};
    const aus = {};
    reiter.forEach((x) => { aus[x] = 0; });
    Object.entries(q).forEach(([x, n]) => {
      const ziel = Object.prototype.hasOwnProperty.call(aus, x) ? x : rest;
      if (ziel !== undefined) aus[ziel] = (aus[ziel] || 0) + (Number(n) || 0);
    });
    return aus;
  }

  static claudeReiter(karte, quelle, reiter) {
    const r = PebsWeitergeben.claudeWerte(karte).claude_reiter;
    const q = r && typeof r === "object" ? r[quelle] : null;
    if (!q || typeof q !== "object") return 0;
    if (reiter === undefined || reiter === null) return Object.values(q).reduce((n, x) => n + (Number(x) || 0), 0);
    return Number(q[String(reiter)]) || 0;
  }

  static claudeZahl(karte, n, opt = {}) {
    const z = Number(n) || 0;
    if (z <= 0) return "";
    if (karte) PebsWeitergeben.binden(karte);
    const titel = opt.titel || `${z === 1 ? "1 Frage" : `${z} Fragen`} an Claude – offen oder die Antwort noch nicht gesehen`;
    return `<span class="pebs-claude-zahl" title="${PebsWeitergeben.esc(titel)}"><ha-icon icon="mdi:chat-question-outline"></ha-icon>${z > 99 ? "99+" : z}</span>`;
  }

  static claudeNeu(karte, hass) {
    const st = hass && hass.states && hass.states[PebsWeitergeben.CLAUDE_SENSOR];
    if (!karte || karte.__pebsClaudeObj === st) return false;
    karte.__pebsClaudeObj = st;
    const a = (st && st.attributes) || {};
    const stand = JSON.stringify([a.claude_schluessel || null, a.claude_reiter || null]);
    const erst = karte.__pebsClaudeStand === undefined;
    if (karte.__pebsClaudeStand === stand) return false;
    karte.__pebsClaudeStand = stand;
    return !erst;
  }

  static zeitText(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    const heute = new Date();
    const uhr = d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
    if (d.toDateString() === heute.toDateString()) return `heute ${uhr}`;
    const morgen = new Date(heute.getTime() + 86400000);
    if (d.toDateString() === morgen.toDateString()) return `morgen ${uhr}`;
    return `${d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" })} ${uhr}`;
  }

  static fragenHtml(karte, k, e) {
    const c = PebsWeitergeben.fragenCache.get(e.quelle);
    const f = c && (c.liste || []).find((x) => x.schluessel === k);
    if (!f || !(f.auftraege || []).length) return "";
    const esc = PebsWeitergeben.esc;
    const zt = PebsWeitergeben.zeitText;
    const lauf = `beim nächsten Lauf${c.naechster ? ` (${zt(c.naechster)})` : ""}`;
    const liste = f.auftraege.slice(-5);
    const offenesFeld = karte.__pebsWgFrage && karte.__pebsWgFrage.k === k ? karte.__pebsWgFrage : null;
    return liste.map((x, i) => {
      const stand = {
        geplant: `geplant für ${zt(x.faellig)}`,
        faellig: x.wann === "lauf" || !c.sofort ? `kommt ${lauf} dran` : "Claude wird gestartet …",
        laeuft: `Claude arbeitet daran${x.gestartet ? ` (seit ${zt(x.gestartet)})` : ""}`,
        beantwortet: `beantwortet ${zt(x.beantwortet)}`,
        abgebrochen: "abgebrochen",
        fehler: x.fehler || "nicht beantwortet",
      }[x.status] || x.status;
      const neu = x.status === "beantwortet" && (!x.gelesen || PebsWeitergeben.neuGezeigt.has(x.id));
      if (x.status === "beantwortet" && !x.gelesen && !PebsWeitergeben.neuGezeigt.has(x.id)) {
        PebsWeitergeben.neuGezeigt.add(x.id);
        karte._hass.callWS({ type: "call_service", domain: "pebs_assistent", service: "auftrag", service_data: { aktion: "gelesen", auftrag: x.id } }).catch(() => {});
      }
      const offen = PebsWeitergeben.OFFEN.includes(x.status);
      let html = `<div class="pebs-wg-auftrag${neu ? " pebs-wg-neu" : ""}"><div class="pebs-wg-q"><ha-icon icon="mdi:account-question-outline"></ha-icon><div><div class="pebs-wg-text">${esc(x.text)}</div><div class="pebs-wg-klein">${esc(stand)}${neu ? " · <b>neu</b>" : ""}</div></div></div>`;
      if (x.antwort) {
        const quellen = (x.quellen || []).map((q) => q.titel || (q.paperless_id ? `Paperless #${q.paperless_id}` : "")).filter(Boolean);
        const wg = PebsWeitergeben.knoepfe(karte, {
          id: `antwort:${x.id}`, titel: `Antwort von Claude: ${e.titel || ""}`, fragen: false, quelle: e.quelle, tags: e.tags,
          aufgabe: `${e.titel || ""}: ${String(x.text || "").split("\n")[0]}`, kopieren: x.antwort,
          text: [`Frage (${zt(x.erstellt)}):\n${x.text}`, `Antwort von Claude (${zt(x.beantwortet)}):\n${x.antwort}`, x.erledigt && x.erledigt.ok && !x.erledigt.zurueck ? `Von Claude abgehakt: ${x.erledigt.text}` : "", quellen.length ? `Quellen:\n${quellen.map((q) => `• ${q}`).join("\n")}` : "", `Zum Eintrag:\n${e.text || ""}`].filter(Boolean).join("\n\n"),
        }, { kompakt: true });
        html += `<div class="pebs-wg-a"><ha-icon icon="mdi:robot-outline"></ha-icon><div><div class="pebs-wg-text">${esc(x.antwort)}</div>${quellen.length ? `<div class="pebs-wg-klein">Quellen: ${esc(quellen.join(" · "))}</div>` : ""}${PebsWeitergeben.erledigtHtml(k, x)}${wg}</div></div>`;
      }
      // „Antworten“ nur unter der letzten Antwort – das Feld öffnet sich direkt darunter
      const antworten = i === liste.length - 1 && x.status === "beantwortet" ? `<button type="button" class="pebs-wg-knopf" data-pebs-wg="antworten" data-pebs-wg-k="${k}" data-pebs-wg-q="${esc(x.id)}" title="Claude auf diese Antwort antworten – direkt hier"><ha-icon icon="mdi:reply-outline"></ha-icon><span>Antworten</span></button>` : "";
      html += `<div class="pebs-wg-zeile">${antworten}<button type="button" class="pebs-wg-knopf pebs-wg-leise" data-pebs-wg="frage-weg" data-pebs-wg-k="${k}" data-pebs-wg-q="${esc(x.id)}" data-pebs-wg-aktion="${offen ? "abbrechen" : "entfernen"}"><span>${offen ? "Abbrechen" : "Entfernen"}</span></button></div>`;
      if (offenesFeld && offenesFeld.auf === x.id) html += PebsWeitergeben.formularHtml(offenesFeld, k, e);
      return `${html}</div>`;
    }).join("");
  }

  static async frageWeg(karte, el) {
    const k = el.dataset.pebsWgK;
    const e = karte.__pebsWg && karte.__pebsWg.get(k);
    el.disabled = true;
    try {
      await karte._hass.callWS({ type: "call_service", domain: "pebs_assistent", service: "auftrag", return_response: true, service_data: { aktion: el.dataset.pebsWgAktion, auftrag: el.dataset.pebsWgQ } });
    } catch (err) {
      PebsWeitergeben.meldung(karte, el, `Ging nicht: ${(err && err.message) || err}`, false);
    }
    if (e) await PebsWeitergeben.fragenLaden(karte, e.quelle, true);
  }

  // Ab Assistent 1.68.0: Claude hat den Eintrag abgehakt (bzw. es ging nicht, bzw. es ist zurückgenommen)
  static erledigtHtml(k, x) {
    const r = x && x.erledigt;
    if (!r || !r.text) return "";
    const esc = PebsWeitergeben.esc;
    const zt = PebsWeitergeben.zeitText;
    if (r.zurueck) return `<div class="pebs-wg-erl pebs-wg-erl-zurueck"><ha-icon icon="mdi:undo-variant"></ha-icon><span>${esc(r.zurueck_text || "Abhaken zurückgenommen")} · ${esc(zt(r.zurueck))}</span></div>`;
    if (!r.ok) return `<div class="pebs-wg-erl pebs-wg-erl-fehler"><ha-icon icon="mdi:alert-circle-outline"></ha-icon><span>Nicht abgehakt: ${esc(r.text)}</span></div>`;
    return `<div class="pebs-wg-erl"><ha-icon icon="mdi:check-circle-outline"></ha-icon><span>${esc(String(r.text).replace(/\.\s*$/, ""))} – von Claude${r.zeit ? `, ${esc(zt(r.zeit))}` : ""}</span>`
      + `<button type="button" class="pebs-wg-knopf pebs-wg-leise" data-pebs-wg="erledigt-zurueck" data-pebs-wg-k="${k}" data-pebs-wg-q="${esc(x.id)}" title="Den Eintrag wieder öffnen"><ha-icon icon="mdi:undo-variant"></ha-icon><span>Rückgängig</span></button></div>`;
  }

  static async erledigtZurueck(karte, el) {
    const k = el.dataset.pebsWgK;
    const e = karte.__pebsWg && karte.__pebsWg.get(k);
    el.disabled = true;
    try {
      const r = await karte._hass.callWS({ type: "call_service", domain: "pebs_assistent", service: "auftrag", return_response: true, service_data: { aktion: "erledigt_zurueck", auftrag: el.dataset.pebsWgQ } });
      const a = (r && r.response) || {};
      if (!a.ok) throw new Error(a.fehler || "Zurücknehmen ging nicht.");
      PebsWeitergeben.hinweise.set(k, { text: a.text || "Zurückgenommen.", zeit: Date.now() });
    } catch (err) {
      PebsWeitergeben.meldung(karte, el, `Ging nicht: ${(err && err.message) || err}`, false);
    } finally {
      el.disabled = false;
    }
    if (e) await PebsWeitergeben.fragenLaden(karte, e.quelle, true);
  }

  // Kurze Rückmeldung am Knopf (ist er inzwischen neu gezeichnet, am neuen)
  static meldung(karte, el, text, ok = true) {
    const w = karte.shadowRoot;
    if (el && !el.isConnected && w && typeof w.querySelector === "function") {
      el = w.querySelector(`[data-pebs-wg="${el.dataset.pebsWg}"][data-pebs-wg-k="${el.dataset.pebsWgK}"]`) || el;
    }
    if (!el || !el.isConnected) return;
    if (el.__pebsWgVorher === undefined) el.__pebsWgVorher = el.innerHTML;
    el.innerHTML = `<ha-icon icon="${ok ? "mdi:check" : "mdi:alert-circle-outline"}"></ha-icon><span>${PebsWeitergeben.esc(text)}</span>`;
    el.classList.toggle("pebs-wg-ok", !!ok);
    el.classList.toggle("pebs-wg-fehler", !ok);
    clearTimeout(el.__pebsWgUhr);
    el.__pebsWgUhr = setTimeout(() => {
      el.innerHTML = el.__pebsWgVorher;
      el.__pebsWgVorher = undefined;
      el.classList.remove("pebs-wg-ok", "pebs-wg-fehler");
    }, 2500);
  }

  static navigieren(pfad) {
    if (!pfad) return;
    if (/^https?:/i.test(pfad)) {
      window.open(pfad, "_blank", "noopener");
      return;
    }
    window.history.pushState(null, "", pfad);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  static esc(s) {
    return String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
}
PebsWeitergeben.FA_KARTE = "familienaufgaben-karte";
PebsWeitergeben.SPEICHER = "pebs-weitergeben-aufgaben";
PebsWeitergeben.OFFEN = ["geplant", "faellig", "laeuft"];
PebsWeitergeben.liste = null;
PebsWeitergeben.fragenCache = new Map(); // Herkunft → { zeit, liste, darf, sofort, naechster, laedt, karten, uhr }
PebsWeitergeben.hinweise = new Map(); // Schlüssel → Hinweis nach dem Senden
PebsWeitergeben.neuGezeigt = new Set(); // Antworten, die beim Zeigen neu waren (bleiben bis zum Neuladen markiert)
PebsWeitergeben.CLAUDE_SENSOR = "sensor.pebs_assistent_in_arbeit"; // Zahlen der Fragen an Claude (Assistent ab 1.97.0)
PebsWeitergeben.STIL = `.pebs-claude-zahl { display:inline-flex; align-items:center; justify-content:center; gap:2px; box-sizing:border-box;
    min-width:20px; height:20px; padding:0 6px 0 4px; margin-inline-start:6px; border-radius:10px; font-size:12px; font-weight:600; line-height:1;
    letter-spacing:0; vertical-align:middle; flex:none; white-space:nowrap; background:var(--accent-color, #ff9800); color:var(--text-accent-color, #fff); }
  .pebs-claude-zahl ha-icon { --mdc-icon-size:13px; width:13px; height:13px; display:inline-flex; flex:none; margin:0; color:inherit; }
  .pebs-wg { display:flex; flex-wrap:wrap; align-items:center; gap:6px; margin:8px 0 2px; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf { all:unset; box-sizing:border-box; display:inline-flex; align-items:center; gap:5px; min-height:30px;
    padding:4px 12px; margin:0; border-radius:16px; border:1px solid var(--divider-color, #ddd); font:inherit; font-size:.85rem; line-height:1.2;
    white-space:nowrap; color:var(--primary-color, #03a9f4); background:transparent; cursor:pointer; -webkit-user-select:none; user-select:none; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf ha-icon { --mdc-icon-size:18px; width:18px; height:18px; display:inline-flex; flex:none; margin:0; color:inherit; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf:hover { background:rgba(var(--rgb-primary-color, 3, 169, 244), .08); }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf:focus-visible { outline:2px solid var(--primary-color, #03a9f4); outline-offset:1px; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf[disabled] { opacity:.55; cursor:progress; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf.pebs-wg-ok { color:var(--success-color, #43a047); border-color:currentColor; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf.pebs-wg-fehler { color:var(--error-color, #db4437); border-color:currentColor; white-space:normal; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf.pebs-wg-leise { color:var(--secondary-text-color, #727272); }
  .pebs-wg.pebs-wg-kompakt { margin:6px 0 0; gap:4px; }
  .pebs-wg.pebs-wg-kompakt .pebs-wg-knopf.pebs-wg-knopf { min-height:26px; padding:2px 9px; font-size:.78rem; }
  .pebs-wg.pebs-wg-kompakt .pebs-wg-knopf.pebs-wg-knopf ha-icon { --mdc-icon-size:16px; width:16px; height:16px; }
  .pebs-wg .pebs-wg-unten { flex-basis:100%; min-width:0; display:flex; flex-direction:column; gap:6px; }
  .pebs-wg .pebs-wg-unten:empty { display:none; }
  .pebs-wg .pebs-wg-angelegt { display:flex; align-items:center; gap:6px; font-size:.82rem; color:var(--secondary-text-color, #727272); }
  .pebs-wg .pebs-wg-angelegt ha-icon { --mdc-icon-size:16px; width:16px; height:16px; display:inline-flex; flex:none; margin:0; color:var(--success-color, #43a047); }
  .pebs-wg .pebs-wg-angelegt a { color:var(--primary-color, #03a9f4); cursor:pointer; text-decoration:none; }
  .pebs-wg .pebs-wg-klein { font-size:.78rem; line-height:1.35; color:var(--secondary-text-color, #727272); }
  .pebs-wg .pebs-wg-form { display:flex; flex-direction:column; gap:6px; padding:8px; border:1px solid var(--divider-color, #ddd); border-radius:10px; }
  .pebs-wg .pebs-wg-form textarea { box-sizing:border-box; width:100%; min-height:54px; resize:vertical; margin:0; font:inherit; font-size:.9rem;
    padding:6px 8px; border-radius:8px; border:1px solid var(--divider-color, #ddd); background:var(--card-background-color, #fff); color:var(--primary-text-color, #212121); }
  .pebs-wg .pebs-wg-form select { box-sizing:border-box; max-width:100%; margin:0; font:inherit; font-size:.85rem; padding:4px 6px; border-radius:8px;
    border:1px solid var(--divider-color, #ddd); background:var(--card-background-color, #fff); color:var(--primary-text-color, #212121); }
  .pebs-wg .pebs-wg-zeile { display:flex; flex-wrap:wrap; align-items:center; gap:6px; }
  .pebs-wg .pebs-wg-auftrag { border:1px solid var(--divider-color, #ddd); border-radius:10px; padding:6px 10px; font-size:.88rem; line-height:1.4; }
  .pebs-wg .pebs-wg-auftrag.pebs-wg-neu { border-color:var(--success-color, #43a047); }
  .pebs-wg .pebs-wg-q, .pebs-wg .pebs-wg-a { display:flex; align-items:flex-start; gap:8px; }
  .pebs-wg .pebs-wg-q > div, .pebs-wg .pebs-wg-a > div { min-width:0; flex:1; }
  .pebs-wg .pebs-wg-a { margin-top:6px; padding-top:6px; border-top:1px dashed var(--divider-color, #ddd); }
  .pebs-wg .pebs-wg-q > ha-icon, .pebs-wg .pebs-wg-a > ha-icon { --mdc-icon-size:18px; width:18px; height:18px; display:inline-flex; flex:none; margin:1px 0 0; color:var(--secondary-text-color, #727272); }
  .pebs-wg .pebs-wg-a > ha-icon { color:var(--primary-color, #03a9f4); }
  .pebs-wg .pebs-wg-text { white-space:pre-line; overflow-wrap:anywhere; }
  .pebs-wg .pebs-wg-auftrag .pebs-wg-zeile { margin-top:4px; }
  .pebs-wg .pebs-wg-auftrag .pebs-wg-form.pebs-wg-antwort { margin-top:6px; }
  .pebs-wg .pebs-wg-erl { display:flex; flex-wrap:wrap; align-items:center; gap:6px; margin-top:6px; padding:4px 8px; border-radius:8px;
    font-size:.85rem; line-height:1.35; background:rgba(67, 160, 71, .1); }
  .pebs-wg .pebs-wg-erl > span { flex:1; min-width:160px; overflow-wrap:anywhere; }
  .pebs-wg .pebs-wg-erl > ha-icon { --mdc-icon-size:18px; width:18px; height:18px; display:inline-flex; flex:none; margin:0; color:var(--success-color, #43a047); }
  .pebs-wg .pebs-wg-erl.pebs-wg-erl-fehler { background:rgba(219, 68, 55, .08); }
  .pebs-wg .pebs-wg-erl.pebs-wg-erl-fehler > ha-icon { color:var(--error-color, #db4437); }
  .pebs-wg .pebs-wg-erl.pebs-wg-erl-zurueck { background:transparent; padding-left:0; color:var(--secondary-text-color, #727272); }
  .pebs-wg .pebs-wg-erl.pebs-wg-erl-zurueck > ha-icon { color:inherit; }
  @media print { .pebs-wg { display:none !important; } }`;
// ------------------------------------------------------------------ Ende „Weitergeben“

// ------------------------------------------------------------------ Verbund (gleich in allen peBs-Karten)
// peBs-Verbund: Unter jedem Eintrag (Meldung, Hinweis, Aufgabe, Frage …) steht eingeklappt eine Kurzzeile „Dazu in
// anderen Integrationen: …“ – was die Zentrale im peBs Assistenten (Dienst zusammenhang, ab Assistent 1.69.0) zu
// diesem Eintrag in den anderen peBs-Integrationen findet: dieselbe Sache dort (mit Stand), Buchungen, Bestellungen,
// Dokumente, Mails, Claude-Fragen und Aufgaben. Antippen klappt alles auf, „Öffnen“ springt zum Eintrag. Wurde
// dieselbe Sache woanders erledigt, steht darunter „Erledigt in … am …“. Ohne die Zentrale fehlt die Zeile; findet
// sie nichts, auch.
// Karte: PebsVerbund.html(karte, { herkunft, id, schluessel, bezuege }) gibt die Zeile als HTML zurück – herkunft =
// Domain der Integration, id = Kennung des Eintrags dort, schluessel = Schlüssel aus „Weitergeben“
// (PebsWeitergeben.schluessel, daran hängen Claude-Fragen und Aufgaben), bezuege = Liste „art:wert“ (buchung:…,
// vertrag:…, bestellnr:…, vertragsnr:…, paperless:…, mail:…; Beschreibung in docs/verbund.md im Repo
// peBs-Assistent). Die Kurzzeilen aller gezeigten Einträge holt der Baustein gesammelt mit einem Aufruf kurz nach
// dem Zeichnen (gemerkt PebsVerbund.MERKEN_MS), das Aufgeklappte beim Antippen. Er zeichnet nur seine eigene Zeile
// neu – die Karte muss dafür nichts tun. Klicks fängt er an this.shadowRoot ab (Erfassungsphase).
// Buchungen an Ort und Stelle (ab 02.01.2027, statt Sprung in die Kontoauszüge): PebsVerbund.buchungen(karte, id, filter,
// text) gibt eine Zeile „Buchungen: <text>“ zurück, die beim Antippen die Buchungen aus peBs Kontoauszüge darunter zeigt –
// filter wie im Dienst „buchungen“ (suche, ids, vertraege …). Fehlt peBs Kontoauszüge, fehlt die Zeile.
class PebsVerbund {
  static html(karte, e) {
    if (!karte || !e || !e.herkunft || !e.id || !PebsVerbund.da(karte)) return "";
    const k = PebsVerbund.schluessel(e);
    PebsVerbund.eintraege.set(k, {
      herkunft: String(e.herkunft), id: String(e.id), schluessel: e.schluessel ? String(e.schluessel) : "",
      bezuege: (Array.isArray(e.bezuege) ? e.bezuege : []).map(String).slice(0, 80),
    });
    PebsVerbund.binden(karte);
    PebsVerbund.planen(karte, k);
    return `<div class="pebs-vb" data-pebs-vb="${k}">${PebsVerbund.zeile(k)}</div>`;
  }

  static da(karte) {
    const s = karte && karte._hass && karte._hass.services;
    return !!(s && s.pebs_assistent && s.pebs_assistent.zusammenhang);
  }

  static schluessel(e) {
    const s = `${e.herkunft}|${e.id}`;
    let h = 0x811c9dc5;
    for (let i = 0; i < s.length; i += 1) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return `v${h.toString(36)}`;
  }

  // Kurzzeile (zugeklappt) bzw. alles (aufgeklappt)
  static zeile(k) {
    const esc = PebsVerbund.esc;
    const r = PebsVerbund.cache.get(k);
    if (!r || !r.daten) return "";
    const d = r.daten;
    const erledigt = d.erledigt && d.erledigt.text
      ? `<div class="pebs-vb-erledigt"><ha-icon icon="mdi:check-circle-outline"></ha-icon><span>${esc(d.erledigt.text)}</span></div>` : "";
    if (!d.anzahl) return erledigt;
    const auf = PebsVerbund.offen.has(k);
    const kopf = `<div class="pebs-vb-kopf" data-pebs-vb-auf="${k}"${PebsKlappen.kopf(auf, true)} role="button" tabindex="0" title="${auf ? "Zuklappen" : "Alles zeigen, was die anderen peBs-Integrationen dazu wissen"}">`
      + `<ha-icon icon="mdi:link-variant"></ha-icon><span><b>Dazu in anderen Integrationen:</b> ${esc(d.kurz || `${d.anzahl} Treffer`)}</span></div>`;
    return kopf + erledigt + (auf ? `<div class="pebs-vb-inhalt">${PebsVerbund.voll(k)}</div>${PebsKlappen.fuss(`data-pebs-vb-auf="${k}"`)}` : "");
  }

  // Zeile „Buchungen“, die sich an Ort und Stelle öffnet
  static buchungen(karte, id, filter, text = "") {
    if (!karte?._hass?.services?.pebs_kontoauszuege?.buchungen || !filter) return "";
    const k = `b${PebsVerbund.schluessel({ herkunft: "buchungen", id: `${id}|${JSON.stringify(filter)}` })}`;
    const alt = PebsVerbund.listen.get(k) || {};
    PebsVerbund.listen.set(k, { ...alt, filter, text, zeigen: alt.zeigen || 25 });
    PebsVerbund.binden(karte);
    return `<div class="pebs-vb pebs-vb-b" data-pebs-vb="${k}">${PebsVerbund.buchZeile(k)}</div>`;
  }

  static buchZeile(k) {
    const esc = PebsVerbund.esc;
    const e = PebsVerbund.listen.get(k);
    if (!e) return "";
    const auf = PebsVerbund.offen.has(k);
    const kopf = `<div class="pebs-vb-kopf" data-pebs-vb-auf="${k}"${PebsKlappen.kopf(auf, true)} role="button" tabindex="0" aria-expanded="${auf}"><ha-icon icon="mdi:bank-outline"></ha-icon><span><b>Buchungen:</b> ${esc(e.text || "aus den Kontoauszügen")}</span></div>`;
    if (!auf) return kopf;
    const r = e.r;
    const eur = (v) => `${Number(v || 0).toLocaleString("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} €`;
    const tag = (s) => String(s || "").slice(0, 10).split("-").reverse().join(".");
    const liste = (r && r.buchungen) || [];
    const innen = e.fehler ? `<div class="pebs-vb-klein">${esc(e.fehler)}</div>` : !r ? `<div class="pebs-vb-klein">Buchungen werden geladen …</div>`
      : liste.map((b) => {
        const fund = b.zweck_fund || {};
        return `<div class="pebs-vb-buchung"><div class="pebs-vb-btitel"><b>${esc(b.name_eigen || b.gegenpartei || "Buchung")}</b><b class="${b.betrag < 0 ? "minus" : "plus"}">${eur(b.betrag)}</b></div>`
          + `<div class="pebs-vb-klein">${tag(b.datum)} · ${esc(b.konto || "")} · ${esc(b.kategorie || "")}${b.umbuchung ? " · Umbuchung, zählt nicht mit" : ""}</div>`
          + `<div>${b.betrag > 0 ? "Absender" : "Empfänger"}: <b>${esc(b.empfaenger || b.gegenpartei || "nicht angegeben")}</b></div>`
          + (fund.text ? `<div class="pebs-vb-zweck">${esc(fund.text)}</div>` : "")
          + (b.zweck ? `<div class="${fund.text ? "pebs-vb-klein" : "pebs-vb-zweck"}">${esc(b.zweck)}</div>` : fund.text ? "" : `<div class="minus">Kein Verwendungszweck angegeben</div>`)
          + (b.notiz ? `<div class="pebs-vb-klein">Notiz: ${esc(b.notiz)}</div>` : "") + "</div>";
      }).join("") || `<div class="pebs-vb-klein">Keine passende Buchung in den Kontoauszügen gefunden.</div>`;
    const rest = r ? r.anzahl - liste.length : 0;
    return `${kopf}<div class="pebs-vb-inhalt">${innen}${rest > 0 ? `<div><button type="button" class="pebs-vb-mehr" data-pebs-vb-mehr="${k}" data-pebs-weiter>Weitere ${Math.min(50, rest)} von ${rest} zeigen</button></div>` : ""}</div>${PebsKlappen.fuss(`data-pebs-vb-auf="${k}"`)}`;
  }

  static async buchLaden(karte, k) {
    const e = PebsVerbund.listen.get(k);
    if (!e || !karte?._hass) return;
    try {
      const w = await karte._hass.callWS({ type: "call_service", domain: "pebs_kontoauszuege", service: "buchungen", service_data: { sortierung: "datum_ab", ...e.filter, pro_seite: e.zeigen }, return_response: true });
      PebsVerbund.listen.set(k, { ...PebsVerbund.listen.get(k), r: (w && w.response) || { buchungen: [], anzahl: 0 }, fehler: "" });
    } catch (x) {
      PebsVerbund.listen.set(k, { ...PebsVerbund.listen.get(k), fehler: `Buchungen nicht geladen: ${x.message || x}` });
    }
    PebsVerbund.zeichnen(k);
  }

  // Treffer aus den Kontoauszügen: statt „Öffnen“ die Buchung bzw. die Zahlungen des Vertrags gleich dort
  static buchTreffer(t) {
    const q = new URLSearchParams(String(t.link?.pfad || "").split("?")[1] || "");
    const suche = q.get("pebs_suche"), vertrag = q.get("pebs_vertrag");
    const karte = PebsVerbund.karteZuletzt || [...PebsVerbund.karten][0];
    if ((!suche && !vertrag) || !/kontoausz/i.test(t.domain || "") && !vertrag) return "";
    return PebsVerbund.buchungen(karte, `treffer:${suche || vertrag}`, suche ? { suche } : { vertraege: [vertrag] }, suche ? "diese Buchung ganz" : "alle Zahlungen dieses Vertrags");
  }

  static voll(k) {
    const esc = PebsVerbund.esc;
    const r = PebsVerbund.cache.get(k);
    const v = r && r.voll;
    if (!v) return `<div class="pebs-vb-klein">${r && r.vollFehler ? esc(r.vollFehler) : "Wird geladen …"}</div>`;
    const gruppen = v.gruppen || [];
    if (!gruppen.length) return `<div class="pebs-vb-klein">Nichts mehr gefunden.</div>`;
    return gruppen.map((g) => `<div class="pebs-vb-gruppe"><div class="pebs-vb-gname">${g.icon ? `<ha-icon icon="${esc(g.icon)}"></ha-icon>` : ""}${esc(g.name || g.domain || "")}</div>`
      + (g.treffer || []).map((t) => {
        const stand = t.status_text ? `<span class="pebs-vb-stand${t.status && t.status !== "offen" ? " zu" : ""}">${esc(t.status_text)}</span>` : "";
        const buch = PebsVerbund.buchTreffer({ ...t, domain: g.domain || t.domain || "" });
        const link = !buch && t.link && t.link.pfad ? `<a href="#" data-pebs-vb-link="${esc(t.link.pfad)}" title="Dort öffnen">Öffnen</a>` : "";
        return `<div class="pebs-vb-treffer"><div class="pebs-vb-titel">${esc(t.titel || "")}${stand}${link}</div>${t.text ? `<div class="pebs-vb-text">${esc(t.text)}</div>` : ""}${buch}</div>`;
      }).join("") + "</div>").join("");
  }

  // Kurzzeilen gesammelt holen: alle Einträge der Karte ohne frische Antwort mit einem Aufruf
  static planen(karte, k) {
    const r = PebsVerbund.cache.get(k);
    if (r && (r.laedt || Date.now() - r.zeit < PebsVerbund.MERKEN_MS)) return;
    PebsVerbund.wartend.add(k);
    PebsVerbund.karteZuletzt = karte;
    clearTimeout(PebsVerbund.uhr);
    PebsVerbund.uhr = setTimeout(() => PebsVerbund.laden(), 80);
  }

  static async laden() {
    const karte = PebsVerbund.karteZuletzt;
    const hass = karte && karte._hass;
    const keys = [...PebsVerbund.wartend].slice(0, 120);
    PebsVerbund.wartend.clear();
    if (!hass || typeof hass.callWS !== "function" || !keys.length) return;
    const liste = keys.map((k) => ({ ref: k, ...PebsVerbund.eintraege.get(k) })).filter((e) => e.herkunft);
    keys.forEach((k) => PebsVerbund.cache.set(k, { ...(PebsVerbund.cache.get(k) || {}), laedt: true, zeit: Date.now() }));
    let antwort = null;
    try {
      const w = await hass.callWS({ type: "call_service", domain: "pebs_assistent", service: "zusammenhang", service_data: { eintraege: liste }, return_response: true });
      antwort = (w && w.response && w.response.eintraege) || {};
    } catch (x) {
      antwort = {};
    }
    keys.forEach((k) => {
      const alt = PebsVerbund.cache.get(k) || {};
      PebsVerbund.cache.set(k, { ...alt, laedt: false, zeit: Date.now(), daten: antwort[k] || { anzahl: 0 }, voll: alt.voll && antwort[k] ? alt.voll : null });
      PebsVerbund.zeichnen(k);
    });
  }

  static async vollLaden(karte, k) {
    const hass = karte && karte._hass;
    const e = PebsVerbund.eintraege.get(k);
    if (!hass || !e) return;
    try {
      const w = await hass.callWS({ type: "call_service", domain: "pebs_assistent", service: "zusammenhang", service_data: { eintraege: [{ ref: k, ...e }], voll: true }, return_response: true });
      const d = w && w.response && w.response.eintraege && w.response.eintraege[k];
      const alt = PebsVerbund.cache.get(k) || {};
      PebsVerbund.cache.set(k, { ...alt, daten: d || alt.daten, voll: d || { gruppen: [] }, vollFehler: "", zeit: Date.now() });
    } catch (x) {
      const alt = PebsVerbund.cache.get(k) || {};
      PebsVerbund.cache.set(k, { ...alt, vollFehler: `Nicht geladen: ${x.message || x}` });
    }
    PebsVerbund.zeichnen(k);
  }

  // nur die eigene Zeile neu zeichnen – in allen Karten, die sie zeigen
  static zeichnen(k) {
    for (const karte of PebsVerbund.karten) {
      const w = karte.shadowRoot;
      if (!w || typeof w.querySelectorAll !== "function") continue;
      w.querySelectorAll(`[data-pebs-vb="${k}"]`).forEach((el) => { el.innerHTML = PebsVerbund.listen.has(k) ? PebsVerbund.buchZeile(k) : PebsVerbund.zeile(k); });
    }
  }

  static binden(karte) {
    PebsVerbund.karten.add(karte);
    const w = karte.shadowRoot;
    if (!w || typeof w.addEventListener !== "function") return;
    if (!w.__pebsVbBlatt) {
      try {
        w.__pebsVbBlatt = new CSSStyleSheet();
        w.__pebsVbBlatt.replaceSync(PebsVerbund.STIL);
      } catch (x) {
        w.__pebsVbBlatt = "ohne";
      }
    }
    if (w.__pebsVbBlatt !== "ohne" && Array.isArray(w.adoptedStyleSheets) && !w.adoptedStyleSheets.includes(w.__pebsVbBlatt)) {
      try {
        w.adoptedStyleSheets = [...w.adoptedStyleSheets, w.__pebsVbBlatt];
      } catch (x) {
        /* ohne eigenen Stil */
      }
    }
    if (w.__pebsVbAn) return;
    w.__pebsVbAn = true;
    const handeln = (ev) => {
      const t = ev.target && ev.target.closest ? ev.target : null;
      if (!t) return;
      const link = t.closest("[data-pebs-vb-link]");
      const mehr = t.closest("[data-pebs-vb-mehr]");
      const auf = link || mehr ? null : t.closest("[data-pebs-vb-auf]");
      if (!link && !auf && !mehr) return;
      if (ev.type === "keydown" && ev.key !== "Enter" && ev.key !== " ") return;
      ev.preventDefault();
      ev.stopPropagation();
      if (link) {
        PebsVerbund.navigieren(link.dataset.pebsVbLink);
        return;
      }
      if (mehr) {
        const e = PebsVerbund.listen.get(mehr.dataset.pebsVbMehr);
        if (e) e.zeigen += 50;
        PebsVerbund.buchLaden(karte, mehr.dataset.pebsVbMehr);
        return;
      }
      const k = auf.dataset.pebsVbAuf;
      if (PebsVerbund.offen.has(k)) PebsVerbund.offen.delete(k);
      else {
        PebsVerbund.offen.add(k);
        const r = PebsVerbund.cache.get(k);
        if (PebsVerbund.listen.has(k)) PebsVerbund.buchLaden(karte, k);
        else if (!r || !r.voll) PebsVerbund.vollLaden(karte, k);
      }
      PebsVerbund.zeichnen(k);
    };
    w.addEventListener("click", handeln, true);
    w.addEventListener("keydown", handeln, true);
  }

  static navigieren(pfad) {
    if (!pfad) return;
    window.history.pushState(null, "", pfad);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  // nach einer eigenen Antwort (Erledigt, Ignorieren …): Kurzzeilen neu holen
  static vergessen() {
    PebsVerbund.cache.clear();
  }

  static esc(s) {
    return String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
}
PebsVerbund.MERKEN_MS = 120000;
PebsVerbund.eintraege = new Map(); // Schlüssel → { herkunft, id, schluessel, bezuege }
PebsVerbund.cache = new Map(); // Schlüssel → { zeit, laedt, daten, voll, vollFehler }
PebsVerbund.listen = new Map(); // Buchungen an Ort und Stelle: Schlüssel → { filter, text, zeigen, r, fehler }
PebsVerbund.offen = new Set();
PebsVerbund.wartend = new Set();
PebsVerbund.karten = new Set();
PebsVerbund.karteZuletzt = null;
PebsVerbund.uhr = null;
PebsVerbund.STIL = `.pebs-vb { margin:6px 0 0; font-size:.85rem; line-height:1.35; }
  .pebs-vb:empty { display:none; }
  .pebs-vb .pebs-vb-kopf { min-height:34px; box-sizing:border-box; }
  .pebs-vb .pebs-vb-buchung { padding:5px 0; border-bottom:1px solid var(--divider-color, #ddd); overflow-wrap:anywhere; color:var(--primary-text-color, #212121); }
  .pebs-vb .pebs-vb-btitel { display:flex; justify-content:space-between; gap:10px; }
  .pebs-vb .pebs-vb-btitel .minus, .pebs-vb .minus { color:var(--error-color, #db4437); } .pebs-vb .plus { color:var(--success-color, #43a047); }
  .pebs-vb .pebs-vb-zweck { color:var(--info-color, #039be5); font-weight:500; }
  .pebs-vb .pebs-vb-mehr { font:inherit; font-size:.8rem; border:1px solid var(--divider-color, #ddd); border-radius:14px; padding:4px 10px; cursor:pointer;
    background:var(--card-background-color, #fff); color:var(--primary-text-color, #212121); }
  .pebs-vb .pebs-vb-kopf { display:flex; align-items:center; gap:6px; padding:5px 8px; border-radius:8px; cursor:pointer;
    border:1px dashed var(--divider-color, #ddd); color:var(--secondary-text-color, #727272); -webkit-user-select:none; user-select:none; }
  .pebs-vb .pebs-vb-kopf:hover { background:rgba(var(--rgb-primary-color, 3, 169, 244), .06); }
  .pebs-vb .pebs-vb-kopf:focus-visible { outline:2px solid var(--primary-color, #03a9f4); outline-offset:1px; }
  .pebs-vb .pebs-vb-kopf b { color:var(--primary-text-color, #212121); font-weight:600; }
  .pebs-vb .pebs-vb-kopf > span { flex:1; min-width:0; overflow-wrap:anywhere; }
  .pebs-vb ha-icon { --mdc-icon-size:16px; width:16px; height:16px; display:inline-flex; flex:none; margin:1px 0 0; }
  .pebs-vb .pebs-vb-kopf > ha-icon:first-child { color:var(--primary-color, #03a9f4); }
  .pebs-vb .pebs-vb-erledigt { display:flex; align-items:center; gap:6px; margin:4px 2px 0; color:var(--success-color, #43a047); font-size:.82rem; }
  .pebs-vb .pebs-vb-inhalt { margin:4px 0 0 10px; padding-left:10px; border-left:2px solid var(--divider-color, #ddd); display:flex; flex-direction:column; gap:8px; }
  .pebs-vb .pebs-vb-gname { display:flex; align-items:center; gap:5px; font-weight:600; font-size:.8rem; color:var(--secondary-text-color, #727272);
    text-transform:none; margin-bottom:2px; }
  .pebs-vb .pebs-vb-treffer { padding:3px 0; }
  .pebs-vb .pebs-vb-titel { display:flex; flex-wrap:wrap; align-items:baseline; gap:6px; color:var(--primary-text-color, #212121); overflow-wrap:anywhere; }
  .pebs-vb .pebs-vb-titel a { color:var(--primary-color, #03a9f4); text-decoration:none; font-size:.8rem; cursor:pointer; }
  .pebs-vb .pebs-vb-text { font-size:.8rem; color:var(--secondary-text-color, #727272); white-space:pre-line; overflow-wrap:anywhere; }
  .pebs-vb .pebs-vb-stand { font-size:.72rem; padding:0 6px; border-radius:8px; border:1px solid var(--warning-color, #ffa600); color:var(--warning-color, #ffa600); }
  .pebs-vb .pebs-vb-stand.zu { border-color:var(--success-color, #43a047); color:var(--success-color, #43a047); }
  .pebs-vb .pebs-vb-klein { font-size:.8rem; color:var(--secondary-text-color, #727272); }
  @media print { .pebs-vb { display:none !important; } }`;
// ------------------------------------------------------------------ Ende „Verbund“

class PebsKKLeistungenKarte extends HTMLElement {
  // Rückmeldung beim Speichern (Knopf blinkt, dann ✓ oder ✗)
  get _sp() {
    if (!this.__sp) this.__sp = new PebsSpeichern(this.shadowRoot);
    return this.__sp;
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    PebsPosition.anbinden(this.shadowRoot);
    this._mk = new PebsMarkieren(this.shadowRoot, { tips: ".tooltip" });
    PebsLeeren.anbinden(this.shadowRoot); // ✕ zum Leeren in allen Eingabe- und Suchfeldern
    PebsZoom.anbinden(this.shadowRoot, { // Dateien mit zwei Fingern größer und kleiner ziehen
      wahl: ".kk-dok-seiten",
      stand: (el) => this._dokZu(el)?.zoom || 1,
      ende: (el, z) => this._dokZoomVonHand(el, z),
    });
    PebsAuswahl.anbinden(this.shadowRoot, "select.st-wahl"); // Zustand als helles Feld mit Liste
    PebsAz.anbinden(this.shadowRoot); // Auswahllisten von A bis Z
    PebsKlappen.anbinden(this.shadowRoot); // Doppelpfeil und Zeile „Zuklappen“ an allem Aufklappbaren
    PebsEinblenden.fuer(this).aktionen = (el) => el.dataset.aktion === "gehe";
    PebsEinblenden.fuer(this).orte = ".kacheln, .chips, .links, .treffer, li, .dosis, .knoepfe, .klein";
    PebsAktualisieren.anbinden(this.shadowRoot); // animierte Aktualisieren-Knöpfe
    this._tab = "uebersicht";
    this._person = "alle";
    this._offen = new Set();
    this._filter = { bereich: "", jahr: "", text: "", quelle: "", seiten: 1 };
    this._kfilter = { richtung: "", grund: "", kanal: "", jahr: "", text: "" };
    this._afilter = { typ: "" };
    this._mfilter = { zeige: "aktuell" };
    this._efilter = { zeige: "aktiv" };
    this._zjahr = null; // Reiter Zuzahlungen: gewähltes Jahr
    this._zzOffen = new Map(); // Reiter Zuzahlungen: aufgeklappte Bereiche
    this._zzBearbeiten = null; // Reiter Zuzahlungen: Beleg in Bearbeitung
    this._suche = "";
    this._d = null;
    this._fehler = null;
    this._breite = 700;
    // ab 1.14.0: Hinweise abhaken
    this._hBereich = new Set(); // aufgeklappte Bereiche unter den Hinweisen („spaeter“, „erledigt“)
    this._hDetails = new Set(); // Hinweise mit aufgeklappten Details (Dokumente, Buchungen, Zahlungen)
    this._hSpaeter = null; // { id, tag, vorher } – offenes Formular „Wann soll der Hinweis wiederkommen?“
    this._hZurueck = null; // was „Rückgängig“ in der Meldung zurücksetzt { id, status, spaeter, text }
    this._hBuch = new Map(); // Hinweis → geladene Buchungen aus peBs Kontoauszüge
    this._dokAuf = new Set(); // angezeigte Dokumente („<Hinweis>§<Dokument>“)
    this._doks = new Map(); // gezeichnete Dokumente – bleiben über das Neuzeichnen erhalten
    this._aenderung = null;
  }

  static getStubConfig() { return {}; }

  setConfig(config) {
    this._config = config || {};
    if (this._config.tab && TABS.some((t) => t[0] === this._config.tab)) this._tab = this._config.tab;
    this._personVorgabe = this._config.person || "";
  }

  getCardSize() { return 16; }

  /* ab 1.15.0: Sprung aus dem peBs Assistenten – ?pebs_kk=<Reiter> */
  _sprungLesen() {
    const tab = new URLSearchParams(location.search).get("pebs_kk");
    const k = tab ? location.pathname + location.search : "";
    if (!k || k === this._sprungZuletzt) return;
    this._sprungZuletzt = k;
    if (!TABS.some(([t]) => t === tab)) return;
    this._tab = tab;
    if (this._d) this._render();
  }

  connectedCallback() {
    if (!this._ortHoerer) this._ortHoerer = () => setTimeout(() => this._sprungLesen(), 0);
    window.addEventListener("location-changed", this._ortHoerer);
    window.addEventListener("popstate", this._ortHoerer);
    this._sprungLesen();
    if (!this._beobachter) {
      this._beobachter = new ResizeObserver((e) => {
        const b = Math.floor(e[0].contentRect.width);
        if (b > 0 && Math.abs(b - this._breite) > 24) {
          this._breite = b;
          clearTimeout(this._rz);
          this._rz = setTimeout(() => this._render(), 150);
        }
      });
      this._beobachter.observe(this);
    }
    if (this._hass) this._abonnieren();
  }

  disconnectedCallback() {
    if (this._ortHoerer) {
      window.removeEventListener("location-changed", this._ortHoerer);
      window.removeEventListener("popstate", this._ortHoerer);
    }
    if (this._beobachter) { this._beobachter.disconnect(); this._beobachter = null; }
    if (this._abo) { Promise.resolve(this._abo).then((ab) => ab && ab()).catch(() => {}); this._abo = null; }
  }

  // Aktualisieren-Knopf: holt die Integration gerade Daten (auch nach Zeitplan oder von einem anderen Gerät aus), dreht er sich
  _akLaeuft(an) {
    const wert = an ? "laeuft" : "";
    this.shadowRoot?.querySelectorAll?.('[data-aktion="aktualisieren"][data-pebs-ak]').forEach((k) => {
      if (k.getAttribute("data-pebs-ak") !== wert) k.setAttribute("data-pebs-ak", wert);
    });
  }

  set hass(hass) {
    const erst = !this._hass;
    this._hass = hass;
    if (PebsWeitergeben.claudeNeu(this, hass) && !erst && this._d) this._render();
    this._akLaeuft(hass.states[STATUS_SENSOR]?.state === "holt");
    const dunkel = !!hass.themes?.darkMode;
    if (dunkel !== this._dunkel) { this._dunkel = dunkel; if (this._d) this._render(); }
    const stand = hass.states[STATUS_SENSOR]?.attributes?.letzter_lauf;
    if (erst) {
      this._stand = stand;
      this._laden();
      this._abonnieren();
    } else if (stand && stand !== this._stand) {
      this._stand = stand;
      this._ladenBald();
    }
  }

  get _farben() { return this._dunkel ? FARBEN.dunkel : FARBEN.hell; }
  get _grau() { return this._dunkel ? GRAU.dunkel : GRAU.hell; }
  _bFarbe(b) { const i = BEREICH_REIHE.indexOf(b); return this._farben[i >= 0 ? i : 7]; }
  _bName(b, kurz = false) { const w = this._d?.wissen?.bereiche?.[b]; return (kurz ? w?.kurz : w?.name) || b; }
  _bIcon(b) { return this._d?.wissen?.bereiche?.[b]?.icon || "mdi:circle-small"; }

  async _abonnieren() {
    if (this._abo || !this._hass?.connection?.subscribeMessage) return;
    this._abo = this._hass.connection.subscribeMessage((ev) => {
      if (ev?.zustand !== "ok") return;
      // ab 1.14.0: Antworten auf Hinweise (auch von einem anderen Gerät oder von Claude) ändern die Daten ohne neuen Lauf
      const neu = ev.aenderung !== undefined && this._aenderung !== null && ev.aenderung !== this._aenderung;
      if (ev?.letzter_lauf !== this._stand || neu) { this._stand = ev.letzter_lauf; this._ladenBald(); }
    }, { type: `${DOMAIN}/abonnieren` }).catch(() => null);
  }

  _ladenBald() { clearTimeout(this._lt); this._lt = setTimeout(() => this._laden(), 300); }

  async _laden() {
    if (!this._hass) return;
    if (this._laedt) { this._nochmal = true; return; }
    this._laedt = true;
    try {
      this._d = await this._hass.callWS({ type: `${DOMAIN}/daten` });
      this._aenderung = this._d?.aenderung ?? 0; // ab 1.14.0: Stand der Antworten auf Hinweise
      this._fehler = null;
      this._personPruefen();
    } catch (err) {
      this._fehler = err?.code === "unauthorized"
        ? "Die Gesundheitsdaten sind in den Einstellungen nur für Administratoren freigegeben."
        : (err?.message || String(err));
    }
    this._laedt = false;
    if (this._nochmal) { this._nochmal = false; this._ladenBald(); }
    this._render();
  }

  _personPruefen() {
    const a = this._d?.auswertung || {};
    if (this._personVorgabe && !this._vorgabeAngewandt) {
      const p = (this._d.personen || []).find((x) => x.key === this._personVorgabe || x.person_entity === this._personVorgabe);
      if (p && a[p.key]) this._person = p.key;
      this._vorgabeAngewandt = true;
    }
    if (!a[this._person]) this._person = "alle";
  }

  async _dienst(service, daten) {
    try {
      const r = await this._hass.callWS({ type: "call_service", domain: DOMAIN, service, service_data: daten, return_response: true });
      this._ladenBald();
      return r?.response ?? true;
    } catch (err) {
      this._letzterFehler = `Fehler: ${err?.message || err}`;
      this._meldung(this._letzterFehler);
      return null;
    }
  }

  /* Meldung über dem Inhalt; mit aktion = { aktion, text } ein Knopf darin (z. B. „Rückgängig“) – dann bleibt sie
     länger stehen. Ab 1.14.0 übersteht sie das Neuzeichnen und bleibt beim Rollen unter der Kopfleiste. */
  _meldung(text, aktion = null) {
    this._mInhalt = { text, aktion, bis: Date.now() + (aktion ? 15000 : 7000) };
    clearTimeout(this._mt);
    this._mt = setTimeout(() => { this._mInhalt = null; this._meldungZeigen(); }, aktion ? 15000 : 7000);
    this._meldungZeigen();
  }

  _meldungZeigen() {
    const m = this.shadowRoot.querySelector(".meldung");
    if (!m) return;
    const i = this._mInhalt;
    if (!i || Date.now() > i.bis) { m.hidden = true; m.textContent = ""; return; }
    m.innerHTML = `${esc(i.text)}${i.aktion ? ` <button class="link meldung-knopf" data-aktion="${esc(i.aktion.aktion)}"><ha-icon icon="mdi:undo-variant"></ha-icon>${esc(i.aktion.text)}</button>` : ""}`;
    m.hidden = false;
    m.querySelector("[data-aktion]")?.addEventListener("click", (ev) => { ev.stopPropagation(); this._aktion(ev.currentTarget, ev); });
  }

  // ------------------------------------------------------------------ Daten der gewählten Person

  get _a() { return this._d?.auswertung?.[this._person] || {}; }
  get _kpi() { return this._a.kpi || {}; }
  get _aktivePersonen() { return (this._d?.personen || []).filter((p) => !p.ziel); }
  _personName(key) { return (this._d?.personen || []).find((p) => p.key === key)?.name || (key ? "Person" : "ohne Zuordnung"); }
  _personFarbe(key) {
    const p = (this._d?.personen || []).find((x) => x.key === key);
    if (p?.farbe) return p.farbe;
    const keys = this._aktivePersonen.map((x) => x.key).sort();
    const i = keys.indexOf(key);
    return this._farben[i >= 0 ? i % 8 : 7];
  }
  _zeilen() {
    const z = this._d?.zeilen || [];
    return this._person === "alle" ? z : z.filter((x) => x.p === this._person);
  }
  _erb(key) { return (this._d?.erbringer || {})[key] || null; }
  _erbName(key, mitFach = false) {
    const e = this._erb(key);
    if (!e) return key ? String(key).replace(/^(lanr|nr|name):/, "") : "–";
    return mitFach && e.fach_name ? `${e.name} · ${e.fach_name}` : e.name;
  }
  _icdText(code) { return (this._d?.icd || {})[code] || ""; }
  _q(schluessel) { return this._d?.wissen?.quellen?.[schluessel] || null; }
  _quelle(schluessel) {
    const q = this._q(schluessel);
    return q ? `<div class="quellen">Quelle: <a href="${esc(q.url)}" target="_blank" rel="noopener">${esc(q.titel)}</a></div>` : "";
  }

  // ------------------------------------------------------------------ Rahmen

  _render() {
    if (this._mk.halten(() => this._render())) return;
    const fokus = this._fokusMerken();
    const d = this._d;
    const status = this._hass?.states[STATUS_SENSOR];
    let inhalt;
    if (this._fehler) inhalt = `<div class="leer"><ha-icon icon="mdi:shield-lock-outline"></ha-icon><br>${esc(this._fehler)}</div>`;
    else if (!d) inhalt = `<div class="leer">Lade Daten …</div>`;
    else if (!(d.zeilen || []).length && !(d.dokumente || []).length && !["dokumente", "personen", "krankmeldungen", "kommunikation", "zuzahlung"].includes(this._tab)) inhalt = this._willkommen();
    else inhalt = this[`_tab_${this._tab}`]?.() ?? "";
    // ab 1.18.0: Fragen an Claude am Reiter, an dem gefragt wurde (ältere ohne Reiter bei der Übersicht)
    const cz = PebsWeitergeben.claudeJeReiter(this, HERKUNFT, TABS.map((t) => t[0]), "uebersicht");
    const tabs = TABS.map(([k, t, i]) => `<button class="tab ${k === this._tab ? "an" : ""}" data-tab="${k}"><ha-icon icon="${i}"></ha-icon><span>${t}</span>${PebsWeitergeben.claudeZahl(this, cz[k])}</button>`).join("");
    const personen = this._aktivePersonen;
    const chips = d && personen.length > 1 ? `<div class="personen-wahl">${[["alle", "Alle"], ...personen.map((p) => [p.key, p.name])].map(([k, n]) => `<button class="pchip ${k === this._person ? "an" : ""}" data-person="${esc(k)}">${k !== "alle" ? `<i style="background:${this._personFarbe(k)}"></i>` : ""}${esc(n)}</button>`).join("")}</div>` : "";
    const zustand = status?.state || d?.status?.zustand || "–";
    const meldungen = status?.attributes?.meldungen || d?.status?.meldungen || [];
    const kpi = d?.auswertung?.alle?.kpi || {};
    PebsFeld.einsetzen(this.shadowRoot, `
      <style>${this._css()}</style>
      <ha-card>
        <div class="kopf">
          <div class="kopf-text"><div class="titel">${esc(this._config?.titel || "Krankenkassenleistungen")}</div>
            <div class="unter">${esc(d?.kasse || "")}${kpi.datenstand ? ` · Datenstand ${datum(kpi.datenstand)}` : ""} · ${zustand === "holt" ? "sucht neue Dokumente …" : pebsStand(d?.stand)}${meldungen.length ? ` · <span class="warn" title="${esc(meldungen.join("\n"))}">${esc(meldungen.length)} Meldung${meldungen.length > 1 ? "en" : ""}</span>` : ""}</div></div>
          <div class="knoepfe">
            <button class="knopf flach" data-aktion="zu-hochladen" title="Leistungsauskunft oder Krankmeldung hochladen"><ha-icon icon="mdi:upload"></ha-icon><span class="breit">Hochladen</span></button>
            <button class="knopf" data-aktion="aktualisieren" data-pebs-ak${zustand === "holt" ? '="laeuft"' : ""} title="Ordner, Paperless, Synology Drive und Mails neu durchsuchen"><ha-icon icon="mdi:refresh"></ha-icon><span class="breit">Aktualisieren</span></button>
          </div>
        </div>
        ${chips}
        <div class="suchzeile"><ha-icon icon="mdi:magnify"></ha-icon><input type="search" class="suche" data-pebs-x="aus" data-fokus="suche" placeholder="Suchen: Medikament, Diagnose, Arzt, ICD-Code, Datum …" value="${esc(this._suche)}">${this._suche ? `<button class="x" data-aktion="suche-leeren" title="Suche leeren"><ha-icon icon="mdi:close"></ha-icon></button>` : ""}</div>
        <div class="suchergebnis">${this._suche ? this._suchergebnis() : ""}</div>
        <nav class="tabs">${tabs}</nav>
        <div class="meldung" hidden></div>
        <div class="inhalt">${inhalt}</div>
        <div class="tooltip" hidden></div>
        <div class="fuss">Sachliche Auswertung der Kassendaten mit Quellen – keine ärztliche Beratung. Diagnosen stammen aus der Abrechnung und können ungenau sein. · v${VERSION}</div>
      </ha-card>`, fokus ? `[data-fokus="${CSS.escape(fokus.id)}"]` : "");
    this._plZeichnen();
    PebsEinblenden.fuer(this).zeichnen(); // Aufgeklapptes an Ort und Stelle, vor dem Anbinden der Klicks
    this._verdrahten();
    this._meldungZeigen();
    this._dokEinsetzen();
    this._fokusZurueck(fokus);
  }

  /* Zeile mit Fragezeichen und Zahnrad über der Karte (Baustein PebsLeiste, ab 1.20.0): Die Erklärungen stehen nur noch
     hinter dem Fragezeichen – zuerst die zum offenen Reiter, dann die allgemeinen. Eigene Einstellungen hat die Karte
     nicht; das Zahnrad erscheint, wenn „peBs Menü-Zahlen“ Schalter für sie hat. */
  _plZeichnen() {
    const da = this._d && !this._fehler;
    const name = (TABS.find((t) => t[0] === this._tab) || [])[1] || "";
    PebsLeiste.zeichnen(this, {
      hilfe: da ? () => [[`Zum Reiter „${name}“`, this._hilfeTab(this._tab)], ["Allgemein", this._hilfeAllgemein()]] : undefined,
      neu: () => this._render(),
    });
  }

  pebsEinstellungenPlatz() { return PebsLeiste.platz(this); }

  get pebsVersion() { return VERSION; } // steht rechts in der Kopfzeile des grünen und des blauen Bereichs

  /* Zugeklappte Erklärung; ob offen oder zu, bleibt beim Neuzeichnen erhalten. Leere Punkte (false, "") fallen weg. */
  _hilfe(key, titel, punkte, nachsatz = "") {
    if (!this._hilfeOffen) {
      this._hilfeOffen = new Set();
      const wurzel = this.shadowRoot || this;
      // Der Klick merkt den neuen Zustand sofort (falls gleich neu gezeichnet wird), „toggle“ gleicht danach ab.
      wurzel.addEventListener("click", (ev) => {
        const el = ev.target.closest?.("summary")?.parentElement;
        if (el?.dataset?.hilfe) { if (el.open) this._hilfeOffen.delete(el.dataset.hilfe); else this._hilfeOffen.add(el.dataset.hilfe); }
      }, true);
      wurzel.addEventListener("toggle", (ev) => {
        const el = ev.target;
        if (el?.dataset?.hilfe) { if (el.open) this._hilfeOffen.add(el.dataset.hilfe); else this._hilfeOffen.delete(el.dataset.hilfe); }
      }, true);
    }
    return `<details class="pebs-hilfe" data-hilfe="${key}"${this._hilfeOffen.has(key) ? " open" : ""}><summary><ha-icon icon="mdi:help-circle-outline"></ha-icon><span>${titel}</span></summary><div class="pebs-hilfe-text"><ul>${punkte.filter(Boolean).map((p) => `<li>${p}</li>`).join("")}</ul>${nachsatz ? `<p>${nachsatz}</p>` : ""}</div></details>`;
  }

  // Anleitung zum Reiter „Dokumente“ – steht seit 1.20.0 hinter dem Fragezeichen
  _woherHtml() {
    return `<details class="anleitung" data-hilfe="woher"${this._hilfeOffen?.has("woher") ? " open" : ""}><summary>Woher bekomme ich die Leistungsauskunft?</summary>
        <ol class="klein-liste"><li>Die App der elektronischen Patientenakte (ePA) der Krankenkasse öffnen.</li><li>Unter den Dokumenten die Leistungsauskunft bzw. „Abrechnungsdaten der Krankenkasse“ öffnen – sie wird einmal im Jahr aktualisiert und reicht bis zu 10 Jahre zurück.</li><li>Als PDF speichern oder teilen – dann hier hochladen, in Paperless ablegen oder per Mail an das verbundene Postfach schicken.</li><li>Die Medikationsliste (E-Rezepte der letzten Monate) lässt sich ebenso als PDF exportieren; sie ergänzt Wirkstoff und Dosierung. Eine Patientenquittung mit Kosten gibt es auf Antrag bei der Kasse.</li></ol>
        ${this._quelle("dak_la")}${this._quelle("vz_abrechnung")}</details>`;
  }

  _hilfeAllgemein() {
    return this._hilfe("allgemein", "Wichtig zu wissen", [
      "<b>Dokument neu laden (neu in 1.28):</b> Lädt ein Dokument, steht „Neu laden“ daneben: Das lädt nur dieses eine neu – alles andere bleibt offen und an seiner Stelle. Ist es schon zu sehen, macht das der Knopf ⟳ in der Leiste darüber. Kommt 20 Sekunden lang nichts an, bricht die Karte den hängenden Abruf ab und versucht es von selbst noch einmal (dann 40, zuletzt 90 Sekunden) und schreibt dazu, woran es hing: „Anmelden“ (Home Assistant), „Abholen“ (Paperless bzw. die Verbindung) oder „Öffnen“ (das PDF auf diesem Gerät).",
      "<b>Mit zwei Fingern zoomen (neu in 1.27):</b> Jede Datei, die du hier ansiehst (PDF, Foto), lässt sich mit zwei Fingern größer und kleiner ziehen; die Stelle zwischen den Fingern bleibt stehen, mit einem Finger schiebst du den Ausschnitt. Ein PDF wird nach dem Loslassen scharf nachgezeichnet, die Lupen-Knöpfe und die Prozentzahl gehen mit. Am Rechner: Strg + Mausrad. Gezoomt wird nur die Datei in ihrem Rahmen, nicht die ganze Seite.",
      "<b>Groß ansehen und drucken (neu in 1.29):</b> Über jeder Datei, die du hier ansiehst, steht jetzt „Drucken“. Dokumente und Belege, die bisher in einem neuen Fenster aufgingen („öffnen“), zeigt die Karte jetzt in derselben großen Ansicht. Dort gibt es Plus und Minus, zwei Finger zum Zoomen und „Drucken“: Das schickt es direkt an den Drucker zu Hause (Schwarzweiß voreingestellt; Farbe, Seiten und Exemplare wählst du vorher), gespeichert wird nichts. Das Kreuz oder die Zurück-Taste schließt die Ansicht, du bist wieder an derselben Stelle. Braucht den peBs Assistenten (ab 1.122). <b>Neu in 1.30:</b> Auch das Drucker-Symbol über der Liste „Leistungen“ zeigt deine gefilterte Auswahl so – als Seiten, die direkt auf deinem Drucker herauskommen, auch aus der App am Handy. Das braucht den peBs Assistenten ab 1.124.",
"<b>Für wen ist das Dokument? (neu in 1.22):</b> Wird auf einem Dokument mit Leistungen oder Krankmeldungen keine Person erkannt (bei anderen Schreiben ändert die Person nichts an der Auswertung – seit 1.22.1 wird dort nicht gefragt), steht das jetzt als Frage im peBs Assistenten unter „Zu tun“ › „Zu entscheiden“ („Krankenkasse: Für wen ist das Dokument?“): <b>Person wählen …</b> ordnet es zu, <b>Nicht auswerten</b> blendet es aus. Im Reiter „Dokumente“ hat so ein Dokument den Knopf <b>Für wen? Im Berater entscheiden</b> – er springt direkt zu genau diesem Eintrag. Die Auswahl „Person: … zuordnen“ daneben bleibt: Damit änderst du eine Zuordnung nachträglich.",
"<b>Entscheiden im Persönlichen Assistenten (neu in 1.21):</b> Hinweise beantwortest du nicht mehr hier, sondern im peBs Assistenten unter „Zu tun“ › „Zu entscheiden“ („Krankenkasse: Hinweise“). Hier steht je Hinweis nur noch eine Zeile mit <b>Im Berater entscheiden</b> – der Tipp springt direkt zu genau diesem Eintrag, dort stehen der ganze Text und die Antworten (Erledigt, Nichts zu tun, Anders beantworten … mit zu prüfen, zu klären, wartet auf Antwort, später, nein – mache ich nicht, ignoriert). Jeder Hinweis steht dort nur einmal, auch wenn er hier bei „Alle“ und bei einer Person erscheint. Was du dort abhakst, verschwindet auch hier; „Zurück zu den Krankenkassenleistungen“ führt wieder hierher. <b>Hier bleiben:</b> Dokumente einer Person zuordnen (Reiter „Dokumente“) und eigene Zuzahlungsbelege eintragen – das sind Korrekturen bzw. Eintragen, keine Fragen. Ohne den Assistenten (oder mit einer Fassung vor 1.114) bleibt alles wie bisher in dieser Karte.",
      "<b>Fragezeichen und Zahnrad (neu in 1.20):</b> Alle Erklärungen stehen jetzt hinter dem <b>Fragezeichen</b> rechts über der Karte – zuerst die zum gerade offenen Reiter, darunter die allgemeinen. In den Reitern selbst stehen keine Erklärungen mehr; auch „Zuzahlungsbefreiung – kurz erklärt“ (Reiter Zuzahlungen) und „Woher bekomme ich die Leistungsauskunft?“ (Reiter Dokumente) findest du dort. Das <b>Zahnrad</b> daneben öffnet die Schalter „Im Menü mitzählen“; eigene Einstellungen hat diese Karte nicht – Quellen und Suchbegriffe stehen weiter unter Einstellungen → Geräte & Dienste. Beide Bereiche schließt du oben oder unten an der farbigen Zeile.",
      "<b>Auf- und Zuklappen (neu in 1.20):</b> Jede aufklappbare Zeile zeigt rechts einen Doppelpfeil und reagiert auf ganzer Breite. Ist sie offen, steht an ihrem Ende die Zeile „Zuklappen“. Neu in 1.31: Was du antippst – Arzt, Medikament, Diagnose, Leistung, Treffer der Suche, Kachel –, öffnet sich gleich darunter, ohne Sprung in einen anderen Reiter oder in die Kontoauszüge.",
      "<b>Im peBs Assistenten korrigieren</b> (neu in 1.16): Dort steht unter jedem Dokument „Verarbeitet und weitergeleitet an“. „Gehört nicht zur Krankenkasse“ blendet ein Dokument hier aus. Rückgängig geht an derselben Stelle.",
      "<b>Im peBs Assistenten sichtbar (neu in 1.15):</b> Klappst du dort ein Dokument auf, steht unter „Verarbeitet und weitergeleitet an“, ob und als was es hier geführt wird (z. B. Dokumente · Leistungsauskunft oder Krankmeldungen). „Öffnen“ springt in den Reiter. Diagnosen, Medikamente und Personen gibt diese Integration dafür nicht weiter.",
      "<b>Nach einem Neustart (neu in 1.14.2):</b> Neu eingelesen wird erst, wenn Home Assistant fertig gestartet ist – ein paar Minuten danach ist alles aktuell. So hält das Einlesen den Start nicht auf.",
      "<b>Verbindung getrennt (neu in 1.18.1):</b> Bricht die Verbindung zur NAS oder zu Paperless ab, wird es gleich noch zweimal versucht. Klappt es auch dann nicht, holt die Integration zehn Minuten später von selbst alles noch einmal, höchstens dreimal.",
      "<b>Hinweise abhaken (neu in 1.14):</b> Jeder Hinweis hat dieselben Antworten wie „Zu tun“ im peBs Assistenten: links der Kreis zum Abhaken (erledigt), darunter die Auswahl mit „zu prüfen“, „zu klären“, „wartet auf Antwort“, „später …“ (bis zu einem Tag zurückstellen) und den Abschlüssen „erledigt“, „nichts zu tun“, „nein – mache ich nicht“ und „ignoriert“. Nach jeder Änderung steht oben eine Meldung mit <b>Rückgängig</b>. Abgeschlossene Hinweise stehen zugeklappt unter „Erledigt“, zurückgestellte unter „Zurückgestellt“ – ab dem Tag wieder oben, mit „wieder da“. Ändert sich die Sache (neue Leistungsauskunft, ein Krankheitsfall geht über 6 Wochen, ein neues Jahr), kommt ein neuer Hinweis, auch wenn der alte abgehakt ist.",
      "<b>Claude hakt mit ab (neu in 1.14):</b> Fragst du Claude zu einem offenen Hinweis und schreibst, dass es für dich erledigt oder in Ordnung ist, hakt Claude ihn selbst ab – unter der Antwort steht, was abgehakt wurde, mit „Rückgängig“; der Hinweis trägt dann „erledigt · von Claude“. Hakst du einen Hinweis ab (oder öffnest ihn wieder), schließen Claude-Fragen und Aufgaben aus „Als Aufgabe“ zu diesem Hinweis mit (bzw. sind wieder offen). An den peBs Assistenten geht dafür nur eine Prüfsumme mit dem Stand – keine Namen, Diagnosen, Medikamente oder Daten.",
      "<b>Details unter Hinweisen (neu in 1.14):</b> Wo es etwas dazu gibt, steht unter dem Hinweis zugeklappt „Details: …“: die Dokumente (Leistungsauskunft zum Datenstand, Krankmeldungen eines langen Krankheitsfalls, Patientenquittungen des Jahres) mit <b>Dokument anzeigen</b> direkt im Hinweis (Seiten, Zoom mit zwei Fingern, „Drucken“; „Öffnen“ holt ein eigenes Fenster – angezeigt mit dem Programm des peBs Assistenten), Buchungen aus peBs Kontoauszüge (Erstattung oder Krankengeld der Kasse, Vorauszahlung, Zahlungen an Apotheken – mit Link dorthin) und offene Rechnungen aus „Zu überweisen“ im peBs Assistenten, die nach Gesundheit klingen. Die Buchungen holt die Karte erst beim Aufklappen; dabei verlässt nichts Home Assistant.",
      "<b>Dazu in anderen Integrationen (peBs-Verbund, neu in 1.13):</b> Unter jedem Hinweis und jedem Dokument steht zugeklappt, was die anderen peBs-Integrationen dazu wissen – Claude-Fragen und Aufgaben, die über „Claude fragen“ bzw. „Als Aufgabe“ daraus entstanden sind (mit Stand), und bei Dokumenten aus Paperless das Dokument im peBs Assistenten samt dem, was andere Integrationen dazu kennen. Weitergegeben wird dafür nur die Paperless-Kennung – keine Namen, Diagnosen oder Medikamente.",
      "<b>Sachliche Auswertung</b> der Abrechnungsdaten der Krankenkasse – keine ärztliche Beratung. Diagnosen stammen aus der Abrechnung der Praxen und können ungenau sein; maßgeblich sind Arzt, Apotheke und Kasse.",
      `Die Leistungsauskunft gibt es als PDF in der ePA-App der Kasse; sie wird einmal im Jahr aktualisiert und reicht bis zu 10 Jahre zurück. ${this._assistentDa() ? "Über „Hochladen“ (peBs Assistent)" : "Hier"} hochladen, in Paperless oder im Drive-Ordner ablegen oder ans verbundene Postfach schicken – „Aktualisieren“ durchsucht alle Quellen.`,
      "Mehrere Auskünfte werden zusammengeführt und doppelte Zeilen entfernt; für jeden Tag zählt die beste Auskunft. Erkannt werden auch Patientenquittung, Medikationsliste, Krankmeldungen und Schreiben der Kasse.",
      "Die Integration liest nur – Paperless, Drive und Mails, ohne Markierungen zu ändern. Einzige Ausnahme ist „an Paperless senden“ auf Knopfdruck. Zugangsdaten speichert sie nicht.",
      "<b>Ordner in Synology Drive (neu in 1.8):</b> Welche Ordner gelesen werden, sagt peBs Ordnerstruktur – „Gesundheit“ und die Krankenversicherung aus ihrer angelegten Struktur, in allen Bereichen (z. B. „Meine Dateien“ und ein gemeinsamer Ordner). Hat ein Bereich noch keine Struktur (etwa ein gemeinsamer Ordner vor dem Aufräumen), nennt peBs Ordnerstruktur dort die vorhandenen Ordner, die zu diesen Themen passen; Ordner mit unklarem Inhalt bleiben außen vor. Benennst oder verschiebst du dort einen dieser Ordner, liest diese Integration von selbst den neuen. Eigene Ordner aus den Einstellungen kommen dazu; ohne peBs Ordnerstruktur sucht sie wie bisher selbst nach passenden Namen. Unter „Quellen“ steht bei jedem Ordner, woher er kommt – und welche es nicht mehr gibt.",
      "Gesundheitsdaten: Standardmäßig sehen nur Administratoren die Daten in dieser Karte. Sensoren und Kalender zeigen dann nur Daten und Zahlen – keine Namen von Medikamenten, Ärzten oder Diagnosen. Versichertennummern stehen nur gekürzt da.",
      "Unbekannte Medikamente nachschlagen ist aus, bis du es einschaltest. Dann geht nur der Handelsname an Wikipedia bzw. an die KI-Aufgabe – keine Namen, Diagnosen oder Daten.",
      this._aktivePersonen.length > 1 ? "Personen trennt die Integration über die Versichertennummer; oben wählst du, wessen Daten du siehst." : "",
      "<b>Speichern:</b> Der gedrückte Knopf (Speichern, Anlegen) blinkt „Wird gespeichert …“ und zeigt danach „✓ Gespeichert“ – klappt es nicht, steht dort rot „✗ Nicht gespeichert“ mit dem Grund darunter. Klappt das Eingabefeld nach dem Speichern zu, steht der Stand an seiner Überschrift.",
      "<b>Markieren und kopieren:</b> Texte und Zahlen lange antippen (Handy, Tablet) oder mit der Maus ziehen bzw. doppelt klicken – dann wie gewohnt kopieren. Solange etwas markiert ist, aktualisiert sich die Karte nicht, damit die Markierung bleibt; danach holt sie es nach. In Diagrammen zeigt ein Tipp auf einen Balken, Punkt oder ein Stück die Werte in einem Zettel: Er bleibt stehen, bis du daneben tippst, lässt sich markieren und hat „Kopieren“ für alles.",
      "<b>Auswahllisten von A bis Z (neu in 1.19):</b> Auswahllisten mit Namen – zum Beispiel Personen, Kategorien, Konten oder Gruppen – sind alphabetisch sortiert, ebenso die Vorschläge, die beim Tippen in einem Feld erscheinen. Umlaute stehen bei ihrem Grundbuchstaben (Ä bei A), Groß- und Kleinschreibung spielt keine Rolle. Einträge wie „alle“, „automatisch“ oder „bitte wählen“ bleiben oben, ein Eintrag zum Neuanlegen bleibt unten. Listen mit eigener Reihenfolge – Zeiträume, Jahre, Sortierung, Zustand, Einheiten – bleiben, wie sie sind.",
      "<b>Lernt aus deinen Antworten (neu in 1.25):</b> Jede Antwort mit „stimmt nicht“, mit Notiz oder mit eigenem Text wird gemerkt. Kommt dieselbe Sache wieder, steht an jedem Hinweis im blauen Kasten, was du damals geantwortet hast. Hast du dieselbe Sache zweimal mit „stimmt nicht“ beantwortet, steht sie danach nur noch als Info da; Wichtiges bleibt immer wichtig. Bei „Claude fragen“ geht das mit. Gespeichert bleiben die letzten 300 Antworten; nimmst du eine zurück, ist sie auch hier weg.<br><b>Unklare Antworten:</b> Versteht die Karte eine eigene Antwort nicht, steht der Eintrag auf „zu klären“, und der Persönliche Assistent fragt unter „Zu entscheiden“ einmal, was sie bedeutet. Das gilt danach in allen peBs-Karten.",
      "<b>„Stimmt nicht“ und eigene Antworten (neu in 1.24):</b> In der Auswahl „Zustand“ gibt es unter „abschließen“ jetzt <b>stimmt nicht</b> – für Hinweise, die falsch sind. Der Hinweis ist damit abgeschlossen, ohne dass etwas zu tun war; schreib in die Notiz, was wirklich war. Über das Suchfeld der Liste („Suchen oder neu …“) kannst du auch eine <b>eigene Antwort</b> eintippen, z. B. „ist längst bezahlt“: Die Integration liest daraus den passenden Zustand (erledigt, stimmt nicht, später …); erkennt sie nichts, steht der Hinweis auf „zu klären“ und zeigt deinen Text. Eigene Antworten stehen danach unter „eigene Antworten“ in der Liste, solange ein Hinweis sie trägt. Im Persönlichen Assistenten steht dafür unter „Anders beantworten …“ der Zustand „stimmt nicht“ und das Feld „Eigene Antwort“. Gespeichert bleibt eine Antwort so lange wie der Hinweis selbst.",
      "<b>Zustand als helles Feld mit Liste (neu in 1.23):</b> Der Zustand eines Eintrags ist kein Auswahlfeld des Geräts mehr, sondern ein helles Feld mit dem jetzigen Zustand und einem Pfeil – so wie „Gerätekategorie“ in der Geräteverwaltung und „Stand“ in der Hausanalyse. Antippen klappt direkt darunter die Liste auf: der jetzige Zustand ist blau hinterlegt, oben grenzt ein Suchfeld die Liste ein (die Tastatur geht erst auf, wenn du hineintippst). Eine Zeile antippen speichert sofort wie bisher; noch einmal aufs Feld tippen klappt die Liste ohne Änderung zu.",
      "<b>Volle Breite:</b> Die Karte nutzt immer die ganze Breite des Fensters – am Handy, am Tablet und am Rechner.",
      "<b>✕ zum Leeren:</b> Steht in einem Such- oder Eingabefeld etwas, zeigt es rechts ein ✕ – in Suchfeldern immer, in den anderen Feldern, während du darin schreibst (am Rechner auch beim Darüberfahren). Ein Tipp darauf leert das Feld; ein Suchfeld leert sich, ohne dass die Tastatur aufgeht. Strg+Z holt den Text gleich danach zurück. Datum und Uhrzeit haben kein ✕.",
      "<b>Fragen an Claude als orange Zahl (neu in 1.18):</b> Hast du über „Claude fragen“ etwas gefragt, steht eine orange Zahl mit Sprechblase am Eintrag, am Bereich und am Reiter, an dem du gefragt hast – genauso links im Menü und oben am Tab. Sie zählt vom Absenden, bis du die Antwort gesehen hast (Eintrag aufklappen). Grau ist sie, wenn „Fragen an Claude“ im Balken über der Karte nicht mitzählt.",
      "<b>Zuletzt aktualisiert (neu in 1.17):</b> Beim ⟳ steht immer mit Datum und Uhrzeit, wann die Daten zuletzt geholt wurden. Drückst du darauf, dreht es sich, bis es fertig ist – danach steht dort die neue Zeit.",
      "<b>Aktualisieren:</b> Drückst du oben „Aktualisieren“ (oder „Quellen jetzt durchsuchen“), dreht sich das ⟳ und ein Lichtstreifen läuft über den Knopf („Wird aktualisiert …“), bis Ordner, Paperless, Synology Drive und Mails durchsucht sind. Danach steht dort kurz „Aktualisiert“ mit ✓ (grün) – klappt es nicht, „Nicht aktualisiert“ (rot) mit dem Grund darunter. Sucht die Integration gerade von selbst nach neuen Dokumenten, dreht sich der Knopf ebenfalls.",
      "<b>Weitergeben und fragen:</b> Unter jedem Hinweis, jeder aufgeklappten Erkrankung, jedem Medikament und jeder Praxis sowie unter jeder Krankmeldung, jedem Eintrag der Kommunikation und jedem Dokument stehen <b>Kopieren</b>, <b>Teilen</b>, <b>Als Aufgabe</b> und <b>Claude fragen</b>. Kopiert und geteilt wird, was dort zu sehen ist; Teilen schickt es an eine App (in der Android-App von Home Assistant „Teilen mit …“, dort „Nur einmal“ wählen), Als Aufgabe öffnet das Formular von peBs Familienaufgaben vorausgefüllt (Tag #Gesundheit, danach steht dort „Als Aufgabe angelegt: …“ mit Link – auf jedem Gerät, erledigte mit „erledigt“ dahinter), Claude fragen schickt die Frage samt Text an den peBs Assistenten – die Antwort steht darunter. Gesundheitsdaten verlassen Home Assistant dabei nur, wenn du teilst oder fragst. Unter der letzten Antwort von Claude steht <b>Antworten</b> (neu in 1.12): Das Feld öffnet sich genau dort, und Claude sieht beim Antworten seine Antwort davor.",
      "<b>Ansicht bleibt stehen (neu in 1.11):</b> Was du antippst, bleibt an seiner Stelle auf dem Bildschirm – auch wenn die Karte neu zeichnet oder kurz lädt. Verschwindet es (etwa weil es erledigt ist), rückt das Nächste an seinen Platz. Aufgeklapptes rollt nur so weit ins Bild, dass sein Anfang zu sehen ist – nie mehr von selbst ganz nach oben. Sobald du selbst rollst, hält die Karte nichts mehr fest.",
    ]);
  }

  _hilfeTab(tab) {
    const titel = "So funktioniert's";
    const texte = {
      uebersicht: [
        "Kacheln für Leistungen, Arztbesuche, Rezepte, aktuelle Medikamente und Erkrankungen, Zuschuss zum Zahnersatz und den Datenstand.",
        "<b>Hinweise</b> mit Quelle: wann die nächste Auskunft zu erwarten ist, fehlende Zahnarzt-Kontrolle, Dosisänderungen, bald fällige Rezepte, lange Krankheitsfälle und zu den Zuzahlungen: Belastungsgrenze erreicht, Fristen für zu viel gezahlte Zuzahlungen, Vorauszahlung fürs nächste Jahr – mit Knopf zum Reiter „Zuzahlungen“. Die Zahl an der Überschrift zählt die offenen.",
        "<b>Abhaken (neu in 1.14):</b> Der Kreis links hakt einen Hinweis als erledigt ab (noch einmal tippen öffnet ihn wieder). Die Auswahl darunter hat alle Zustände wie „Zu tun“ im peBs Assistenten – <b>noch zu tun:</b> offen, zu prüfen, zu klären, wartet auf Antwort, später … (Tag wählen: morgen, in 3 Tagen, in 1 Woche, in 2 Wochen, in 1 Monat oder ein eigener Tag); <b>abschließen:</b> erledigt, nichts zu tun, nein – mache ich nicht, ignoriert. Danach steht oben „Rückgängig“.",
        "<b>Erledigt und Zurückgestellt (neu in 1.14):</b> Abgeschlossene Hinweise stehen zugeklappt unter „Erledigt“ (mit Zustand und Tag), zurückgestellte unter „Zurückgestellt“ (mit „kommt … wieder“ und „jetzt zurückholen“). Beide Balken klappen auf und zu, offen auch mit „… zuklappen“ am Ende; der Zustand lässt sich dort genauso ändern.",
        "<b>Details (neu in 1.14):</b> Gibt es zu einem Hinweis Dokumente, Buchungen oder offene Zahlungen, steht darunter „Details: …“. Aufgeklappt: Dokumente mit „Dokument anzeigen“ (gleich hier, mit Zoom, „Drucken“ und weiteren Seiten) und „In neuem Fenster“, Buchungen aus peBs Kontoauszüge mit Summe und Link „In peBs Kontoauszüge ansehen“, offene Rechnungen aus „Zu überweisen“ mit Link dorthin.",
        "Die Suche oben findet Medikament, Diagnose, ICD-Code, Arzt, Datum oder Betreff über alle Reiter.",
        "Unter jedem Hinweis: <b>Kopieren</b>, <b>Teilen</b>, <b>Als Aufgabe</b> und <b>Claude fragen</b> – mit dem Stand des Hinweises. Schreibst du Claude, dass es erledigt ist, hakt Claude den Hinweis ab; hakst du ihn selbst ab, schließen Claude-Fragen und Aufgaben dazu mit.",
      ],
      leistungen: [
        "Alle Zeilen der Auskünfte mit Datum, Bereich, Praxis und Fachrichtung, Diagnosen, Leistungen, Arzneimitteln und Kosten.",
        "Filter nach Bereich, Jahr und Quelle, dazu ein Textfilter. „CSV“ lädt die gefilterte Liste herunter, das Drucker-Symbol zeigt sie als Seiten und druckt sie direkt auf deinem Drucker (neu in 1.30, auch aus der App am Handy; braucht den peBs Assistenten ab 1.124). Gedruckt wird genau die Auswahl, die du gefiltert hast.",
        "„unsicher“ heißt: Die Zeile wurde über den Text statt über die Spalten gelesen – bei Bedarf in der PDF prüfen.",
      ],
      diagramme: [
        "Leistungen, Arztbesuche, Medikamente, Erkrankungen, Fachrichtungen, Krankheits- und Krankenhaustage, Kosten, Zuzahlungen, Kommunikation und das Bonusheft im Zeitverlauf.",
        "Antippen oder darüberfahren zeigt die Werte; unter jedem Diagramm steht dieselbe Auswertung als Tabelle zum Aufklappen.",
        "Die Diagramme folgen der Personenwahl oben.",
      ],
      erkrankungen: [
        "Je ICD-Kategorie: erste und letzte Diagnose, Quartale, Status (dauerhaft, mehrfach, einmalig, Verdacht), ob aktuell, behandelnde Ärzte und passende Medikamente – mit Link zur Erklärung auf gesund.bund.de.",
        "Darunter Anwendungen, die aus Medikamenten abgeleitet sind (wenn eine passende Diagnose fehlt), und ausgeschlossene Diagnosen.",
        "„Bearbeiten“: eigener Name, Notiz oder ausblenden.",
        "Eine Erkrankung aufklappen: darunter <b>Kopieren</b>, <b>Teilen</b>, <b>Als Aufgabe</b> und <b>Claude fragen</b> – z. B. „Was bedeutet diese Diagnose?“ an Claude.",
      ],
      medikamente: [
        "Je Mittel: Wirkstoff, Gruppe und übliche Anwendung (mit Quelle), erstes und letztes Rezept, Packungen, üblicher Abstand und das geschätzt nächste Rezept.",
        "<b>Dosisänderungen</b>: wann sich die Wirkstärke – mit Medikationsliste die Tagesdosis – geändert hat und um wie viel; ein Wechsel der Tablettenstärke bei gleicher Tagesdosis wird als solcher erkannt.",
        "„Bearbeiten“: Anwendung, Name, Notiz oder ausblenden.",
        "Ein Medikament aufklappen: darunter <b>Kopieren</b>, <b>Teilen</b>, <b>Als Aufgabe</b> und <b>Claude fragen</b> – z. B. als Aufgabe „Rezept holen“.",
      ],
      aerzte: [
        "Praxen, Zahnärzte, Krankenhäuser, Apotheken und Hilfsmittellieferanten mit Kontakten, Behandlungsfällen, Rezepten und Diagnosen.",
        "Die Fachrichtung kommt aus der Arztnummer.",
        "Eine Praxis aufklappen: darunter <b>Kopieren</b>, <b>Teilen</b>, <b>Als Aufgabe</b> und <b>Claude fragen</b>.",
      ],
      zahn: [
        "Die Kontrolle je Kalenderjahr als <b>Bonusheft-Kette</b>: seit wann lückenlos und wann zuletzt.",
        "Der Zuschuss zum Zahnersatz steht nach den Regeln bis Ende 2026 und ab 2027.",
        "Darunter die Zahnarzttermine je Jahr und die häufigsten Behandlungen.",
      ],
      krankmeldungen: [
        "Krankmeldungen aus Dokumenten (AU-Bescheinigungen, Listen von AU-Zeiten) oder von Hand eingetragen.",
        "Krankheitstage je Jahr als Kalender- und Arbeitstage (mit den Feiertagen des Bundeslands), Krankheitsfälle aus zusammenhängenden Krankmeldungen, der längste Fall und Hinweise zur 6-Wochen-Grenze.",
        "<b>Doppelte zählen einmal:</b> Dieselbe Krankmeldung aus mehreren Dokumenten – z. B. in Synology Drive und in Paperless abgelegt oder die Ausfertigungen für Arbeitgeber und Versicherte – ist bei gleicher Person und gleichem Zeitraum <b>eine</b> Bescheinigung; die weiteren Belege stehen darunter. Eine Kopie ohne Person zählt zur Person, die genau diesen Zeitraum hat. Überschneiden sich Bescheinigungen, zählt jeder Tag je Person nur einmal.",
        "<b>Zeitraum aus dem Dateinamen:</b> Steht im Namen ein Zeitraum („AU 2025-03-10 bis 2025-03-14“, „AU 2025-03-10 bis 14“ oder „10.03.2025 - 14.03.2025“), gilt er vor dem gelesenen Text; weicht der Text ab, steht das darunter. Ein einzelnes Datum im Namen ist oft nur der Zeitpunkt des Scans und zählt nicht.",
        "<b>Schreiben sind keine Krankmeldung:</b> Briefe über eine Krankmeldung, z. B. der Kasse zum Krankengeld (Anrede oder Titel wie „Informationen“, aber keine Felder des AU-Vordrucks), zählen nicht – sie stehen unter Kommunikation. Listen von AU-Zeiten der Kasse zählen weiter.",
        "Krankmeldungen ohne Person zählen nur bei „Alle“ – unter <b>Dokumente</b> einer Person zuordnen.",
        "Unter jeder Krankmeldung: <b>Kopieren</b>, <b>Teilen</b>, <b>Als Aufgabe</b> und <b>Claude fragen</b>.",
      ],
      zuzahlung: [
        "<b>Kurz erklärt (neu in 1.10.1):</b> Zugeklappt oben im Reiter steht, wie die Zuzahlungsbefreiung funktioniert – welche Summen gebildet werden, die Freibeträge je Jahr (2021–2027), was zählt, was die Krankenkasse braucht, Fristen, Vorauszahlung und die Änderungen ab 2027, jeweils mit Quelle.",
        "<b>Neu in 1.10.0:</b> Der Reiter rechnet je Kalenderjahr die <b>Belastungsgrenze</b> für den ganzen Haushalt aus und vergleicht sie mit den Zuzahlungen. Er zeigt immer alle Personen – die Grenze gilt für den Haushalt.",
        "<b>So wird gerechnet:</b> Bruttoeinnahmen aller im Haushalt minus Freibeträge (Ehe- oder Lebenspartner 15 % der Bezugsgröße, jeder weitere Angehörige 10 %, jedes Kind der steuerliche Kinderfreibetrag), davon 2 % – 1 %, wenn jemand im Haushalt schwerwiegend chronisch krank ist. Die Tabelle „So wird gerechnet“ zeigt jeden Schritt mit Quelle; die Werte je Jahr (2021–2027) sind hinterlegt.",
        "<b>Eintragen:</b> Unter „Haushalt und Einnahmen“ je Jahr die Bruttoeinnahmen (mehrere Zeilen, die Integration zählt zusammen), Partner, Kinder, weitere Angehörige und „chronisch krank“. Ein Jahr ohne eigene Angaben übernimmt den Haushalt vom nächsten eingetragenen Jahr und die Einnahmen vom Vorjahr – als Schätzung gekennzeichnet; Speichern macht daraus eigene Angaben.",
        "<b>Zuzahlungen</b> kommen aus den Kassendaten (Patientenquittung: Zuzahlung bzw. Eigenanteil je Leistung) und aus eigenen Belegen („Beleg eintragen“). Steht ein Beleg mit gleichem Betrag höchstens 7 Tage daneben auch in den Kassendaten (gleiche Person oder ohne), zählt er einmal. Je Jahr wählbar: beides, nur Kassendaten (z. B. vollständige Patientenquittung) oder nur eigene Belege (z. B. Jahresaufstellung der Apotheke).",
        "<b>Beleg ausrechnen:</b> Betrag laut Quittung eintragen – oder leer lassen und Preis bzw. Tage angeben; dann rechnet die Integration die gesetzliche Zuzahlung nach den Regeln des Jahres aus (ab 2027 höhere Mindest- und Höchstbeträge). Solche Belege tragen „ausgerechnet“.",
        "<b>Was nicht zählt</b> (Eigenanteil beim Zahnersatz, Beträge zu ambulanter Behandlung), steht grau mit dem Grund unter „Alle Einträge“.",
        "<b>Antrag und Fristen:</b> Den Stand je Jahr festhalten (beantragt, befreit, erstattet, Vorauszahlung) – dann verschwinden die Hinweise in der Übersicht. Zu viel gezahlte Zuzahlungen erstattet die Kasse bis vier Jahre nach Jahresende; die Kachel „Frist“ zeigt das Datum.",
        "<b>Vorauszahlung:</b> Ab September steht das kommende Jahr mit einer Schätzung aus dem laufenden da (für 2027 mit bis zu +50 %). Liegt sie über der geschätzten Grenze, kommt ein Hinweis.",
        "Unter „So wird gerechnet“: <b>Kopieren</b>, <b>Teilen</b>, <b>Als Aufgabe</b> und <b>Claude fragen</b> – z. B. die Rechnung für den Antrag kopieren oder als Aufgabe „Antrag Zuzahlungsbefreiung stellen“ anlegen.",
      ],
      kommunikation: [
        "Mails von und an die Kasse, Nachrichten im Online-Postfach, Schreiben aus Paperless und eigene Einträge – je mit Datum, Richtung, Weg und Grund.",
        "Filter nach Richtung, Grund, Weg und Jahr, dazu ein Textfilter; „Eintrag hinzufügen“ für Telefonate oder Gespräche.",
        "Unter jedem Eintrag: <b>Kopieren</b>, <b>Teilen</b>, <b>Als Aufgabe</b> und <b>Claude fragen</b>.",
      ],
      dokumente: [
        this._assistentDa() ? "Hochladen läuft über den peBs Assistent („Hochladen“ springt dorthin, mit Link zurück): Nach der Texterkennung bekommt diese Integration die Datei sofort. Die Person wird erkannt; falsch erkannt? Unten am Dokument zuordnen." : "Hochladen per Ziehen und Ablegen oder „Datei wählen“; die Person wird erkannt oder gewählt.",
        "Die Quellen (Ordner, Paperless, Synology Drive, Postfach) stehen mit ihrem Stand da. Je Dokument siehst du, was erkannt wurde, und kannst es einer Person zuordnen oder entfernen.",
        "Hochgeladene Dateien schickt „an Paperless“ auf Wunsch zusätzlich dorthin.",
        "Unter jedem Dokument: <b>Kopieren</b>, <b>Teilen</b>, <b>Als Aufgabe</b> und <b>Claude fragen</b>.",
      ],
      personen: [
        "Personen erkennt die Integration an der Versichertennummer in der Leistungsauskunft; Krankmeldungen, Mails und Schreiben ohne Nummer über den Vornamen.",
        "Personen lassen sich anlegen, umbenennen, mit einer Person in Home Assistant verknüpfen und zusammenführen.",
      ],
    };
    const dazu = tab === "zuzahlung" ? this._zzErklaert() : tab === "dokumente" ? this._woherHtml() : "";
    return (texte[tab] ? this._hilfe(`tab:${tab}`, titel, texte[tab]) : "") + dazu;
  }

  _fokusMerken() {
    const el = this.shadowRoot.activeElement;
    if (!el || !el.dataset?.fokus) return null;
    return { id: el.dataset.fokus, start: el.selectionStart, ende: el.selectionEnd };
  }

  _fokusZurueck(f) {
    if (!f) return;
    const el = this.shadowRoot.querySelector(`[data-fokus="${CSS.escape(f.id)}"]`);
    if (!el) return;
    PebsFeld.setzen(this.shadowRoot, el, f.start, f.ende);
  }

  _willkommen() {
    return `<div class="willkommen">
      <ha-icon icon="mdi:file-document-plus-outline"></ha-icon>
      <h3>Noch keine Leistungsdaten</h3>
      <p>Die Leistungsauskunft der Krankenkasse liegt in der App der elektronischen Patientenakte (ePA). Dort als PDF herunterladen und hier hochladen – oder in Paperless, Synology Drive oder als Mail-Anhang ablegen; die Integration findet sie beim nächsten Durchlauf.</p>
      <div class="knoepfe mitte"><button class="knopf" data-aktion="zu-hochladen"><ha-icon icon="mdi:upload"></ha-icon><span>PDF hochladen</span></button>
      <button class="knopf flach" data-aktion="aktualisieren" data-pebs-ak><ha-icon icon="mdi:refresh"></ha-icon><span>Quellen jetzt durchsuchen</span></button></div>
      <p class="klein">Krankmeldungen (AU) und Schreiben der Kasse werden ebenfalls erkannt. Weitere Personen lassen sich unter „Personen“ anlegen.</p>
    </div>`;
  }

  _verdrahten() {
    const root = this.shadowRoot;
    root.querySelectorAll(".tab[data-tab]").forEach((b) => b.addEventListener("click", () => { this._tab = b.dataset.tab; PebsEinblenden.fuer(this).leeren(); this._render(); }));
    root.querySelectorAll("[data-person]").forEach((b) => b.addEventListener("click", () => { this._person = b.dataset.person; this._filter.seiten = 1; this._render(); }));
    root.querySelectorAll("[data-aktion]").forEach((b) => {
      b.addEventListener("click", (ev) => { ev.stopPropagation(); this._aktion(b, ev); });
      if (b.tagName !== "BUTTON" && b.tagName !== "A") b.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); this._aktion(b, ev); } });
    });
    root.querySelectorAll("form[data-form]").forEach((f) => f.addEventListener("submit", (ev) => { ev.preventDefault(); this._formular(f, ev.submitter); }));
    root.querySelectorAll("details[data-zz]").forEach((d) => d.addEventListener("toggle", () => this._zzOffen.set(d.dataset.zz, d.open)));
    // ab 1.14.0: Zustand eines Hinweises (wie „Zu tun“ im peBs Assistenten) und eigener Tag für „später“
    root.querySelectorAll("select.st-wahl[data-hinweis]").forEach((el) => el.addEventListener("change", () => this._hStatusWahl(el)));
    root.querySelectorAll('input[name="h-spaeter-datum"]').forEach((el) => ["input", "change"].forEach((art) => el.addEventListener(art, () => { if (this._hSpaeter) this._hSpaeter.tag = el.value; })));
    root.querySelectorAll("[data-filter]").forEach((s) => {
      if (s._verdrahtet) return; // Suchfeld, das beim Neuzeichnen stehen blieb (PebsFeld)
      s._verdrahtet = true;
      const [gruppe, feld] = s.dataset.filter.split(".");
      const setzen = () => { this[gruppe][feld] = s.type === "checkbox" ? s.checked : s.value; if (gruppe === "_filter" && feld !== "seiten") this._filter.seiten = 1; this._render(); };
      if (s.tagName === "INPUT" && s.type !== "checkbox") s.addEventListener("input", () => { clearTimeout(this._ft); this._ft = setTimeout(setzen, 350); });
      else s.addEventListener("change", setzen);
    });
    const suche = root.querySelector("input.suche");
    if (suche && !suche._verdrahtet) {
      suche._verdrahtet = true;
      suche.addEventListener("input", () => {
        clearTimeout(this._st);
        this._st = setTimeout(() => {
          this._suche = suche.value.trim();
          const ziel = root.querySelector(".suchergebnis");
          ziel.innerHTML = this._suche ? this._suchergebnis() : "";
          ziel.querySelectorAll("[data-aktion]").forEach((b) => b.addEventListener("click", (ev) => { ev.stopPropagation(); this._aktion(b, ev); }));
          const x = root.querySelector(".suchzeile .x");
          if (!!x !== !!this._suche) this._render();
        }, 250);
      });
    }
    this._hochladenVerdrahten();
    const tip = root.querySelector(".tooltip");
    const zeigen = (el, x, y) => {
      const karte = root.querySelector("ha-card").getBoundingClientRect();
      tip.innerHTML = el.dataset.tip;
      tip.hidden = false;
      tip.style.left = `${Math.max(4, Math.min(x - karte.left + 14, karte.width - 250))}px`;
      tip.style.top = `${y - karte.top + 14}px`;
    };
    root.querySelectorAll("[data-tip]").forEach((el) => {
      el.addEventListener("pointermove", (ev) => zeigen(el, ev.clientX, ev.clientY));
      el.addEventListener("pointerleave", () => { tip.hidden = true; });
      el.addEventListener("focus", () => { const r = el.getBoundingClientRect(); zeigen(el, r.left + r.width / 2, r.top + r.height / 2); });
      el.addEventListener("blur", () => { tip.hidden = true; });
    });
  }

  _hochladenVerdrahten() {
    const zone = this.shadowRoot.querySelector(".ablage");
    if (!zone) return;
    const input = zone.querySelector("input[type=file]");
    zone.addEventListener("dragover", (ev) => { ev.preventDefault(); zone.classList.add("ueber"); });
    zone.addEventListener("dragleave", () => zone.classList.remove("ueber"));
    zone.addEventListener("drop", (ev) => {
      ev.preventDefault();
      zone.classList.remove("ueber");
      const dateien = [...(ev.dataTransfer?.files || [])];
      if (this._assistentDa()) this._zumAssistenten(dateien);
      else this._hochladen(dateien);
    });
    input?.addEventListener("change", () => this._hochladen([...(input.files || [])]));
  }

  /* peBs Assistent eingerichtet und seine Karte geladen? Dann wird dort hochgeladen (zentraler Posteingang). */
  _assistentDa() {
    return !this._assistentAus && !!(window.pebsAssistent && this._hass?.services?.pebs_assistent);
  }

  /* In den Upload des Assistenten springen (mit Link zurück); abgelegte Dateien gehen mit. Geht das nicht (keine
     Karte des Assistenten auf einem Dashboard, nicht freigegeben), bleibt es beim eigenen Upload. */
  async _zumAssistenten(dateien = []) {
    let ok = false;
    try {
      ok = await window.pebsAssistent.oeffnen(this._hass, {
        ansicht: "hochladen", ziel: "krankenkasse", titel: "Unterlagen der Krankenkasse hochladen",
        zurueck: location.pathname + location.search, zurueckText: "Zurück zu den Krankenkassenleistungen",
        herkunft: "Krankenkassenleistungen", dateien,
      });
    } catch (_err) {
      ok = false;
    }
    if (ok) return;
    this._assistentAus = true;
    this._meldung("peBs Assistent nicht erreichbar – hier hochladen.");
    this._tab = "dokumente";
    this._render();
    PebsPosition.zeigen(this.shadowRoot.querySelector(".ablage"), { ganz: true });
    if (dateien.length) this._hochladen(dateien);
  }

  async _hochladen(dateien) {
    if (!dateien.length) return;
    const person = this.shadowRoot.querySelector("select[name=hochladen_person]")?.value || "";
    const url = this._d?.einstellungen?.hochladen_url || `/api/${DOMAIN}/hochladen`;
    const ausgabe = this.shadowRoot.querySelector(".hochgeladen");
    for (const datei of dateien) {
      if (ausgabe) ausgabe.innerHTML += `<div>⏳ ${esc(datei.name)} …</div>`;
      const form = new FormData();
      form.append("datei", datei, datei.name);
      if (person) form.append("person", person);
      let text;
      try {
        const antwort = this._hass.fetchWithAuth
          ? await this._hass.fetchWithAuth(url, { method: "POST", body: form })
          : await fetch(url, { method: "POST", body: form, headers: { Authorization: `Bearer ${this._hass.auth.data.access_token}` } });
        const r = await antwort.json();
        text = r.ok
          ? `✓ ${esc(r.datei)}: ${esc(r.art)} – ${r.zeilen} Leistungen${r.krankmeldungen ? `, ${r.krankmeldungen} Krankmeldung(en)` : ""}${(r.hinweise || []).length ? ` · ${esc(r.hinweise.join(" "))}` : ""}`
          : `✗ ${esc(datei.name)}: ${esc(r.fehler || "Fehler")}`;
      } catch (err) {
        text = `✗ ${esc(datei.name)}: ${esc(err?.message || err)}`;
      }
      if (ausgabe) ausgabe.innerHTML += `<div>${text}</div>`;
    }
    this._ladenBald();
  }

  async _aktion(el) {
    const a = el.dataset.aktion;
    const id = el.dataset.id;
    if (a === "berater") { await this._zumBerater(el.dataset.id, el.dataset.gruppe || "hinweise"); return; } // ab 1.21.0
    if (a && a.startsWith("h-")) { await this._hAktion(a, el); return; } // ab 1.14.0: Hinweise abhaken
    if (a === "aktualisieren") {
      // Animierter Knopf: ⟳ dreht sich, bis Ordner, Paperless, Drive und Mails durchsucht sind, danach ✓ bzw. Grund
      return PebsAktualisieren.anbinden(this.shadowRoot).aktualisieren(el, async () => {
        const r = await this._dienst("aktualisieren", {});
        if (!r) return this._letzterFehler || false;
        if (r.status) this._meldung(`Fertig: ${r.dokumente ?? 0} Dokumente, ${r.leistungen ?? 0} Leistungen${(r.meldungen || []).length ? ` – ${r.meldungen.join("; ")}` : ""}.`);
        return r.status === "fehler" ? (r.meldungen || [])[0] || false : true;
      });
    }
    if (a === "zu-hochladen") {
      if (this._assistentDa()) { this._zumAssistenten(); return; }
      this._tab = "dokumente"; this._render(); PebsPosition.zeigen(this.shadowRoot.querySelector(".ablage"), { ganz: true }); return;
    }
    if (a === "suche-leeren") { this._suche = ""; this._render(); return; }
    if (a === "aufklappen") { if (this._offen.has(id)) this._offen.delete(id); else this._offen.add(id); this._render(); return; }
    if (a === "mehr") { this._filter.seiten += 1; this._render(); return; }
    if (a === "gehe") { // ab 1.31.0: öffnet sich an Ort und Stelle statt im anderen Reiter
      const d = { ...el.dataset };
      return PebsEinblenden.fuer(this).umschalten(el, () => this._einInhalt(d));
    }
    if (a === "datei-oeffnen") {
      try {
        const r = await this._hass.callWS({ type: "auth/sign_path", path: `/api/${DOMAIN}/datei/${encodeURIComponent(el.dataset.name)}`, expires: 3600 });
        window.open(r.path, "_blank", "noopener");
      } catch (err) { this._meldung(`Fehler: ${err?.message || err}`); }
      return;
    }
    if (a === "dok-aus") { await this._dienst("dokument_entfernen", { dokument: el.dataset.dok, ausblenden: el.dataset.wert === "1" }); return; }
    if (a === "an-paperless") {
      const r = await this._dienst("an_paperless_senden", { dokument: el.dataset.dok });
      if (r) this._meldung(r.ok ? "An Paperless gesendet – Paperless verarbeitet die Datei jetzt." : `Nicht gesendet: ${r.fehler}`);
      return;
    }
    if (a === "dok-person") {
      const sel = this.shadowRoot.querySelector(`select[data-dokperson="${CSS.escape(el.dataset.dok)}"]`);
      await this._dienst("dokument_zuordnen", { dokument: el.dataset.dok, person: sel?.value || "" });
      return;
    }
    if (a === "km-loeschen") { if (confirm("Eigene Krankmeldung löschen?")) await this._dienst("krankmeldung_loeschen", { id }); return; }
    if (a === "komm-loeschen") { if (confirm("Eigenen Eintrag löschen?")) await this._dienst("kommunikation_loeschen", { id }); return; }
    if (a === "person-loeschen") { if (confirm("Eigene Angaben dieser Person löschen?")) await this._dienst("person_speichern", { person: id, loeschen: true }); return; }
    if (a === "zz-jahr") { this._zjahr = Number(el.dataset.jahr); this._zzBearbeiten = null; this._render(); return; }
    if (a === "zz-jahr-loeschen") {
      if (confirm(`Alle eigenen Angaben für ${el.dataset.jahr} löschen (Einnahmen, Haushalt, Antrag)? Die Belege bleiben.`)) await this._dienst("zuzahlung_jahr_speichern", { jahr: Number(el.dataset.jahr), loeschen: true });
      return;
    }
    if (a === "zz-beleg-bearbeiten") {
      this._zzBearbeiten = id; this._zzOffen.set("beleg", true); this._render();
      PebsPosition.zeigen(this.shadowRoot.querySelector('details[data-zz="beleg"]'), { ganz: true });
      return;
    }
    if (a === "zz-beleg-abbrechen") { this._zzBearbeiten = null; this._render(); return; }
    if (a === "zz-beleg-loeschen") {
      if (confirm("Eigenen Beleg löschen?")) { if (this._zzBearbeiten === id) this._zzBearbeiten = null; await this._dienst("zuzahlung_beleg_loeschen", { id }); }
      return;
    }
    if (a === "csv") { this._csv(); return; }
    if (a === "drucken") { this._drucken(); return; }
  }

  // Speichern zeigt am Knopf „Wird gespeichert …“, dann „✓ Gespeichert“ oder „✗ Nicht gespeichert“ mit Grund
  async _formular(f, knopf) {
    return this._sp.speichern(knopf || f.querySelector('[type="submit"]'), () => this._formularSpeichern(f));
  }

  // Ergebnis: true = gespeichert, Text = nicht gespeichert (mit Grund), false = Fehler (steht in der Meldung)
  async _formularSpeichern(f) {
    const art = f.dataset.form;
    const w = (n) => { const el = f.querySelector(`[name="${n}"]`); if (!el) return undefined; return el.type === "checkbox" ? el.checked : el.value.trim(); };
    const fehlt = (text) => { this._meldung(text); return text; };
    const speichern = async (dienst, daten, text, danach) => {
      this._letzterFehler = "";
      if (await this._dienst(dienst, daten)) { this._meldung(text); danach?.(); return true; }
      return this._letzterFehler || false;
    };
    if (art === "medikament") {
      return speichern("medikament_speichern", { medikament: f.dataset.id, anwendung: w("anwendung") || "", gruppe_name: w("gruppe_name") || "", icd: w("icd") || "", notiz: w("notiz") || "", ausgeblendet: !!w("ausgeblendet") }, "Gespeichert.");
    }
    if (art === "erkrankung") {
      return speichern("erkrankung_speichern", { person: f.dataset.person, icd: f.dataset.id, name: w("name") || "", notiz: w("notiz") || "", ausgeblendet: !!w("ausgeblendet") }, "Gespeichert.");
    }
    if (art === "krankmeldung") {
      if (!w("von")) return fehlt("Bitte den ersten Tag angeben.");
      const daten = { von: w("von"), art: w("art") || "erst", arbeitsunfall: !!w("arbeitsunfall") };
      for (const n of ["bis", "diagnose", "notiz", "person"]) if (w(n)) daten[n] = w(n);
      if (f.dataset.id) daten.id = f.dataset.id;
      return speichern("krankmeldung_speichern", daten, "Krankmeldung gespeichert.", () => f.reset());
    }
    if (art === "kommunikation") {
      if (!w("datum")) return fehlt("Bitte ein Datum angeben.");
      const daten = { datum: w("datum"), richtung: w("richtung") || "ausgang", kanal: w("kanal") || "telefon" };
      for (const n of ["grund", "betreff", "notiz", "person"]) if (w(n)) daten[n] = w(n);
      return speichern("kommunikation_speichern", daten, "Eintrag gespeichert.", () => f.reset());
    }
    if (art === "zz-jahr") {
      const jahr = Number(f.dataset.id);
      const einnahmen = [];
      for (const feld of f.querySelectorAll('input[name^="e_betrag_"]')) {
        const nr = feld.name.slice("e_betrag_".length);
        const roh = feld.value.trim();
        const name = w(`e_name_${nr}`) || "";
        if (!roh) { if (name) return fehlt(`Bei „${name}“ fehlt der Betrag.`); continue; }
        const betrag = zahlLesen(roh);
        if (!(betrag >= 0)) return fehlt(`„${roh}“ ist kein Betrag.`);
        if (betrag > 0) einnahmen.push({ name: name || "Einnahmen", betrag: Math.round(betrag * 100) / 100 });
      }
      const erstattet = w("erstattet") ? zahlLesen(w("erstattet")) : null;
      if (erstattet !== null && !(erstattet >= 0)) return fehlt("Der erstattete Betrag ist keine Zahl.");
      const anzahl = (n) => Math.max(0, Math.min(20, Math.round(Number(w(n)) || 0)));
      return speichern("zuzahlung_jahr_speichern", {
        jahr, einnahmen, partner: !!w("partner"), kinder: anzahl("kinder"), weitere: anzahl("weitere"), chronisch: !!w("chronisch"),
        quelle: w("quelle") || "beides", antrag: w("antrag") || "offen", antrag_datum: w("antrag_datum") || "", erstattet, notiz: w("notiz") || "",
      }, `Angaben für ${jahr} gespeichert.`);
    }
    if (art === "zz-beleg") {
      if (!w("datum")) return fehlt("Bitte das Datum angeben.");
      const daten = { datum: w("datum"), art: w("art") || "arznei" };
      for (const [feld, text] of [["betrag", "Die Zuzahlung"], ["preis", "Der Preis"]]) {
        if (!w(feld)) continue;
        const x = zahlLesen(w(feld));
        if (!(x >= 0)) return fehlt(`${text} ist keine Zahl.`);
        if (x > 0) daten[feld] = Math.round(x * 100) / 100;
      }
      const tg = Math.round(Number(w("tage")) || 0);
      if (tg > 0) daten.tage = tg;
      if (!daten.betrag && !daten.preis && !daten.tage) return fehlt("Bitte die Zuzahlung laut Quittung angeben – oder Preis bzw. Tage zum Ausrechnen.");
      for (const n of ["person", "ort", "notiz"]) if (w(n)) daten[n] = w(n);
      if (f.dataset.id) daten.id = f.dataset.id;
      this._letzterFehler = "";
      const r = await this._dienst("zuzahlung_beleg_speichern", daten);
      if (!r) return this._letzterFehler || false;
      this._meldung(r.berechnet ? `Beleg gespeichert – Zuzahlung ausgerechnet: ${eur(r.betrag)}.` : "Beleg gespeichert.");
      if (f.dataset.id) this._zzBearbeiten = null; else f.reset();
      return true;
    }
    if (art === "person") {
      const daten = {};
      if (f.dataset.id) daten.person = f.dataset.id;
      for (const n of ["name", "person_entity", "farbe", "notiz", "kasse"]) { const v = w(n); if (v !== undefined) daten[n] = v || ""; }
      const ziel = w("zusammenfuehren_in");
      if (ziel !== undefined) daten.zusammenfuehren_in = ziel || "";
      if (!f.dataset.id && !daten.name) return fehlt("Bitte einen Namen angeben.");
      return speichern("person_speichern", daten, f.dataset.id ? "Gespeichert." : "Person angelegt.");
    }
    return undefined;
  }

  // ------------------------------------------------------------------ Bausteine

  _kachel(titel, wert, unter = "", icon = "", aktion = "") {
    return `<div class="kachel${aktion ? " klickbar" : ""}"${aktion}>${icon ? `<ha-icon icon="${icon}"></ha-icon>` : ""}<div class="k-titel">${esc(titel)}</div><div class="k-wert">${wert}</div>${unter ? `<div class="k-unter">${unter}</div>` : ""}</div>`;
  }

  _chip(text, icon = "", klasse = "") {
    return `<span class="chip ${klasse}">${icon ? `<ha-icon icon="${icon}"></ha-icon>` : ""}${esc(text)}</span>`;
  }

  _bChip(b) { return `<span class="bchip"><i style="background:${this._bFarbe(b)}"></i><ha-icon icon="${this._bIcon(b)}"></ha-icon>${esc(this._bName(b, true))}</span>`; }

  _status(art, text, icon) {
    const f = { gut: STATUS.gut, pruefen: STATUS.ernst, warnung: STATUS.warnung, kritisch: STATUS.kritisch, info: "var(--ink2)" }[art] || "var(--ink2)";
    return `<span class="status" style="--f:${f}"><ha-icon icon="${icon}"></ha-icon>${esc(text)}</span>`;
  }

  _legende(eintraege, linie = false) {
    return `<div class="legende">${eintraege.map(([name, farbe]) => `<span><i class="${linie ? "linie" : ""}" style="background:${farbe}"></i>${esc(name)}</span>`).join("")}</div>`;
  }

  _tabelle(kopf, zeilen, titel = "Tabelle") {
    if (!zeilen.length) return "";
    return `<details class="tabelle"><summary>${esc(titel)}</summary><div class="tab-scroll"><table><thead><tr>${kopf.map((k, i) => `<th class="${i ? "zahl" : ""}">${esc(k)}</th>`).join("")}</tr></thead><tbody>${zeilen.map((z) => `<tr>${z.map((x, i) => `<td class="${i ? "zahl" : ""}">${x}</td>`).join("")}</tr>`).join("")}</tbody></table></div></details>`;
  }

  _karte(titel, inhalt, unter = "", anker = "", voll = false) {
    if (!inhalt) return "";
    return `<section class="diagrammkarte${voll ? " voll" : ""}"${anker ? ` data-anker="${esc(anker)}"` : ""}><h4>${esc(titel)}</h4>${unter ? `<div class="klein">${unter}</div>` : ""}${inhalt}</section>`;
  }

  get _w() { return Math.max(260, Math.min(this._breite - 36, 1100)); }
  get _wHalb() { return this._breite > 900 ? Math.floor((this._w - 16) / 2) : this._w; }

  _achse(max) {
    if (!max || max <= 0) return { max: 1, schritte: [0, 1] };
    const roh = max / 4;
    const p = 10 ** Math.floor(Math.log10(roh));
    const s = (p >= 10 ? [1, 2, 2.5, 5, 10] : [1, 2, 5, 10]).map((x) => x * p).find((x) => x >= roh) || roh;
    const schritt = max <= 4 ? 1 : s;
    const oben = Math.ceil(max / schritt) * schritt;
    const schritte = [];
    for (let v = 0; v <= oben + 1e-9; v += schritt) schritte.push(v);
    return { max: oben, schritte };
  }

  /** Säulen (gestapelt). reihen: [{name, farbe, werte[]}]; fmt formatiert Werte. */
  _saeulen({ labels, reihen, breite = this._w, hoehe = 220, fmt = (v) => fmtZahl(v, 1), achsFmt = null, summeZeigen = true, tipZusatz = null }) {
    const W = breite; const links = 44; const rechts = 8; const oben = 18; const unten = 26;
    const H = hoehe; const ih = H - oben - unten; const iw = W - links - rechts;
    const summen = labels.map((_, i) => reihen.reduce((a, r) => a + (r.werte[i] || 0), 0));
    if (!summen.some((x) => x > 0)) return `<div class="leer klein">Keine Werte</div>`;
    const ax = this._achse(Math.max(...summen, 0));
    const band = iw / Math.max(labels.length, 1);
    const bw = Math.max(3, Math.min(24, band * 0.62));
    const y = (v) => oben + ih - (v / ax.max) * ih;
    const af = achsFmt || fmt;
    let s = `<svg class="diagramm" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img">`;
    for (const t of ax.schritte) s += `<line x1="${links}" x2="${W - rechts}" y1="${y(t)}" y2="${y(t)}" class="gitter"/><text x="${links - 6}" y="${y(t) + 4}" class="achse" text-anchor="end">${esc(af(t))}</text>`;
    s += `<line x1="${links}" x2="${W - rechts}" y1="${y(0)}" y2="${y(0)}" class="basis"/>`;
    const labelSchritt = Math.ceil(labels.length / Math.max(1, Math.floor(iw / 44)));
    const wertSchritt = band < 34 ? Math.ceil(34 / band) : 1;
    let maxI = 0;
    summen.forEach((v, i) => { if (v > summen[maxI]) maxI = i; });
    labels.forEach((lab, i) => {
      const x = links + band * i + (band - bw) / 2;
      let basis = 0;
      const sichtbar = reihen.filter((r) => (r.werte[i] || 0) > 0);
      sichtbar.forEach((r, j) => {
        const v = r.werte[i] || 0;
        const luecke = j > 0 ? 2 : 0;
        const y0 = y(basis) - luecke; const y1 = y(basis + v);
        const h = Math.max(0, y0 - y1);
        const oberstes = j === sichtbar.length - 1;
        if (oberstes && h > 4) {
          const r4 = Math.min(4, bw / 2);
          s += `<path d="M${x},${y0} V${y1 + r4} Q${x},${y1} ${x + r4},${y1} H${x + bw - r4} Q${x + bw},${y1} ${x + bw},${y1 + r4} V${y0} Z" fill="${r.farbe}"/>`;
        } else if (h > 0) {
          s += `<rect x="${x}" y="${y1}" width="${bw}" height="${h}" fill="${r.farbe}"/>`;
        }
        basis += v;
      });
      const beschriften = summeZeigen && summen[i] > 0 && (i % wertSchritt === 0 || i === maxI) && (labels.length <= 16 || i === maxI || i === labels.length - 1);
      if (beschriften) s += `<text x="${x + bw / 2}" y="${y(summen[i]) - 5}" class="wert" text-anchor="middle">${esc(fmt(summen[i]))}</text>`;
      if (i % labelSchritt === 0) s += `<text x="${x + bw / 2}" y="${H - 8}" class="achse" text-anchor="middle">${esc(lab)}</text>`;
      const zeilen = sichtbar.slice().reverse().map((r) => `<div class="tz"><i style="background:${r.farbe}"></i><b>${esc(fmt(r.werte[i]))}</b> ${esc(r.name)}</div>`).join("");
      const tip = `<div class="tk">${esc(lab)}</div>${zeilen}${reihen.length > 1 ? `<div class="tz summe"><b>${esc(fmt(summen[i]))}</b> zusammen</div>` : ""}${tipZusatz ? tipZusatz(i) : ""}`;
      s += `<rect x="${links + band * i}" y="${oben}" width="${band}" height="${ih}" fill="transparent" tabindex="0" data-tip="${esc(tip)}"/>`;
    });
    return s + "</svg>";
  }

  /** Waagerechte Balken, nach Größe sortiert übergeben. zeilen: [{name, wert, farbe?, tip?}] */
  _balken(zeilen, { breite = this._w, fmt = (v) => fmtZahl(v, 1), nameBreite = 170, max = null } = {}) {
    if (!zeilen.length) return `<div class="leer klein">Keine Werte</div>`;
    const W = breite; const zh = 28; const H = zeilen.length * zh + 6;
    const links = Math.min(nameBreite, W * 0.45); const rechts = 56;
    const m = max || Math.max(...zeilen.map((z) => z.wert), 1);
    const iw = W - links - rechts;
    let s = `<svg class="diagramm" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img">`;
    zeilen.forEach((z, i) => {
      const y = 3 + i * zh; const bh = 16; const b = Math.max(2, (z.wert / m) * iw);
      const name = z.name.length > 30 ? `${z.name.slice(0, 29)}…` : z.name;
      const f = z.farbe || this._farben[0];
      s += `<text x="${links - 8}" y="${y + bh / 2 + 6}" class="achse" text-anchor="end">${esc(name)}</text>`;
      if (b > 4) s += `<path d="M${links},${y + 4} H${links + b - 4} Q${links + b},${y + 4} ${links + b},${y + 8} V${y + bh} Q${links + b},${y + bh + 4} ${links + b - 4},${y + bh + 4} H${links} Z" fill="${f}"/>`;
      else s += `<rect x="${links}" y="${y + 4}" width="${b}" height="${bh}" fill="${f}"/>`;
      s += `<text x="${links + b + 6}" y="${y + bh / 2 + 6}" class="wert">${esc(fmt(z.wert))}</text>`;
      s += `<rect x="0" y="${y}" width="${W}" height="${zh}" fill="transparent" tabindex="0" data-tip="${esc(z.tip || `<div class="tk">${esc(z.name)}</div><div class="tz"><b>${esc(fmt(z.wert))}</b></div>`)}"/>`;
    });
    return s + "</svg>";
  }

  /** Linien über die Zeit. reihen: [{name, farbe, punkte:[{datum, wert, text}]}]; stufen = Treppenlinie */
  _linien({ reihen, breite = this._w, hoehe = 200, einheit = "", stufen = false, nullBasis = true }) {
    const alle = reihen.flatMap((r) => r.punkte);
    if (!alle.length) return "";
    const W = breite; const links = 52; const rechts = 14; const oben = 14; const unten = 26;
    const H = hoehe; const ih = H - oben - unten; const iw = W - links - rechts;
    const t = (p) => new Date(p.datum).getTime();
    let t0 = Math.min(...alle.map(t)); let t1 = Math.max(...alle.map(t));
    if (t1 - t0 < 86400000 * 60) { t0 -= 86400000 * 30; t1 += 86400000 * 30; }
    const hi = Math.max(...alle.map((p) => p.wert));
    const lo = nullBasis ? 0 : Math.min(...alle.map((p) => p.wert));
    const ax = this._achse(Math.max(hi - lo, 1));
    const yv = (v) => oben + ih - ((v - lo) / ax.max) * ih;
    const xt = (ms) => links + ((ms - t0) / Math.max(t1 - t0, 1)) * iw;
    let s = `<svg class="diagramm" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img">`;
    for (const st of ax.schritte) s += `<line x1="${links}" x2="${W - rechts}" y1="${yv(lo + st)}" y2="${yv(lo + st)}" class="gitter"/><text x="${links - 6}" y="${yv(lo + st) + 4}" class="achse" text-anchor="end">${esc(fmtZahl(lo + st, 1))}${esc(einheit)}</text>`;
    const j0 = new Date(t0).getFullYear(); const j1 = new Date(t1).getFullYear();
    const jSchritt = Math.max(1, Math.ceil((j1 - j0 + 1) / Math.max(1, Math.floor(iw / 50))));
    for (let j = j0; j <= j1 + 1; j += 1) {
      const ms = new Date(`${j}-01-01`).getTime();
      if (ms < t0 || ms > t1) continue;
      s += `<line x1="${xt(ms)}" x2="${xt(ms)}" y1="${oben}" y2="${oben + ih}" class="gitter"/>`;
      if ((j - j0) % jSchritt === 0) s += `<text x="${xt(ms)}" y="${H - 8}" class="achse" text-anchor="middle">${j}</text>`;
    }
    s += `<line x1="${links}" x2="${W - rechts}" y1="${yv(lo)}" y2="${yv(lo)}" class="basis"/>`;
    reihen.forEach((r) => {
      const pk = r.punkte.slice().sort((a, b) => t(a) - t(b));
      if (pk.length > 1) {
        let pfad = "";
        pk.forEach((p, i) => {
          if (!i) pfad += `M${xt(t(p))},${yv(p.wert)}`;
          else if (stufen) pfad += ` H${xt(t(p))} V${yv(p.wert)}`;
          else pfad += ` L${xt(t(p))},${yv(p.wert)}`;
        });
        s += `<path d="${pfad}" fill="none" stroke="${r.farbe}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
      }
      pk.forEach((p) => {
        s += `<circle cx="${xt(t(p))}" cy="${yv(p.wert)}" r="4.5" fill="${r.farbe}" class="ring"/>`;
        s += `<circle cx="${xt(t(p))}" cy="${yv(p.wert)}" r="12" fill="transparent" tabindex="0" data-tip="${esc(`<div class="tk">${datum(p.datum)}</div><div class="tz"><i class="linie" style="background:${r.farbe}"></i><b>${esc(p.text || fmtZahl(p.wert, 1) + einheit)}</b> ${esc(r.name)}</div>`)}"/>`;
      });
    });
    return s + "</svg>";
  }

  /** Wärmebild Monat × Jahr (eine Farbe, hell → dunkel). werte: {"2024-03": n} */
  _waermebild(werte, { breite = this._w, einheit = "" } = {}) {
    const jahre = [...new Set(Object.keys(werte).map((k) => k.slice(0, 4)))].sort();
    if (!jahre.length) return `<div class="leer klein">Keine Werte</div>`;
    const W = breite; const links = 40; const oben = 18; const zh = 20;
    const H = oben + jahre.length * (zh + 2) + 4;
    const zw = Math.max(10, Math.min(46, (W - links - 6) / 12 - 2));
    const max = Math.max(...Object.values(werte), 1);
    const stufen = this._dunkel ? BLAU.slice(3, 13).reverse() : BLAU.slice(1, 12);
    let s = `<svg class="diagramm" width="${Math.min(W, links + 12 * (zw + 2) + 6)}" height="${H}" role="img">`;
    MONATE.forEach((m, i) => { s += `<text x="${links + i * (zw + 2) + zw / 2}" y="12" class="achse" text-anchor="middle">${zw < 22 ? m[0] : m}</text>`; });
    jahre.forEach((j, r) => {
      const y = oben + r * (zh + 2);
      s += `<text x="${links - 6}" y="${y + zh / 2 + 4}" class="achse" text-anchor="end">${j}</text>`;
      for (let m = 1; m <= 12; m += 1) {
        const k = `${j}-${String(m).padStart(2, "0")}`;
        const v = werte[k] || 0;
        const x = links + (m - 1) * (zw + 2);
        const f = v ? stufen[Math.min(stufen.length - 1, Math.round((v / max) * (stufen.length - 1)))] : "var(--leerfeld)";
        s += `<rect x="${x}" y="${y}" width="${zw}" height="${zh}" rx="3" fill="${f}" tabindex="0" data-tip="${esc(`<div class="tk">${MONATE[m - 1]} ${j}</div><div class="tz"><b>${fmtZahl(v, 1)}</b> ${esc(einheit)}</div>`)}"/>`;
      }
    });
    s += "</svg>";
    return s + `<div class="skala"><span>0</span>${stufen.map((f) => `<i style="background:${f}"></i>`).join("")}<span>${fmtZahl(max, 0)} ${esc(einheit)}</span></div>`;
  }

  /** Zeitstrahl: je Zeile ein Zeitraum (von–bis) mit Punkten. zeilen: [{name, von, bis, punkte:[iso], farbe, tip}] */
  _zeitstrahl(zeilen, { breite = this._w, nameBreite = 190, bis = null } = {}) {
    if (!zeilen.length) return `<div class="leer klein">Keine Einträge</div>`;
    const W = breite; const zh = 24; const oben = 18; const H = oben + zeilen.length * zh + 22;
    const links = Math.min(nameBreite, W * 0.4); const rechts = 12; const iw = W - links - rechts;
    const ms = (iso) => new Date(String(iso).slice(0, 10)).getTime();
    const alle = zeilen.flatMap((z) => [z.von, z.bis, ...(z.punkte || [])]).filter(Boolean).map(ms);
    const t0 = new Date(`${new Date(Math.min(...alle)).getFullYear()}-01-01`).getTime();
    const t1 = Math.max(...alle, bis ? ms(bis) : 0) + 86400000 * 20;
    const x = (t) => links + ((t - t0) / Math.max(t1 - t0, 1)) * iw;
    let s = `<svg class="diagramm" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img">`;
    const j0 = new Date(t0).getFullYear(); const j1 = new Date(t1).getFullYear();
    const jSchritt = Math.max(1, Math.ceil((j1 - j0 + 1) / Math.max(1, Math.floor(iw / 46))));
    for (let j = j0; j <= j1; j += 1) {
      const xj = x(new Date(`${j}-01-01`).getTime());
      s += `<line x1="${xj}" x2="${xj}" y1="${oben - 4}" y2="${H - 20}" class="gitter"/>`;
      if ((j - j0) % jSchritt === 0) s += `<text x="${xj + 3}" y="${H - 6}" class="achse">${j}</text>`;
    }
    zeilen.forEach((z, i) => {
      const y = oben + i * zh + zh / 2;
      const name = z.name.length > 28 ? `${z.name.slice(0, 27)}…` : z.name;
      s += `<text x="${links - 8}" y="${y + 4}" class="achse" text-anchor="end">${esc(name)}</text>`;
      const a = x(ms(z.von)); const b = Math.max(a + 3, x(ms(z.bis || z.von)));
      s += `<rect x="${a}" y="${y - 3}" width="${b - a}" height="6" rx="3" fill="${z.farbe}" fill-opacity="${z.blass ? 0.3 : 0.55}"/>`;
      (z.punkte || []).forEach((p) => { s += `<circle cx="${x(ms(p))}" cy="${y}" r="4" fill="${z.farbe}" class="ring"/>`; });
      s += `<rect x="0" y="${y - zh / 2}" width="${W}" height="${zh}" fill="transparent" tabindex="0" data-tip="${esc(z.tip || `<div class="tk">${esc(z.name)}</div><div class="tz">${zeitraum(z.von, z.bis)}</div>`)}"/>`;
    });
    return s + "</svg>";
  }

  /** Bonusheft-Kette: ein Kästchen je Kalenderjahr */
  _kette(kette) {
    if (!kette?.length) return "";
    const farbe = { ja: STATUS.gut, nein: STATUS.kritisch, offen: "var(--akzent)", unbekannt: this._grau };
    const text = { ja: "Kontrolle", nein: "keine Kontrolle", offen: "noch offen", unbekannt: "keine Daten" };
    const icon = { ja: "mdi:check", nein: "mdi:close", offen: "mdi:clock-outline", unbekannt: "mdi:minus" };
    return `<div class="kette">${kette.map((k) => `<div class="glied" tabindex="0" data-tip="${esc(`<div class="tk">${k.jahr}</div><div class="tz">${text[k.zustand]}${k.datum ? ` am ${datum(k.datum)}` : ""}</div>`)}"><span style="--f:${farbe[k.zustand]}"><ha-icon icon="${icon[k.zustand]}"></ha-icon></span><small>${String(k.jahr).slice(2)}</small></div>`).join("")}</div>
      <div class="legende">${Object.keys(text).map((z) => `<span><i style="background:${farbe[z]}"></i>${text[z]}</span>`).join("")}</div>`;
  }

  // ------------------------------------------------------------------ Suche

  _zeileText(z) {
    if (z.__t) return z.__t;
    const teile = [this._bName(z.b), this._bName(z.b, true), datum(z.d), datum(z.von), datum(z.bis), datum(z.vo), datum(z.ab), z.d,
      this._erbName(z.e, true), this._erb(z.e)?.ort, this._erbName(z.v, true),
      ...(z.dg || []).flatMap((d) => [d[0], d[3], this._icdText(d[0])]),
      ...(z.l || []).flatMap((l) => [l.t, l.code, l.gruppe_name]),
      ...(z.am || []).flatMap((m) => [m.n, m.pzn, m.w, m.st, m.dos])];
    Object.defineProperty(z, "__t", { value: norm(teile.filter(Boolean).join(" | ")), enumerable: false });
    return z.__t;
  }

  _treffer(text, q) { return q.split(/\s+/).filter(Boolean).every((w) => text.includes(w)); }

  _suchergebnis() {
    const q = norm(this._suche);
    if (q.length < 2) return `<div class="klein">Mindestens zwei Zeichen eingeben.</div>`;
    const a = this._a;
    const gruppen = [];
    const zeilen = this._zeilen().filter((z) => this._treffer(this._zeileText(z), q));
    if (zeilen.length) {
      gruppen.push(["Leistungen", zeilen.length, zeilen.slice(0, 6).map((z) => `<button class="treffer" data-aktion="gehe" data-tab="leistungen" data-text="${esc(this._suche)}" data-leeren="1"><span class="t-datum">${datum(z.d)}</span>${this._bChip(z.b)}<span>${esc(this._zeileKurz(z))}</span></button>`).join("")
        + (zeilen.length > 6 ? `<button class="treffer mehr" data-aktion="gehe" data-tab="leistungen" data-text="${esc(this._suche)}" data-leeren="1">alle ${zeilen.length} in „Leistungen“ zeigen</button>` : "")]);
    }
    const erk = (a.erkrankungen || []).filter((e) => this._treffer(norm([e.name, e.icd, ...(e.codes || []).flatMap((c) => [c.icd, c.t])].join(" ")), q));
    if (erk.length) gruppen.push(["Erkrankungen", erk.length, erk.slice(0, 6).map((e) => `<button class="treffer" data-aktion="gehe" data-tab="erkrankungen" data-id="e:${esc(e.icd)}" data-leeren="1"><b>${esc(e.icd)}</b><span>${esc(e.name)}</span><span class="klein">seit ${datum(e.erstmals)}</span></button>`).join("")]);
    const med = (a.medikamente || []).filter((m) => this._treffer(norm([m.name, m.wirkstoff, m.gruppe_name, m.anwendung, ...(m.produkte || []).map((p) => p.name), ...(m.pzn || [])].join(" ")), q));
    if (med.length) gruppen.push(["Medikamente", med.length, med.slice(0, 6).map((m) => `<button class="treffer" data-aktion="gehe" data-tab="medikamente" data-id="m:${esc(m.key)}" data-leeren="1"><b>${esc(m.name)}</b><span>${esc(m.gruppe_name)}</span><span class="klein">zuletzt ${datum(m.letztes)}</span></button>`).join("")]);
    const aerzte = (a.aerzte || []).filter((x) => this._treffer(norm([x.name, x.fach_name, x.ort, x.typ, x.zusatz].join(" ")), q));
    if (aerzte.length) gruppen.push(["Ärzte & Einrichtungen", aerzte.length, aerzte.slice(0, 6).map((x) => `<button class="treffer" data-aktion="gehe" data-tab="aerzte" data-id="a:${esc(x.key)}" data-leeren="1"><b>${esc(x.name)}</b><span>${esc(x.fach_name || x.typ || "")}</span><span class="klein">zuletzt ${datum(x.letzter)}</span></button>`).join("")]);
    const km = ((a.krankmeldungen || {}).liste || []).filter((k) => this._treffer(norm([datum(k.von), datum(k.bis), k.von, ...(k.diagnosen || []).map((d) => d.icd), k.notiz].join(" ")), q));
    if (km.length) gruppen.push(["Krankmeldungen", km.length, km.slice(0, 6).map((k) => `<button class="treffer" data-aktion="gehe" data-tab="krankmeldungen" data-leeren="1"><span class="t-datum">${zeitraum(k.von, k.bis)}</span><span>${tage(k.tage)}</span><span class="klein">${esc((k.diagnosen || []).map((d) => d.icd).join(", "))}</span></button>`).join("")]);
    const komm = this._komm().filter((c) => this._treffer(norm([c.betreff, c.notiz, c.auszug, c.von, this._d.wissen?.gruende?.[c.grund], datum(c.datum)].join(" ")), q));
    if (komm.length) gruppen.push(["Kommunikation", komm.length, komm.slice(0, 6).map((c) => `<button class="treffer" data-aktion="gehe" data-tab="kommunikation" data-id="c:${esc(c.id)}" data-leeren="1"><span class="t-datum">${datum(c.datum)}</span><span>${esc(c.betreff)}</span></button>`).join("")]);
    const dok = this._dokListe().filter((x) => this._treffer(norm([x.titel, x.art_name, datum(x.datenstand)].join(" ")), q));
    if (dok.length) gruppen.push(["Dokumente", dok.length, dok.slice(0, 4).map((x) => `<button class="treffer" data-aktion="gehe" data-tab="dokumente" data-leeren="1"><span>${esc(x.titel)}</span><span class="klein">${esc(x.art_name)}</span></button>`).join("")]);
    if (!gruppen.length) return `<div class="klein">Nichts gefunden für „${esc(this._suche)}“.</div>`;
    return `<div class="such-gruppen">${gruppen.map(([t, n, html]) => `<div class="such-gruppe"><div class="sg-kopf">${esc(t)} <span class="klein">${n}</span></div>${html}</div>`).join("")}</div>`;
  }

  _zeileKurz(z) {
    if (z.b === "arznei") return [(z.am || []).map((m) => m.n).join(", "), z.v ? `von ${this._erbName(z.v)}` : ""].filter(Boolean).join(" – ");
    if (z.b === "hilfsmittel") return [(z.l || []).map((l) => l.gruppe_name || l.code).join(", "), this._erbName(z.e)].filter(Boolean).join(" – ");
    if (z.b === "zahn") return [this._erbName(z.e), (z.l || []).slice(0, 2).map((l) => l.t).join(", ")].filter(Boolean).join(" – ");
    return [this._erbName(z.e, true), (z.dg || []).slice(0, 4).map((d) => d[0]).join(", ")].filter(Boolean).join(" – ");
  }

  _komm() {
    const k = this._d?.kommunikation || [];
    return this._person === "alle" ? k : k.filter((c) => !c.person || c.person === this._person);
  }

  _dokListe() {
    const d = this._d?.dokumente || [];
    return this._person === "alle" ? d : d.filter((x) => !x.person || x.person === this._person);
  }

  // ------------------------------------------------------------------ Tab: Übersicht

  _tab_uebersicht() {
    const a = this._a; const k = this._kpi;
    const au = (a.krankmeldungen || {}).gesamt || {};
    const zahn = a.zahn || {};
    const gehe = (tab) => ` data-aktion="gehe" data-tab="${tab}" tabindex="0"`;
    const kacheln = [
      this._kachel("Leistungen", fmtZahl(k.leistungen, 0), k.beginn ? `${datum(k.beginn)} – ${datum(k.ende)}` : "", "mdi:format-list-bulleted", gehe("leistungen")),
      this._kachel("Arztbesuche", fmtZahl(k.faelle, 0), `Behandlungsfälle · ${fmtZahl(k.aerzte, 0)} Praxen`, "mdi:stethoscope", gehe("aerzte")),
      this._kachel("Rezepte", fmtZahl(k.rezepte, 0), `${fmtZahl(k.packungen, 1)} Packungen`, "mdi:prescription", gehe("medikamente")),
      this._kachel("Medikamente aktuell", fmtZahl(k.medikamente_aktuell, 0), `${fmtZahl(k.dauermedikamente, 0)} dauerhaft · ${fmtZahl(k.medikamente, 0)} insgesamt`, "mdi:pill", gehe("medikamente")),
      this._kachel("Erkrankungen aktuell", fmtZahl(k.erkrankungen_aktuell, 0), `${fmtZahl(k.erkrankungen_dauerhaft, 0)} dauerhaft · ${fmtZahl(k.erkrankungen, 0)} insgesamt`, "mdi:clipboard-pulse-outline", gehe("erkrankungen")),
      this._kachel(`Krankheitstage ${heuteIso().slice(0, 4)}`, fmtZahl(au.dieses_jahr, 0), `${fmtZahl(au.dieses_jahr_arbeitstage, 0)} Arbeitstage · Vorjahr ${fmtZahl(au.letztes_jahr, 0)}`, "mdi:bed-outline", gehe("krankmeldungen")),
      zahn.termine ? this._kachel("Zuschuss Zahnersatz", `${zahn.prozent_2026} %`, `ab 2027: ${zahn.prozent_2027} % · letzte Kontrolle ${datum(zahn.letzte_kontrolle)}`, "mdi:tooth-outline", gehe("zahn")) : "",
      this._kachel("Datenstand", datum(k.datenstand), k.datenstand ? "Leistungsauskunft der Kasse" : "noch keine Auskunft", "mdi:calendar-sync", gehe("dokumente")),
    ].join("");
    return `<div class="kacheln">${kacheln}</div>
      ${this._personenUebersicht()}
      ${this._hinweiseHtml(a.hinweise || [])}
      <div class="raster">
        <section class="box">${this._letztesRezept()}</section>
        <section class="box">${this._naechsteRezepte()}</section>
        <section class="box">${this._letzteBesuche()}</section>
        <section class="box">${this._aktuelleErkrankungen()}</section>
      </div>
      ${this._letzteDosis()}
      ${this._karte("Leistungen je Jahr", this._diagrammJahre(), "nach Bereich – Zahl der Abrechnungszeilen")}`;
  }

  // ------------------------------------------------------------------ Hinweise abhaken (ab 1.14.0)
  // Wie „Zu tun“ im peBs Assistenten: links der Kreis zum Abhaken, unten die Auswahl mit allen Zuständen (noch zu tun:
  // offen, zu prüfen, zu klären, wartet auf Antwort, später … – abschließen: erledigt, nichts zu tun, nein – mache ich
  // nicht, ignoriert). Nach jeder Änderung eine Meldung mit „Rückgängig“. Abgeschlossene stehen zugeklappt unter
  // „Erledigt“, zurückgestellte unter „Zurückgestellt“ (ab dem Tag wieder oben, mit „wieder da“). Darunter, wo es etwas
  // gibt: Details mit Dokumenten (gleich hier anzeigen), Buchungen aus peBs Kontoauszüge und offenen Zahlungen aus
  // „Zu überweisen“ im peBs Assistenten.

  _hStand(h) { return h?.antwort || { status: "offen", offen: true, zu: false }; }

  // ab 1.18.0: Reiter für die Fragen an Claude (Baustein „Weitergeben“ schickt ihn mit) und die orange Zahl je Eintrag
  // bzw. Bereich – Schlüssel wie bei PebsWeitergeben.knoepfe
  pebsReiter() { return this._tab; }

  _cz(...ids) { return PebsWeitergeben.claudeZahl(this, PebsWeitergeben.claudeAnzahl(this, HERKUNFT, ...ids)); }

  _hinweiseHtml(liste) {
    if (!liste.length) return "";
    const offen = liste.filter((h) => this._hStand(h).offen);
    const zurueck = liste.filter((h) => this._hStand(h).status === "spaeter");
    const zu = liste.filter((h) => this._hStand(h).zu);
    return `<h3 class="h-ueberschrift" data-anker="hinweise">Hinweise${offen.length ? ` <span class="zahl">${offen.length}</span>` : ""}${this._cz(offen.map((h) => `hinweis:${h.id || h.titel}`))}</h3>
      ${offen.map((h) => this._hinweis(h)).join("") || `<div class="leer klein">Alle Hinweise sind abgehakt 👍</div>`}
      ${this._hBereichHtml("spaeter", "Zurückgestellt", zurueck, "mdi:alarm-snooze")}
      ${this._hBereichHtml("erledigt", "Erledigt", zu, "mdi:check-all")}`;
  }

  // Zugeklappter Bereich als Balken – offen mit „… zuklappen“ auch am Ende (wie im peBs Assistenten)
  _hBereichHtml(key, titel, liste, icon) {
    if (!liste.length) return "";
    const auf = this._hBereich.has(key);
    const oben = `<button class="aufklapp bereich grau" data-aktion="h-bereich" data-wert="${key}" data-anker="h-bereich:${key}"${PebsKlappen.kopf(auf, true)}><ha-icon icon="${icon}"></ha-icon><span class="ek-text">${titel} <span class="zahl">${liste.length}</span>${this._cz(liste.map((h) => `hinweis:${h.id || h.titel}`))}</span></button>`;
    if (!auf) return oben;
    return `${oben}${liste.map((h) => this._hinweis(h)).join("")}${PebsKlappen.fuss(`data-aktion="h-bereich" data-wert="${key}"`, `„${titel}“ zuklappen`)}`;
  }

  // ab 1.21.0: Hinweise werden im peBs Assistenten („Persönlicher Assistent“) unter „Zu entscheiden“ beantwortet –
  // hier bleibt je Hinweis eine Zeile mit Sprung direkt zum Eintrag. Ohne Assistent (nicht eingerichtet oder älter
  // als 1.114) bleibt die bisherige Bedienung mit Kreis und Auswahl.
  _imBerater() {
    const pa = window.pebsAssistent;
    return !!(pa?.oeffnen && pa.da?.(this._hass) && this._hass?.services?.[DOMAIN]?.assistent_entscheiden);
  }

  // Kurze Kennung eines Dokuments für den Sprung (FNV-1a über UTF-8 – wie assistent.kennung im Python-Teil)
  _dokKennung(schluessel) {
    let h = 0x811c9dc5;
    for (const b of new TextEncoder().encode(String(schluessel || ""))) h = Math.imul(h ^ b, 0x01000193) >>> 0;
    return `d${h.toString(16).padStart(8, "0")}`;
  }

  async _zumBerater(id, gruppe = "hinweise") {
    const ok = await window.pebsAssistent?.oeffnen?.(this._hass, { ansicht: "entscheiden", ziel: DOMAIN, gruppe, eintrag: id,
      zurueck: location.pathname + location.search, zurueckText: "Zurück zu den Krankenkassenleistungen", herkunft: HERKUNFT });
    if (!ok) this._meldung("Der peBs Assistent ist gerade nicht erreichbar.");
  }

  _hinweis(h) {
    const art = { info: "info", pruefen: "pruefen", warnung: "warnung" }[h.art] || "info";
    const hid = h.id || h.titel;
    const s = this._hStand(h);
    const st = s.status || "offen";
    const zu = !!s.zu;
    if (this._imBerater() && h.id) { // ab 1.21.0: nur noch die Zeile – entschieden wird im Berater
      const stand = st === "spaeter" ? `kommt ${tagText(s.spaeter)} wieder` : st !== "offen" ? STATUS_NAME[st] || st : "";
      const offenB = !zu && st !== "spaeter";
      return `<div class="hinweis-box im-berater ${art}${zu ? " zu" : ""}${st === "spaeter" ? " zurueck" : ""}" data-anker="hinweis:${esc(hid)}">
      <div class="h-inhalt"><div class="h-titel"><ha-icon icon="${esc(h.icon || "mdi:information-outline")}"></ha-icon><b>${esc(h.titel)}</b>${this._cz(`hinweis:${hid}`)}</div>
        ${stand ? `<div class="chips h-chips"><span class="chip ${st === "erledigt" ? "gut" : ""}">${esc(stand)}</span></div>` : ""}
        ${wissenHtml(h)}<div class="knoepfe"><button class="knopf ${offenB ? "" : "flach"}" data-aktion="berater" data-id="${esc(hid)}"><ha-icon icon="mdi:account-tie-voice-outline"></ha-icon>${offenB ? "Im Berater entscheiden" : "Im Berater ansehen"}</button></div></div></div>`;
    }
    const ohneTun = zu ? STATUS_OHNE_TUN[st] || "" : "";
    const q = h.quelle ? this._q(h.quelle) : null;
    const zustand = st !== "offen" ? `Stand: ${STATUS_NAME[st] || st}${s.spaeter ? ` – kommt am ${datum(s.spaeter)} wieder` : ""}` : "";
    // Offene Hinweise darf Claude abhaken, wenn du in der Rückfrage sagst, dass es für dich erledigt ist
    const erledigen = zu ? null : { domain: DOMAIN, ziel: `hinweis:${hid}`, was: `Hinweis „${h.titel}“` };
    const wg = PebsWeitergeben.knoepfe(this, { id: `hinweis:${hid}`, titel: h.titel, text: PebsWeitergeben.text(h.text, h.wissen?.satz || "", q ? `Quelle: ${q.titel}${q.url ? ` – ${q.url}` : ""}` : "", zustand), quelle: HERKUNFT, tags: ["Gesundheit"], erledigen });
    const zuTab = h.tab ? `<button class="link" data-aktion="gehe" data-tab="${esc(h.tab)}"${h.jahr ? ` data-jahr="${esc(h.jahr)}"` : ""}><ha-icon icon="mdi:arrow-right"></ha-icon> Reiter „${esc((TABS.find((x) => x[0] === h.tab) || [])[1] || h.tab)}“ öffnen</button>` : "";
    const haken = `<button class="haken ${zu ? "an" : ""} ${ohneTun ? "ohne-tun" : ""}" data-aktion="h-haken" data-id="${esc(hid)}" data-wert="${zu ? "offen" : "erledigt"}" data-vorher="${esc(st)}" data-spaeter="${esc(s.spaeter || "")}" title="${zu ? `wieder öffnen (${esc(STATUS_NAME[st] || st)})` : "erledigt"}"><ha-icon icon="${zu ? ohneTun || "mdi:checkbox-marked-circle" : "mdi:checkbox-blank-circle-outline"}"></ha-icon></button>`;
    const chips = [
      s.wieder ? `<span class="chip wieder" title="War bis ${esc(datum(s.wieder))} zurückgestellt"><ha-icon icon="mdi:alarm"></ha-icon>wieder da</span>` : "",
      st === "spaeter" ? `<span class="chip spaeter" title="Zurückgestellt – bis dahin unter „Zurückgestellt“"><ha-icon icon="mdi:alarm-snooze"></ha-icon>kommt ${esc(tagText(s.spaeter))} wieder</span><button class="link klein-link" data-aktion="h-zurueckholen" data-id="${esc(hid)}" data-spaeter="${esc(s.spaeter)}">jetzt zurückholen</button>` : "",
      zu ? `<span class="chip ${st === "erledigt" ? "gut" : ""}"${s.notiz ? ` title="${esc(s.notiz)}"` : ""}>${esc(STATUS_NAME[st] || st)}${s.zeit ? ` ${esc(datum(s.zeit))}` : ""}${s.von === "claude" ? " · von Claude" : ""}</span>` : "",
      `<select class="st-wahl st-${esc(st)}" data-pebs-aw-neu data-hinweis="${esc(hid)}" data-vorher="${esc(st)}" data-spaeter="${esc(s.spaeter || "")}" title="Zustand ändern">${statusWahl(st, s.spaeter, s.eigen)}</select>`,
    ].join("");
    return `<div class="hinweis-box ${art}${zu ? " zu" : ""}${ohneTun ? " ohne-tun" : ""}${st === "spaeter" ? " zurueck" : ""}" data-anker="hinweis:${esc(hid)}">${haken}
      <div class="h-inhalt"><div class="h-titel"><ha-icon icon="${esc(h.icon || "mdi:information-outline")}"></ha-icon><b>${esc(h.titel)}</b>${this._cz(`hinweis:${hid}`)}</div>
        <p>${esc(h.text)}</p>${wissenHtml(h)}${zuTab}${q ? this._quelle(h.quelle) : ""}
        ${this._hDetailsHtml(h, hid)}
        <div class="chips h-chips">${chips}</div>
        ${this._hSpaeter?.id === hid ? this._hSpaeterHtml(hid) : ""}
        ${wg}${this._verbundHtml(`hinweis:${hid}`)}</div></div>`;
  }

  /* Wann soll der Hinweis wiederkommen? Ein Tipp auf einen Tag stellt ihn zurück, ein eigener Tag mit „Übernehmen“. */
  _hSpaeterHtml(hid) {
    const knopf = ([text, tag]) => { const t = tag(); return `<button class="knopf klein" data-aktion="h-spaeter-setzen" data-id="${esc(hid)}" data-wert="${t}">${text} <small>${esc(tagText(t))}</small></button>`; };
    return `<div class="spaeter-form" data-anker="h-spaeter:${esc(hid)}">
      <div class="klein"><ha-icon icon="mdi:alarm-snooze"></ha-icon>Wann soll der Hinweis wiederkommen? Bis dahin steht er zugeklappt unter „Zurückgestellt“, ab dem Tag wieder oben – mit „wieder da“.</div>
      <div class="knoepfe">${SPAETER_WAHL.map(knopf).join("")}</div>
      <div class="sf-zeile"><input type="date" name="h-spaeter-datum" min="${tagPlus(1)}" max="${tagPlus(730)}" value="${esc(this._hSpaeter?.tag || "")}" aria-label="Eigener Tag">
        <button class="knopf klein" data-aktion="h-spaeter-datum" data-id="${esc(hid)}">Übernehmen</button>
        <button class="knopf klein flach" data-aktion="h-spaeter-abbrechen">Abbrechen</button></div>
    </div>`;
  }

  /* Details unter einem Hinweis: zugeklappt eine Kurzzeile, aufgeklappt Dokumente (gleich hier anzeigen), Buchungen
     (erst beim Aufklappen aus peBs Kontoauszüge geholt) und offene Zahlungen aus „Zu überweisen“. */
  _hDetailsHtml(h, hid) {
    const doks = h.dokumente || [];
    const buch = h.buchungen && h.buchungen.filter ? h.buchungen : null;
    const zahl = h.zahlungen ? this._hZahlungen() : [];
    if (!doks.length && !buch && !zahl.length) return "";
    const auf = this._hDetails.has(hid);
    const geladen = buch ? this._hBuch.get(hid) : null;
    const kurz = [
      doks.length ? mz(doks.length, "Dokument", "Dokumente") : "",
      buch ? (geladen && !geladen.laedt && !geladen.fehler ? mz(geladen.anzahl || 0, "Buchung", "Buchungen") : "Buchungen") : "",
      zahl.length ? mz(zahl.length, "offene Zahlung", "offene Zahlungen") : "",
    ].filter(Boolean).join(" · ");
    const inhalt = auf ? `<div class="h-dinhalt">${this._hDokHtml(hid, doks)}${buch ? this._hBuchHtml(hid, buch) : ""}${zahl.length ? this._hZahlHtml(zahl) : ""}</div>` : "";
    return `<div class="h-details${auf ? " auf" : ""}"><div class="h-dkopf" data-aktion="h-details" data-id="${esc(hid)}"${PebsKlappen.kopf(auf, true)} tabindex="0" title="${auf ? "Zuklappen" : "Alles dazu zeigen"}"><ha-icon icon="mdi:text-box-search-outline"></ha-icon><span><b>Details:</b> ${esc(kurz)}</span></div>${inhalt}${auf ? PebsKlappen.fuss(`data-aktion="h-details" data-id="${esc(hid)}"`) : ""}</div>`;
  }

  _hDokHtml(hid, doks) {
    if (!doks.length) return "";
    return `<div class="h-teil"><div class="h-teil-kopf"><ha-icon icon="mdi:file-document-multiple-outline"></ha-icon>Dokumente</div>${doks.map((d) => {
      const k = `${hid}§${d.key}`;
      const auf = !!d.ansicht && this._dokAuf.has(k);
      const zeigen = d.ansicht ? `<button class="link" data-aktion="h-dok" data-key="${esc(k)}"><ha-icon icon="${auf ? "mdi:chevron-up" : "mdi:file-eye-outline"}"></ha-icon>${auf ? "Dokument ausblenden" : "Dokument anzeigen"}</button><button class="link" data-aktion="h-dok-neu" data-ansicht="${esc(d.ansicht)}"><ha-icon icon="mdi:open-in-new"></ha-icon>In neuem Fenster</button>` : "";
      const paperless = d.url ? `<a href="${esc(d.url)}" target="_blank" rel="noopener"><ha-icon icon="mdi:open-in-new"></ha-icon>in Paperless</a>` : "";
      return `<div class="h-dok" data-anker="h-dok:${esc(k)}"><div><b>${esc(d.titel)}</b>${d.art_name ? ` · ${esc(d.art_name)}` : ""}${d.datum ? ` · ${esc(datum(d.datum))}` : ""} <span class="klein">(${esc(QUELLE_NAME[d.quelle] || d.quelle || "")})</span></div>
        <div class="links">${zeigen}${paperless}</div>${auf ? `<div class="kk-dok" data-kk-dok="${esc(d.ansicht)}" data-kk-dok-key="${esc(k)}" data-kk-dok-titel="${esc(d.titel || "Dokument")}"></div>` : ""}</div>`;
    }).join("")}</div>`;
  }

  _hBuchHtml(hid, b) {
    const kopf = `<div class="h-teil-kopf"><ha-icon icon="mdi:bank-outline"></ha-icon>${esc(b.titel || "Buchungen")}</div>`;
    if (!this._hass?.services?.pebs_kontoauszuege?.buchungen) return `<div class="h-teil">${kopf}<div class="klein">Dafür braucht es peBs Kontoauszüge.</div></div>`;
    let st = this._hBuch.get(hid);
    if (!st) { this._hBuchLaden(hid, b.filter); st = this._hBuch.get(hid); }
    let liste;
    if (!st || st.laedt) liste = `<div class="klein">Buchungen werden geladen …</div>`;
    else if (st.fehler) liste = `<div class="klein warn">${esc(st.fehler)}</div>`;
    else {
      liste = (st.liste || []).map((x) => {
        const name = x.name_eigen || x.empfaenger || x.gegenpartei || "";
        return `<div class="h-buchung"><div><b>${esc(datum(x.datum))}</b> · ${esc(x.konto || "")} · <b class="${x.betrag < 0 ? "minus" : "plus"}">${esc(eur(x.betrag))}</b>${name ? ` · ${esc(name)}` : ""}</div>${x.zweck ? `<div class="h-text">${esc(x.zweck)}</div>` : ""}</div>`;
      }).join("") || `<div class="klein">Keine passenden Buchungen gefunden.</div>`;
      if ((st.anzahl || 0) > (st.liste || []).length) liste += `<div class="klein">… und ${st.anzahl - st.liste.length} weitere.</div>`;
      if (st.anzahl && (st.summe_ein || st.summe_aus)) liste += `<div class="klein">Zusammen: ${st.summe_ein ? `${esc(eur(st.summe_ein))} Eingang` : ""}${st.summe_ein && st.summe_aus ? " · " : ""}${st.summe_aus ? `${esc(eur(st.summe_aus))} Ausgang` : ""}</div>`;
    }
    return `<div class="h-teil">${kopf}${liste}</div>`;
  }

  async _hBuchLaden(hid, filter) {
    this._hBuch.set(hid, { laedt: true });
    let st;
    try {
      const r = await this._hass.callWS({ type: "call_service", domain: "pebs_kontoauszuege", service: "buchungen", service_data: { ...filter, sortierung: "datum_ab", pro_seite: 60 }, return_response: true });
      const a = r?.response || {};
      st = { liste: a.buchungen || [], anzahl: a.anzahl || 0, summe_ein: a.summe_ein || 0, summe_aus: a.summe_aus || 0, zeit: Date.now() };
    } catch (err) {
      st = { fehler: `Buchungen nicht abrufbar: ${err?.message || err}`, zeit: Date.now() };
    }
    this._hBuch.set(hid, st);
    this._render();
  }

  /* Offene Zahlungen aus „Zu überweisen“ (Sensor des peBs Assistenten, höchstens 15), die nach Gesundheit klingen. */
  _hZahlungen() {
    const zustaende = this._hass?.states || {};
    const e = zustaende["sensor.pebs_assistent_zu_ueberweisen"] || zustaende["sensor.pebs_assistent_zu_uberweisen"]
      || Object.values(zustaende).find((x) => String(x?.entity_id || "").startsWith("sensor.pebs_assistent_zu_") && Array.isArray(x?.attributes?.liste));
    const liste = e?.attributes?.liste;
    if (!Array.isArray(liste) || !liste.length) return [];
    const kasse = norm(this._d?.kasse || "").split(/[^a-z0-9]+/).filter((w) => w.length >= 3);
    const woerter = [...ZAHLUNG_WOERTER, ...kasse];
    return liste.filter((z) => { const t = norm(`${z.titel || ""} ${z.empfaenger || ""}`); return woerter.some((w) => t.includes(w)); });
  }

  _hZahlHtml(liste) {
    const ort = this._d?.einstellungen?.orte?.zahlungen;
    return `<div class="h-teil"><div class="h-teil-kopf"><ha-icon icon="mdi:bank-transfer-out"></ha-icon>Noch zu überweisen (peBs Assistent)</div>
      ${liste.map((z) => `<div class="h-zahlung"><b>${esc(z.titel || "Rechnung")}</b>${z.empfaenger ? ` · ${esc(z.empfaenger)}` : ""}${z.rest || z.betrag ? ` · <b>${esc(eur(z.rest || z.betrag))}</b>` : ""}${z.faellig ? ` · fällig ${esc(datum(z.faellig))}` : ""}${z.stand === "ueberfaellig" ? ` <span class="chip warn">überfällig</span>` : ""}</div>`).join("")}
      <div class="klein">Rechnungen aus „Zu überweisen“, die nach Gesundheit klingen (Klinik, Praxis, Apotheke, Zuzahlung, Krankenkasse …). Als bezahlt markieren geht dort.</div>
      ${ort ? `<button class="link" data-aktion="h-ort" data-pfad="${esc(ort)}"><ha-icon icon="mdi:arrow-right"></ha-icon>„Zu überweisen“ öffnen</button>` : ""}</div>`;
  }

  async _hAntwort(id, status, spaeter = "", zurueck = null) {
    const r = await this._dienst("hinweis_antwort", { id, status, ...(spaeter ? { spaeter } : {}) });
    if (!r) return;
    if (r.ok === false) { this._meldung(r.fehler || "Nicht gespeichert."); return; }
    this._hSpaeter = null;
    const v = zurueck || r.vorher || { status: "offen", spaeter: "" };
    this._hZurueck = { id, status: v.status === "spaeter" && v.spaeter ? "spaeter" : v.status || "offen", spaeter: v.status === "spaeter" ? v.spaeter || "" : "" };
    this._hZurueck.text = this._hZurueck.status === "spaeter" ? `Wieder zurückgestellt – kommt ${tagText(this._hZurueck.spaeter)} wieder.` : `Wieder „${STATUS_NAME[this._hZurueck.status] || this._hZurueck.status}“.`;
    this._meldung(r.text || "Gespeichert.", { aktion: "h-zurueck", text: "Rückgängig" });
  }

  async _hStatusWahl(el) {
    const id = el.dataset.hinweis;
    const vorher = el.dataset.vorher || "offen";
    const wahl = el.selectedOptions && el.selectedOptions[0];
      const neu = wahl && wahl.hasAttribute("data-pebs-aw-eigen") ? `eigen:${el.value.trim()}` : el.value; // neu eingetippt = eigene Antwort
    el.blur();
    const zurueck = { status: vorher, spaeter: el.dataset.spaeter || "" };
    if (neu === "spaeter") { // erst den Tag wählen – ein Tipp darauf stellt zurück
      el.value = vorher;
      this._hSpaeter = { id, tag: "", vorher: zurueck };
      this._render();
      PebsPosition.zeigen(this.shadowRoot.querySelector(`[data-anker="h-spaeter:${CSS.escape(id)}"]`), { ganz: true });
      return;
    }
    if (neu === vorher) return;
    await this._hAntwort(id, neu, "", zurueck);
  }

  async _hAktion(a, el) {
    const id = el.dataset.id;
    if (a === "h-haken") { await this._hAntwort(id, el.dataset.wert, "", { status: el.dataset.vorher || "offen", spaeter: el.dataset.spaeter || "" }); return; }
    if (a === "h-zurueckholen") { await this._hAntwort(id, "offen", "", { status: "spaeter", spaeter: el.dataset.spaeter || "" }); return; }
    if (a === "h-spaeter-setzen") { await this._hAntwort(id, "spaeter", el.dataset.wert, this._hSpaeter?.vorher); return; }
    if (a === "h-spaeter-datum") {
      const tag = this.shadowRoot.querySelector('input[name="h-spaeter-datum"]')?.value || this._hSpaeter?.tag || "";
      if (!tag || tag < tagPlus(1)) { this._meldung("Bitte einen Tag ab morgen wählen."); return; }
      await this._hAntwort(id, "spaeter", tag, this._hSpaeter?.vorher);
      return;
    }
    if (a === "h-spaeter-abbrechen") { this._hSpaeter = null; this._render(); return; }
    if (a === "h-zurueck") {
      const z = this._hZurueck;
      if (!z) return;
      this._hZurueck = null;
      const r = await this._dienst("hinweis_antwort", { id: z.id, status: z.status, ...(z.status === "spaeter" ? { spaeter: z.spaeter } : {}) });
      if (r) this._meldung(r.ok === false ? r.fehler || "Nicht zurückgesetzt." : z.text);
      return;
    }
    if (a === "h-bereich") {
      const k = el.dataset.wert;
      if (this._hBereich.has(k)) this._hBereich.delete(k); else this._hBereich.add(k);
      this._render();
      PebsPosition.zeigen(this.shadowRoot.querySelector(`[data-anker="h-bereich:${CSS.escape(k)}"]`));
      return;
    }
    if (a === "h-details") {
      if (this._hDetails.has(id)) this._hDetails.delete(id);
      else { this._hDetails.add(id); this._hBuch.delete(id); } // Buchungen beim Aufklappen neu holen
      this._render();
      return;
    }
    if (a === "h-dok") {
      const k = el.dataset.key;
      if (this._dokAuf.has(k)) this._dokAuf.delete(k); else this._dokAuf.add(k);
      this._render();
      const platz = this.shadowRoot.querySelector(`[data-anker="h-dok:${CSS.escape(k)}"]`);
      if (platz && this._dokAuf.has(k)) PebsPosition.zeigen(platz);
      return;
    }
    if (a === "h-dok-neu") { await this._dokFenster(el.dataset.ansicht); return; }
    if (a === "h-ort") {
      const pfad = el.dataset.pfad || "";
      if (!pfad.startsWith("/")) return;
      const suche = el.dataset.suche || "";
      PebsWeitergeben.navigieren(suche ? `${pfad}?${new URLSearchParams({ pebs_suche: suche, pebs_t: String(Date.now()) }).toString()}` : pfad);
    }
  }

  // ------------------------------------------------------------------ Dokumente anzeigen (pdf.js aus dem peBs Assistenten)

  async _dokFenster(ansicht) {
    try {
      const r = await this._hass.callWS({ type: "auth/sign_path", path: `/api/${DOMAIN}/dokument/${encodeURIComponent(ansicht)}`, expires: 3600 });
      window.open(r.path, "_blank", "noopener");
    } catch (err) { this._meldung(`Öffnen nicht möglich: ${err?.message || err}`); }
  }

  /* Nach jedem Zeichnen: angezeigte Dokumente an ihren Platz (gezeichnete Seiten bleiben erhalten), neue laden. */
  _dokEinsetzen() {
    const plaetze = [...(this.shadowRoot?.querySelectorAll("[data-kk-dok]") || [])];
    for (const platz of plaetze) {
      const key = platz.dataset.kkDokKey;
      let c = this._doks.get(key);
      if (!c) {
        c = this._dokNeu(platz.dataset.kkDok, key);
        this._doks.set(key, c);
        this._dokLaden(c, platz);
      }
      c.zeit = Date.now();
      if (c.el.parentNode !== platz) platz.appendChild(c.el);
      if (c.pdf && Math.abs((platz.clientWidth || 0) - (c.breite || 0)) > 24) this._pdfZeichnen(c);
    }
    const sichtbar = new Set(plaetze.map((x) => x.dataset.kkDokKey));
    // zugeklappt, was sich nicht laden ließ → beim nächsten Aufklappen ein frischer Versuch statt des alten Fehlers
    for (const [k, c] of [...this._doks]) if (c.fehler && !sichtbar.has(k)) { this._dokWeg(c); this._doks.delete(k); }
    if (this._doks.size > DOK_MERKEN) {
      const alt = [...this._doks.entries()].filter(([k]) => !sichtbar.has(k)).sort((a, b) => a[1].zeit - b[1].zeit);
      for (const [k, c] of alt.slice(0, this._doks.size - DOK_MERKEN)) { this._dokWeg(c); this._doks.delete(k); }
    }
  }

  _dokNeu(ansicht, key) {
    const el = document.createElement("div");
    el.className = "kk-dok-inhalt";
    el.addEventListener("click", (ev) => {
      const k = ev.target.closest?.("[data-dok-aktion]");
      if (!k) return;
      ev.preventDefault();
      ev.stopPropagation();
      this._dokAktion(key, k.dataset.dokAktion);
    });
    return { ansicht, key, el, zeit: Date.now(), zoom: 1, bis: 3, seiten: 0, pdf: null, bild: "", aufgaben: [] };
  }

  _dokLeeren(c) {
    PebsLaden.stopp(c); // ein noch laufender Abruf hielte sonst eine Verbindung besetzt
    for (const t of c.aufgaben || []) { try { t.cancel(); } catch (_e) { /* schon fertig */ } }
    if (c.pdf) { try { c.pdf.destroy(); } catch (_e) { /* egal */ } }
    if (c.bild) URL.revokeObjectURL(c.bild);
    Object.assign(c, { aufgaben: [], pdf: null, bild: "", fehler: "", lauf: (c.lauf || 0) + 1 });
  }

  _dokWeg(c) {
    this._dokLeeren(c);
    c.el.remove();
  }

  _dokLeiste(c) {
    const zoom = !!(c.pdf || c.bild);
    return `<div class="knoepfe kk-dok-leiste">${zoom ? `<button class="knopf klein flach" data-dok-aktion="kleiner" title="Kleiner" ${c.zoom <= DOK_ZOOM[0] ? "disabled" : ""}><ha-icon icon="mdi:magnify-minus-outline"></ha-icon></button><span class="klein">${Math.round(c.zoom * 100)} %</span><button class="knopf klein flach" data-dok-aktion="groesser" title="Größer" ${c.zoom >= DOK_ZOOM[DOK_ZOOM.length - 1] ? "disabled" : ""}><ha-icon icon="mdi:magnify-plus-outline"></ha-icon></button>` : ""}
      ${c.pdf && c.seiten > 1 ? `<span class="klein">${Math.min(c.bis, c.seiten)} von ${c.seiten} Seiten</span>` : ""}
      ${pebsAnsehenDa() ? `<button class="knopf klein flach"${pebsAnsehen({ pfad: `/api/${DOMAIN}/dokument/${encodeURIComponent(c.ansicht)}`, titel: c.el.parentNode?.dataset?.kkDokTitel || "Dokument", drucken: true })} title="Auf dem Drucker zu Hause ausdrucken"><ha-icon icon="mdi:printer-outline"></ha-icon>Drucken</button>` : ""}
      <button class="knopf klein flach" data-dok-aktion="oeffnen" title="In neuem Fenster öffnen"><ha-icon icon="mdi:open-in-new"></ha-icon>Öffnen</button>
      <button class="knopf klein flach" data-dok-aktion="neu" title="Nur dieses Dokument neu laden"><ha-icon icon="mdi:refresh"></ha-icon></button></div>`;
  }

  /* Ab 1.28 über den Baustein PebsLaden: mit Zeitgrenze, neuem Versuch von selbst und „Neu laden“ nur für dieses Dokument. */
  async _dokLaden(c) {
    const neu = `<button class="knopf klein flach" data-dok-aktion="neu" title="Nur dieses Dokument neu laden"><ha-icon icon="mdi:refresh"></ha-icon>Neu laden</button>`;
    await PebsLaden.los(c, async (v) => {
      const { typ, daten } = await PebsLaden.holen(v, this._hass, `/api/${DOMAIN}/dokument/${encodeURIComponent(c.ansicht)}`);
      if (/^image\/(png|jpe?g|gif|webp)$/.test(typ)) {
        v.fertig();
        c.bild = URL.createObjectURL(new Blob([daten], { type: typ }));
        c.el.innerHTML = `${this._dokLeiste(c)}<div class="kk-dok-seiten"><img class="kk-dok-bild" src="${c.bild}" alt="Dokument" style="width:${Math.round(c.zoom * 100)}%"></div>`;
        return;
      }
      if (typ === "text/plain") {
        v.fertig();
        c.el.innerHTML = `${this._dokLeiste(c)}<pre class="kk-dok-text">${esc(new TextDecoder().decode(daten))}</pre>`;
        return;
      }
      c.pdf = await PebsLaden.pdf(v, PDFJS_BASIS, PDFJS_STAND, daten);
      v.fertig();
      c.seiten = c.pdf.numPages;
      await this._pdfZeichnen(c);
    }, (err) => {
      const pw = err?.name === "PasswordException";
      c.fehler = pw ? "" : (err?.message || String(err));
      c.el.innerHTML = `<div class="hinweis">${pw ? "Das PDF ist mit einem Passwort geschützt – im neuen Fenster fragt der Browser danach." : `Das Dokument lässt sich hier nicht zeigen${this._hass?.services?.pebs_assistent ? "" : " (dafür braucht es den peBs Assistenten)"}: ${esc(c.fehler)}`} ${pw ? "" : neu} <button class="link" data-dok-aktion="oeffnen"><ha-icon icon="mdi:open-in-new"></ha-icon>In neuem Fenster öffnen</button></div>`;
    }, neu);
  }

  /* Seiten auf Canvas zeichnen: so breit wie der Platz (mal Zoom), scharf für die Pixeldichte des Geräts. */
  async _pdfZeichnen(c) {
    if (!c.pdf) return;
    for (const t of c.aufgaben) { try { t.cancel(); } catch (_e) { /* egal */ } }
    c.aufgaben = [];
    const lauf = (c.lauf || 0) + 1;
    c.lauf = lauf;
    c.breite = Math.max(240, Math.floor(c.el.parentNode?.clientWidth || 600));
    const bis = Math.min(c.bis, c.seiten);
    // Höhe halten, bis die Seiten wieder da sind – sonst rutscht die Ansicht beim Nachladen weg
    const hoehe = c.el.offsetHeight;
    if (hoehe) c.el.style.minHeight = `${hoehe}px`;
    const fertig = () => { if (c.lauf === lauf && c.el) c.el.style.minHeight = ""; };
    c.el.innerHTML = `${this._dokLeiste(c)}<div class="kk-dok-seiten"></div>${c.seiten > bis ? `<div class="knoepfe"><button class="knopf klein flach" data-dok-aktion="mehr" data-pebs-weiter><ha-icon icon="mdi:chevron-down"></ha-icon>Weitere Seiten (${c.seiten - bis})</button></div>` : ""}`;
    const seiten = c.el.querySelector(".kk-dok-seiten");
    const innen = Math.max(200, (seiten.clientWidth || c.breite - 14) - 2);
    for (let nr = 1; nr <= bis; nr += 1) {
      if (c.lauf !== lauf || !c.pdf) { fertig(); return; }
      try {
        const seite = await c.pdf.getPage(nr);
        const v1 = seite.getViewport({ scale: 1 });
        const css = innen * c.zoom;
        const viewport = seite.getViewport({ scale: PebsZoom.skala(v1, css, bis) });
        const canvas = document.createElement("canvas");
        canvas.width = Math.floor(viewport.width);
        canvas.height = Math.floor(viewport.height);
        canvas.style.width = `${Math.floor(css)}px`;
        canvas.className = "kk-dok-seite";
        seiten.appendChild(canvas);
        const aufgabe = seite.render({ canvas, viewport });
        c.aufgaben.push(aufgabe);
        await aufgabe.promise;
      } catch (err) {
        if (err?.name === "RenderingCancelledException") { fertig(); return; }
        seiten.insertAdjacentHTML("beforeend", `<div class="klein warn">Seite ${nr} lässt sich nicht zeichnen: ${esc(err?.message || err)}</div>`);
      }
    }
    fertig();
  }

  _dokZu(el) {
    for (const c of this._doks?.values() || []) if (c?.el?.contains(el)) return c;
    return null;
  }

  // nach dem Zoomen mit zwei Fingern (Baustein PebsZoom): Zoom übernehmen, ein PDF scharf nachzeichnen
  _dokZoomVonHand(el, z) {
    const c = this._dokZu(el);
    if (!c) return;
    c.zoom = z;
    const leiste = c.el.querySelector(".kk-dok-leiste");
    if (leiste) leiste.outerHTML = this._dokLeiste(c);
    if (!c.pdf) {
      const x = el.scrollLeft, y = el.scrollTop, img = el.querySelector(".kk-dok-bild");
      if (img) img.style.width = `${Math.round(z * 100)}%`;
      el.scrollLeft = x; el.scrollTop = y;
      return;
    }
    if (el.querySelectorAll("canvas").length < Math.min(c.bis, c.seiten)) { this._pdfZeichnen(c); return; } // war noch beim Zeichnen
    for (const t of c.aufgaben) { try { t.cancel(); } catch (_e) { /* egal */ } }
    c.aufgaben = [];
    c.el.style.minHeight = "";
    const lauf = c.lauf = (c.lauf || 0) + 1;
    PebsZoom.scharf(c.pdf, el, () => c.lauf === lauf && !!c.pdf, c.aufgaben);
  }

  async _dokAktion(key, aktion) {
    const c = this._doks.get(key);
    if (!c) return;
    if (aktion === "oeffnen") { await this._dokFenster(c.ansicht); return; }
    if (aktion === "neu") { this._dokLeeren(c); this._dokLaden(c); return; } // Zoom und Seitenzahl bleiben
    if (aktion === "mehr") { c.bis = c.seiten; this._pdfZeichnen(c); return; }
    // nach dem Zoomen mit zwei Fingern steht der Zoom auch zwischen den Stufen – die Knöpfe nehmen die nächste
    const auf = DOK_ZOOM.find((z) => z > c.zoom + 0.01);
    const ab = [...DOK_ZOOM].reverse().find((z) => z < c.zoom - 0.01);
    if (aktion === "groesser" && auf) c.zoom = auf;
    else if (aktion === "kleiner" && ab) c.zoom = ab;
    else return;
    if (c.pdf) { this._pdfZeichnen(c); return; }
    const img = c.el.querySelector(".kk-dok-bild");
    if (img) img.style.width = `${Math.round(c.zoom * 100)}%`;
    const leiste = c.el.querySelector(".kk-dok-leiste");
    if (leiste) leiste.outerHTML = this._dokLeiste(c);
  }

  // ab 1.13.0 (peBs-Verbund): „Dazu in anderen Integrationen“ – Claude-Fragen und Aufgaben aus „Weitergeben“ (gleicher
  // Schlüssel) und bei Dokumenten aus Paperless, was die anderen peBs-Integrationen zum selben Dokument wissen
  _verbundHtml(id, bezuege = []) {
    const schluessel = PebsWeitergeben.schluessel({ quelle: HERKUNFT, id });
    return PebsVerbund.html(this, { herkunft: DOMAIN, id, schluessel, bezuege });
  }

  // Weitergeben (Kopieren, Teilen, Als Aufgabe, Claude fragen) für einen aufgeklappten Eintrag – Text aus der Anzeige
  _eintragWg(id, titel, bereich = ".eintrag", kompakt = false) {
    return PebsWeitergeben.knoepfe(this, { id, titel, dom: bereich, quelle: HERKUNFT, tags: ["Gesundheit"] }, { kompakt });
  }

  _personenUebersicht() {
    const p = this._aktivePersonen;
    if (this._person !== "alle" || p.length < 2) return "";
    const jahr = heuteIso().slice(0, 4);
    const zeilen = p.map((x) => {
      const a = this._d.auswertung[x.key] || {}; const k = a.kpi || {}; const au = (a.krankmeldungen || {}).gesamt || {};
      return `<tr class="klickbar" data-person="${esc(x.key)}"><td><i class="punkt" style="background:${this._personFarbe(x.key)}"></i>${esc(x.name)}</td><td class="zahl">${fmtZahl(k.leistungen, 0)}</td><td class="zahl">${fmtZahl(k.medikamente_aktuell, 0)}</td><td class="zahl">${fmtZahl(k.erkrankungen_aktuell, 0)}</td><td class="zahl">${fmtZahl(au.dieses_jahr, 0)}</td><td class="zahl">${k.leistungen ? datum(k.datenstand) : "–"}</td></tr>`;
    }).join("");
    return `<h3>Personen</h3><div class="tab-scroll"><table class="liste"><thead><tr><th>Person</th><th class="zahl">Leistungen</th><th class="zahl">Medikamente aktuell</th><th class="zahl">Erkrankungen aktuell</th><th class="zahl">Krankheitstage ${jahr}</th><th class="zahl">Datenstand</th></tr></thead><tbody>${zeilen}</tbody></table></div>`;
  }

  _letztesRezept() {
    const z = this._zeilen().find((x) => x.b === "arznei");
    if (!z) return `<h4>Letztes Rezept</h4><div class="leer klein">Keine Rezepte in den Daten</div>`;
    const mittel = (z.am || []).map((m) => `<li><b>${esc(m.n)}</b>${m.w || m.st ? ` <span class="klein">${esc([m.w, m.st].filter(Boolean).join(", "))}</span>` : ""}${m.a ? ` · ${fmtZahl(m.a, 1)} Pck.` : ""}${m.dos ? ` · Dosierung ${esc(m.dos)}` : ""}</li>`).join("");
    return `<h4>Letztes Rezept</h4><div class="gross">${datum(z.vo || z.d)}</div>
      <ul class="klein-liste">${mittel}</ul>
      <div class="klein">${z.v ? `verordnet von ${esc(this._erbName(z.v, true))}` : ""}${z.ab ? ` · abgegeben ${datum(z.ab)}` : ""}${z.e ? ` · ${esc(this._erbName(z.e))}` : ""}</div>
      ${this._person === "alle" && this._aktivePersonen.length > 1 ? `<div class="klein">für ${esc(this._personName(z.p))}</div>` : ""}`;
  }

  _naechsteRezepte() {
    const meds = (this._a.medikamente || []).filter((m) => m.naechstes && !m.ausgeblendet).sort((x, y) => x.naechstes.localeCompare(y.naechstes));
    if (!meds.length) return `<h4>Nächste Rezepte (geschätzt)</h4><div class="leer klein">Keine regelmäßigen Rezepte erkannt</div>`;
    const heute = heuteIso();
    return `<h4>Nächste Rezepte (geschätzt)</h4><ul class="termine">${meds.slice(0, 6).map((m) => {
      const t = tageBis(m.naechstes);
      const wann = m.naechstes < heute ? `<span class="klein">lag ${datum(m.naechstes)} – nach dem Datenstand, wohl schon verordnet</span>` : `<b>${datum(m.naechstes)}</b> <span class="klein">in ${tage(t)}</span>`;
      return `<li><button class="link" data-aktion="gehe" data-tab="medikamente" data-id="m:${esc(m.key)}">${esc(m.name)}</button><span>${wann}</span><span class="klein">alle ~${fmtZahl(m.intervall, 0)} Tage</span></li>`;
    }).join("")}</ul><div class="klein">Aus den bisherigen Abständen; neuere E-Rezepte fehlen in den Daten oft noch.</div>`;
  }

  _letzteBesuche() {
    const z = this._zeilen().filter((x) => x.b === "ambulant" || x.b === "zahn" || x.b === "krankenhaus").slice(0, 6);
    if (!z.length) return `<h4>Letzte Arztbesuche</h4><div class="leer klein">Keine Arztbesuche in den Daten</div>`;
    return `<h4>Letzte Arztbesuche</h4><ul class="termine">${z.map((x) => `<li><span class="t-datum">${datum(x.von || x.d)}</span><span>${this._bChip(x.b)} ${esc(this._erbName(x.e, true))}</span><span class="klein">${esc((x.dg || []).slice(0, 3).map((d) => d[0]).join(", "))}</span></li>`).join("")}</ul><div class="klein">Bei Ärzten steht der erste Behandlungstag im Quartal.</div>`;
  }

  _aktuelleErkrankungen() {
    const e = (this._a.erkrankungen || []).filter((x) => x.aktuell && !x.ausgeblendet && x.status !== "verdacht");
    if (!e.length) return `<h4>Aktuelle Erkrankungen</h4><div class="leer klein">Keine Diagnosen aus den letzten 12 Monaten</div>`;
    return `<h4>Aktuelle Erkrankungen</h4><div class="chips">${e.slice(0, 14).map((x) => `<button class="echip" data-aktion="gehe" data-tab="erkrankungen" data-id="e:${esc(x.icd)}"><b>${esc(x.icd)}</b> ${esc(x.name)}${x.status === "dauerhaft" ? ` <ha-icon icon="mdi:infinity"></ha-icon>` : ""}</button>`).join("")}</div><div class="klein">Diagnosen der letzten 12 Monate vor dem Datenstand.</div>`;
  }

  _letzteDosis() {
    const liste = (this._a.dosis_aenderungen || []).filter((x) => ["staerke", "tagesdosis"].includes(x.art)).slice(0, 4);
    if (!liste.length) return "";
    return `<h3>Letzte Dosisänderungen</h3><div class="dosis-liste">${liste.map((x) => this._dosisZeile(x, true)).join("")}</div>`;
  }

  _dosisZeile(x, mitName = false) {
    const pfeil = x.richtung === "erhöht" ? "mdi:arrow-up-bold" : x.richtung === "verringert" ? "mdi:arrow-down-bold" : "mdi:swap-horizontal";
    const art = { staerke: "Stärke", tagesdosis: "Tagesdosis", verbrauch: "Verbrauch (geschätzt)", parallel: "mehrere Stärken", packung: "Tablettenstärke" }[x.art] || x.art;
    return `<div class="dosis"><span class="t-datum">${datum(x.datum)}</span><ha-icon icon="${pfeil}"></ha-icon><div>${mitName ? `<button class="link" data-aktion="gehe" data-tab="medikamente" data-id="m:${esc(x.key)}"><b>${esc(x.medikament)}</b></button> · ` : ""}<span>${esc(x.text)}</span> <span class="klein">${esc(art)}${x.verordner ? ` · ${esc(this._erbName(x.verordner))}` : ""}${x.vorher_bis ? ` · vorher bis ${datum(x.vorher_bis)}` : ""}</span></div></div>`;
  }

  // ------------------------------------------------------------------ Tab: Leistungen (Liste)

  _gefilterteZeilen() {
    const f = this._filter; const q = norm(f.text);
    return this._zeilen().filter((z) => (!f.bereich || z.b === f.bereich) && (!f.jahr || String(z.d || "").startsWith(f.jahr))
      && (!f.quelle || z.qa === f.quelle) && (!q || this._treffer(this._zeileText(z), q)));
  }

  /* Was ein Verweis an Ort und Stelle zeigt: eine Erkrankung, ein Medikament, eine Praxis ganz offen, die Leistungen zu einem
     Wort oder den Inhalt eines Reiters. */
  _einInhalt(d) {
    const [art, ...rest] = String(d.id || "").split(":"); const key = rest.join(":");
    const leer = `<div class="leer klein">Nichts gefunden</div>`;
    if (art === "e") { const x = (this._a.erkrankungen || []).find((y) => y.icd === key); return x ? this._erkrankung(x, true) : leer; }
    if (art === "m") { const x = (this._a.medikamente || []).find((y) => String(y.key) === key); return x ? this._medikament(x, true) : leer; }
    if (art === "a") { const x = (this._a.aerzte || []).find((y) => String(y.key) === key); return x ? this._arzt(x, true) : leer; }
    if (d.text !== undefined) {
      const alt = this._filter;
      this._filter = { bereich: d.bereich || "", jahr: "", text: d.text, quelle: "", seiten: 1 };
      let zeilen = [];
      try { zeilen = this._gefilterteZeilen(); } finally { this._filter = alt; }
      return `<div class="anzahl-zeile">${mz(zeilen.length, "Leistung", "Leistungen")} zu „${esc(d.text)}“</div><div class="leistungen">${zeilen.slice(0, 200).map((z) => this._leistungZeile(z)).join("") || leer}</div>${zeilen.length > 200 ? `<div class="klein">Die ersten 200 – alle stehen im Reiter „Leistungen“.</div>` : ""}`;
    }
    if (d.jahr) this._zjahr = Number(d.jahr);
    return typeof this[`_tab_${d.tab}`] === "function" ? this[`_tab_${d.tab}`]() : leer;
  }

  _tab_leistungen() {
    const alle = this._zeilen();
    const f = this._filter;
    const zaehl = (fn) => { const c = {}; alle.forEach((z) => { const k = fn(z); if (k) c[k] = (c[k] || 0) + 1; }); return c; };
    const nachB = zaehl((z) => z.b); const nachJ = zaehl((z) => String(z.d || "").slice(0, 4)); const nachQ = zaehl((z) => z.qa);
    const opt = (wert, text, an) => `<option value="${esc(wert)}" ${an ? "selected" : ""}>${esc(text)}</option>`;
    const filter = `<div class="filter">
      <select data-pebs-az data-filter="_filter.bereich">${opt("", `Alle Bereiche (${alle.length})`, !f.bereich)}${BEREICH_REIHE.filter((b) => nachB[b]).map((b) => opt(b, `${this._bName(b, true)} (${nachB[b]})`, f.bereich === b)).join("")}</select>
      <select data-filter="_filter.jahr">${opt("", "Alle Jahre", !f.jahr)}${Object.keys(nachJ).sort().reverse().map((j) => opt(j, `${j} (${nachJ[j]})`, f.jahr === j)).join("")}</select>
      ${Object.keys(nachQ).length > 1 ? `<select data-pebs-az data-filter="_filter.quelle">${opt("", "Alle Quellen", !f.quelle)}${Object.keys(nachQ).map((q) => opt(q, `${QUELLE_ART[q] || q} (${nachQ[q]})`, f.quelle === q)).join("")}</select>` : ""}
      <input type="search" data-filter="_filter.text" data-fokus="ltext" placeholder="in der Liste filtern …" value="${esc(f.text)}">
      <button class="knopf flach klein" data-aktion="csv" title="Gefilterte Liste als CSV herunterladen"><ha-icon icon="mdi:file-delimited-outline"></ha-icon><span>CSV</span></button>
      <button class="knopf flach klein" data-aktion="drucken" title="Gefilterte Liste drucken"><ha-icon icon="mdi:printer-outline"></ha-icon></button>
    </div>`;
    const zeilen = this._gefilterteZeilen();
    const sichtbar = zeilen.slice(0, SEITE_LISTE * f.seiten);
    let jahr = "";
    let html = "";
    for (const z of sichtbar) {
      const j = String(z.d || "").slice(0, 4);
      if (j !== jahr) { jahr = j; html += `<div class="jahr-kopf">${esc(j || "ohne Datum")} <span class="klein">${zeilen.filter((x) => String(x.d || "").startsWith(j)).length}</span></div>`; }
      html += this._leistungZeile(z);
    }
    const summe = zeilen.reduce((s, z) => s + (z.bt || 0), 0); const zuz = zeilen.reduce((s, z) => s + (z.zz || 0) + (z.ea || 0), 0);
    return `${filter}<div class="anzahl-zeile">${zeilen.length} von ${alle.length} Leistungen${summe ? ` · Kosten laut Patientenquittung ${eur(summe)}` : ""}${zuz ? ` · Zuzahlungen ${eur(zuz)}` : ""}</div>
      <div class="leistungen">${html || `<div class="leer klein">Keine Leistungen für diese Auswahl</div>`}</div>
      ${zeilen.length > sichtbar.length ? `<div class="mitte"><button class="knopf flach" data-aktion="mehr" data-pebs-weiter>${Math.min(SEITE_LISTE, zeilen.length - sichtbar.length)} weitere zeigen (${zeilen.length - sichtbar.length} übrig)</button></div>` : ""}
      <div class="hinweis">Bei ärztlichen Leistungen steht der Behandlungsfall (erster bis letzter Behandlungstag im Quartal). Die Leistungsauskunft enthält keine Kosten; Beträge kommen aus einer Patientenquittung, wenn vorhanden.</div>`;
  }

  _leistungZeile(z) {
    const sicher = this._d?.wissen?.sicherheit || {}; const seite = this._d?.wissen?.seite || {};
    const kopf = z.b === "arznei" ? (z.am || []).map((m) => m.n).join(", ") : this._erbName(z.e, true);
    const teile = [];
    if (z.b === "arznei") {
      teile.push(`<ul class="klein-liste">${(z.am || []).map((m) => `<li><b>${esc(m.n)}</b>${m.w ? ` · ${esc(m.w)}` : ""}${m.st ? ` ${esc(m.st)}` : ""}${m.a ? ` · ${fmtZahl(m.a, 1)} Pck.` : ""}${m.dos ? ` · ${esc(m.dos)}` : ""}${m.pzn ? ` <span class="klein">PZN ${esc(m.pzn)}</span>` : ""}${m.bt ? ` · ${eur(m.bt)}` : ""}</li>`).join("")}</ul>`);
      teile.push(`<div class="klein">${z.vo ? `verordnet ${datum(z.vo)}` : ""}${z.v ? ` von ${esc(this._erbName(z.v, true))}` : ""}${z.ab ? ` · abgegeben ${datum(z.ab)}` : ""}${z.e ? ` · ${esc(this._erbName(z.e))}` : ""}</div>`);
    }
    if ((z.dg || []).length) {
      teile.push(`<ul class="diagnosen">${z.dg.map(([c, s, si, t]) => `<li><a class="icd" href="https://gesund.bund.de/icd-code-suche/${esc(c.toLowerCase().replace(".", "-").slice(0, 5))}" target="_blank" rel="noopener">${esc(c)}</a> ${esc(t || this._icdText(c))}${s && s !== "G" ? ` ${this._chip(sicher[s] || s, "", s === "A" ? "aus" : "verdacht")}` : ""}${si ? ` <span class="klein">${esc(seite[si] || si)}</span>` : ""}</li>`).join("")}</ul>`);
    }
    if ((z.l || []).length) {
      teile.push(`<ul class="klein-liste">${z.l.map((l) => `<li>${esc(l.t || l.gruppe_name || "Leistung")}${l.code ? ` <span class="klein">${esc(l.art ? l.art + " " : "")}${esc(l.code)}</span>` : ""}${l.n && l.n !== 1 ? ` · ${fmtZahl(l.n, 1)}×` : ""}</li>`).join("")}</ul>`);
      if (z.b === "hilfsmittel" && z.v) teile.push(`<div class="klein">verordnet ${datum(z.vo)} von ${esc(this._erbName(z.v, true))}</div>`);
    }
    const geld = [z.bt ? `Kosten ${eur(z.bt)}` : "", z.zz ? `Zuzahlung ${eur(z.zz)}` : "", z.ea ? `Eigenanteil ${eur(z.ea)}` : ""].filter(Boolean).join(" · ");
    const wann = z.b === "arznei" ? datum(z.vo || z.d) : zeitraum(z.von || z.d, z.bis);
    return `<div class="leistung" data-anker="z:${esc(z.id)}"><div class="l-datum">${wann}</div><div class="l-inhalt">
      <div class="l-kopf">${this._bChip(z.b)}<b>${esc(kopf)}</b>${z.u ? this._chip("unsicher gelesen", "mdi:alert-outline", "verdacht") : ""}${this._person === "alle" && this._aktivePersonen.length > 1 ? `<span class="klein">${esc(this._personName(z.p))}</span>` : ""}</div>
      ${teile.join("")}${geld ? `<div class="klein geld">${geld}</div>` : ""}<div class="klein quelle-zeile">${esc(QUELLE_ART[z.qa] || z.qa || "")}</div></div></div>`;
  }

  _csv() {
    const zeilen = this._gefilterteZeilen();
    const sp = (x) => `"${String(x ?? "").replace(/"/g, '""')}"`;
    const kopf = ["Person", "Bereich", "Datum", "von", "bis", "verordnet", "abgegeben", "Leistungserbringer", "Fachrichtung", "verordnet von", "Diagnosen", "Leistungen", "Arzneimittel", "Kosten", "Zuzahlung", "Eigenanteil", "Quelle"];
    const text = [kopf.map(sp).join(";"), ...zeilen.map((z) => [this._personName(z.p), this._bName(z.b), z.d, z.von, z.bis, z.vo, z.ab, this._erbName(z.e), this._erb(z.e)?.fach_name, z.v ? this._erbName(z.v) : "",
      (z.dg || []).map((d) => `${d[0]}${d[1]} ${d[3] || ""}`.trim()).join(" | "), (z.l || []).map((l) => `${l.code || ""} ${l.t || l.gruppe_name || ""}`.trim()).join(" | "),
      (z.am || []).map((m) => `${m.n} (${m.pzn || ""}) x${m.a || 1}`).join(" | "), z.bt, z.zz, z.ea, QUELLE_ART[z.qa] || z.qa].map(sp).join(";"))].join("\r\n");
    const blob = new Blob(["﻿" + text], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `leistungen_${heuteIso()}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }

  _drucken() {
    const zeilen = this._gefilterteZeilen();
    const reihen = zeilen.map((z) => `<tr><td>${esc(z.b === "arznei" ? datum(z.vo || z.d) : zeitraum(z.von || z.d, z.bis))}</td><td>${esc(this._bName(z.b, true))}</td><td>${esc(z.b === "arznei" ? (z.am || []).map((m) => m.n).join(", ") : this._erbName(z.e, true))}</td><td>${esc([...(z.dg || []).map((d) => `${d[0]} ${d[3] || ""}`), ...(z.l || []).map((l) => l.t || l.gruppe_name || "")].join("; "))}</td></tr>`).join("");
    const titel = `Leistungen${this._person !== "alle" ? ` – ${this._personName(this._person)}` : ""} (Stand ${datum(this._kpi.datenstand)})`;
    const html = `<h1>${esc(titel)}</h1><table><thead><tr><th>Datum</th><th>Bereich</th><th>Leistungserbringer / Mittel</th><th>Diagnosen / Leistungen</th></tr></thead><tbody>${reihen}</tbody></table>`;
    if (pebsListe(this._hass, { titel, html, quer: true })) return;
    const w = window.open("", "_blank");
    if (!w) return;
    w.document.write(`<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><title>Leistungen</title><style>body{font:11px system-ui,sans-serif;margin:20px}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ccc;padding:3px 5px;text-align:left;vertical-align:top}h1{font-size:16px}</style></head><body>${html}</body></html>`);
    w.document.close();
    w.focus();
    w.print();
  }

  // ------------------------------------------------------------------ Tab: Diagramme

  _diagrammJahre(breite = this._w) {
    const jahre = this._a.jahre || [];
    if (!jahre.length) return "";
    const labels = jahre.map((j) => j.jahr);
    const reihen = BEREICH_REIHE.filter((b) => jahre.some((j) => j[b])).map((b) => ({ name: this._bName(b, true), farbe: this._bFarbe(b), werte: jahre.map((j) => j[b] || 0) }));
    return this._saeulen({ labels, reihen, breite, fmt: (v) => fmtZahl(v, 0) }) + (reihen.length > 1 ? this._legende(reihen.map((r) => [r.name, r.farbe])) : "")
      + this._tabelle(["Jahr", ...reihen.map((r) => r.name), "Summe"], labels.map((l, i) => [esc(l), ...reihen.map((r) => fmtZahl(r.werte[i], 0)), fmtZahl(reihen.reduce((s, r) => s + r.werte[i], 0), 0)]));
  }

  _quartale() {
    const q = this._a.quartale || [];
    if (!q.length) return null;
    const werte = Object.fromEntries(q.map((x) => [x.q, x.faelle]));
    const [j0, q0] = q[0].q.split("-Q").map(Number);
    const [j1, q1] = q[q.length - 1].q.split("-Q").map(Number);
    const labels = []; const w = [];
    for (let j = j0, n = q0; j < j1 || (j === j1 && n <= q1); n === 4 ? (j += 1, n = 1) : (n += 1)) { labels.push(`${j}-Q${n}`); w.push(werte[`${j}-Q${n}`] || 0); }
    const start = Math.max(0, labels.length - 32);
    return { labels: labels.slice(start), werte: w.slice(start) };
  }

  _tab_diagramme() {
    const a = this._a; const W = this._wHalb; const f = this._farben;
    const teile = [];
    teile.push(this._karte("Leistungen je Jahr", this._diagrammJahre(W), "Abrechnungszeilen nach Bereich"));
    const q = this._quartale();
    if (q) teile.push(this._karte("Arztbesuche je Quartal", this._saeulen({ labels: q.labels.map((l) => `${l.slice(5)} ${l.slice(2, 4)}`), reihen: [{ name: "Behandlungsfälle", farbe: f[0], werte: q.werte }], breite: W, fmt: (v) => fmtZahl(v, 0) })
      + this._tabelle(["Quartal", "Behandlungsfälle"], q.labels.map((l, i) => [esc(l), fmtZahl(q.werte[i], 0)])), "Behandlungsfälle bei Ärzten (eine Praxis je Quartal = ein Fall)"));
    const saison = a.saison || {};
    if (Object.values(saison).some((v) => v)) teile.push(this._karte("Arztbesuche nach Monat", this._saeulen({ labels: MONATE, reihen: [{ name: "Behandlungsfälle", farbe: f[0], werte: MONATE.map((_, i) => saison[String(i + 1)] || 0) }], breite: W, fmt: (v) => fmtZahl(v, 0) })
      + this._tabelle(["Monat", "Behandlungsfälle"], MONATE.map((m, i) => [m, fmtZahl(saison[String(i + 1)] || 0, 0)])), "Beginn der Behandlungsfälle über alle Jahre – zeigt Jahreszeiten mit vielen Arztbesuchen"));
    if (Object.keys(a.monate || {}).length) teile.push(this._karte("Leistungen je Monat", this._waermebild(a.monate, { breite: W, einheit: "Leistungen" }), "je dunkler, desto mehr Abrechnungszeilen"));
    const jahre = a.jahre || [];
    if (jahre.some((j) => j.packungen)) teile.push(this._karte("Packungen je Jahr", this._saeulen({ labels: jahre.map((j) => j.jahr), reihen: [{ name: "Packungen", farbe: f[0], werte: jahre.map((j) => j.packungen || 0) }], breite: W, fmt: (v) => fmtZahl(v, 0) })
      + this._tabelle(["Jahr", "Rezepte", "Packungen"], jahre.map((j) => [esc(j.jahr), fmtZahl(j.arznei, 0), fmtZahl(j.packungen, 1)])), "abgegebene Arzneimittel-Packungen"));
    if ((a.atc || []).length) teile.push(this._karte("Medikamente nach Wirkstoffgruppe", this._balken(a.atc.map((x) => ({ name: x.name, wert: x.packungen, tip: `<div class="tk">${esc(x.name)}</div><div class="tz"><b>${fmtZahl(x.packungen, 1)}</b> Packungen</div><div class="tz"><b>${fmtZahl(x.rezepte, 0)}</b> Rezepte</div>` })), { breite: W, fmt: (v) => fmtZahl(v, 0), nameBreite: 220 })
      + this._tabelle(["Gruppe", "Rezepte", "Packungen"], a.atc.map((x) => [esc(x.name), fmtZahl(x.rezepte, 0), fmtZahl(x.packungen, 1)])), "Packungen je ATC-Hauptgruppe"));
    teile.push(this._karte("Medikamente im Zeitverlauf", this._medZeitstrahl(this._w), "Balken: erstes bis letztes Rezept · Punkte: einzelne Rezepte", "", true));
    if ((a.kapitel || []).length) teile.push(this._karte("Erkrankungen nach Bereich (ICD-Kapitel)", this._balken(a.kapitel.map((x) => ({ name: x.name, wert: x.anzahl })), { breite: W, fmt: (v) => fmtZahl(v, 0), nameBreite: 240 })
      + this._tabelle(["Kapitel", "Erkrankungen"], a.kapitel.map((x) => [`${esc(x.nr)} ${esc(x.name)}`, fmtZahl(x.anzahl, 0)])), "Zahl der Erkrankungen (ICD-Kategorien) je Kapitel"));
    teile.push(this._karte("Erkrankungen im Zeitverlauf", this._erkZeitstrahl(this._w), "Balken: erste bis letzte Diagnose · Punkte: Quartale mit Diagnose", "", true));
    if ((a.fachrichtungen || []).length) teile.push(this._karte("Fachrichtungen", this._balken(a.fachrichtungen.filter((x) => x.faelle).map((x) => ({ name: x.name, wert: x.faelle, tip: `<div class="tk">${esc(x.name)}</div><div class="tz"><b>${fmtZahl(x.faelle, 0)}</b> Behandlungsfälle</div><div class="tz"><b>${fmtZahl(x.aerzte, 0)}</b> Praxen</div>` })), { breite: W, fmt: (v) => fmtZahl(v, 0), nameBreite: 220 })
      + this._tabelle(["Fachrichtung", "Fälle", "Praxen", "Rezepte", "zuletzt"], a.fachrichtungen.map((x) => [esc(x.name), fmtZahl(x.faelle, 0), fmtZahl(x.aerzte, 0), fmtZahl(x.rezepte, 0), datum(x.letzter)])), "Behandlungsfälle je Fachrichtung (aus der Arztnummer)"));
    const praxen = (a.aerzte || []).filter((x) => x.kontakte).sort((x, y) => y.kontakte - x.kontakte).slice(0, 10);
    if (praxen.length) teile.push(this._karte("Häufigste Praxen und Einrichtungen", this._balken(praxen.map((x) => ({ name: x.name, wert: x.kontakte, tip: `<div class="tk">${esc(x.name)}</div><div class="tz">${esc(x.fach_name || x.typ || "")}</div><div class="tz"><b>${fmtZahl(x.kontakte, 0)}</b> Kontakte</div>` })), { breite: W, fmt: (v) => fmtZahl(v, 0), nameBreite: 200 })
      + this._tabelle(["Name", "Art", "Kontakte", "zuletzt"], praxen.map((x) => [esc(x.name), esc(x.fach_name || x.typ || ""), fmtZahl(x.kontakte, 0), datum(x.letzter)])), "Kontakte = Abrechnungszeilen"));
    teile.push(this._karte("Krankheitstage je Jahr", this._kmJahre(W), "Kalendertage der Krankmeldungen"));
    const km = a.krankmeldungen || {};
    if (Object.values(km.monate || {}).some((v) => v)) teile.push(this._karte("Krankheitstage nach Monat", this._saeulen({ labels: MONATE, reihen: [{ name: "Krankheitstage", farbe: f[0], werte: MONATE.map((_, i) => km.monate[String(i + 1)] || 0) }], breite: W, fmt: (v) => fmtZahl(v, 0) })
      + this._tabelle(["Monat", "Tage"], MONATE.map((m, i) => [m, fmtZahl(km.monate[String(i + 1)] || 0, 0)])), "über alle Jahre"));
    if (jahre.some((j) => j.kh_tage)) teile.push(this._karte("Krankenhaustage je Jahr", this._saeulen({ labels: jahre.map((j) => j.jahr), reihen: [{ name: "Tage im Krankenhaus", farbe: f[0], werte: jahre.map((j) => j.kh_tage || 0) }], breite: W, fmt: (v) => fmtZahl(v, 0) })
      + this._tabelle(["Jahr", "Tage"], jahre.filter((j) => j.kh_tage).map((j) => [esc(j.jahr), fmtZahl(j.kh_tage, 0)])), "Aufnahme bis Entlassung"));
    teile.push(this._kostenDiagramme(W));
    teile.push(this._kommDiagramme(W));
    if ((a.zahn || {}).termine) teile.push(this._karte("Bonusheft (Zahnarzt-Kontrolle je Jahr)", this._kette(a.zahn.kette), `Zuschuss zum Zahnersatz: ${a.zahn.prozent_2026} % (2026), ab 2027 ${a.zahn.prozent_2027} %`));
    teile.push(this._dosisDiagramme(W));
    return `<div class="diagramm-raster">${teile.filter(Boolean).join("")}</div>`;
  }

  _medZeitstrahl(breite) {
    const meds = (this._a.medikamente || []).filter((m) => m.erstes && !m.ausgeblendet).slice(0, 18);
    if (!meds.length) return "";
    const f = this._farben;
    const zeilen = meds.map((m) => ({ name: m.name, von: m.erstes, bis: m.letztes, farbe: m.aktuell ? f[0] : this._grau, blass: !m.aktuell,
      punkte: (m.verlauf || []).map((v) => v.datum).filter(Boolean),
      tip: `<div class="tk">${esc(m.name)}</div><div class="tz">${zeitraum(m.erstes, m.letztes)}</div><div class="tz"><b>${fmtZahl(m.rezepte, 0)}</b> Rezepte · <b>${fmtZahl(m.packungen, 1)}</b> Packungen</div>${m.anwendung ? `<div class="tz">${esc(m.anwendung)}</div>` : ""}` }));
    return this._zeitstrahl(zeilen, { breite }) + this._legende([["aktuell", f[0]], ["früher", this._grau]]);
  }

  _erkZeitstrahl(breite) {
    const erk = (this._a.erkrankungen || []).filter((e) => !e.ausgeblendet).slice(0, 22);
    if (!erk.length) return "";
    const f = this._farben;
    const farbe = { dauerhaft: f[0], mehrfach: f[1], einmalig: f[2], verdacht: this._grau };
    const qDatum = (q) => { const [j, n] = q.split("-Q"); return `${j}-${String((Number(n) - 1) * 3 + 2).padStart(2, "0")}-15`; };
    const zeilen = erk.map((e) => ({ name: `${e.icd} ${e.name}`, von: e.erstmals, bis: e.zuletzt, farbe: farbe[e.status] || this._grau, blass: !e.aktuell,
      punkte: (e.quartale || []).map(qDatum),
      tip: `<div class="tk">${esc(e.icd)} ${esc(e.name)}</div><div class="tz">${esc(ERKRANKUNG_STATUS[e.status]?.[0] || e.status)} · ${mz(e.anzahl_quartale, "Quartal", "Quartale")}</div><div class="tz">erstmals ${datum(e.erstmals)}, zuletzt ${datum(e.zuletzt)}</div>` }));
    return this._zeitstrahl(zeilen, { breite, nameBreite: 230 }) + this._legende(Object.entries(farbe).map(([k, c]) => [ERKRANKUNG_STATUS[k][0], c]));
  }

  _kmJahre(breite) {
    const km = this._a.krankmeldungen || {};
    if (this._person === "alle" && this._aktivePersonen.length > 1) {
      const jahre = [...new Set(this._aktivePersonen.flatMap((p) => ((this._d.auswertung[p.key] || {}).krankmeldungen?.jahre || []).map((j) => j.jahr)))].sort();
      if (!jahre.length) return `<div class="leer klein">Noch keine Krankmeldungen</div>`;
      const reihen = this._aktivePersonen.map((p) => { const j = Object.fromEntries(((this._d.auswertung[p.key] || {}).krankmeldungen?.jahre || []).map((x) => [x.jahr, x.tage])); return { name: p.name, farbe: this._personFarbe(p.key), werte: jahre.map((x) => j[x] || 0) }; }).filter((r) => r.werte.some((v) => v));
      return this._saeulen({ labels: jahre, reihen, breite, fmt: (v) => fmtZahl(v, 0) }) + this._legende(reihen.map((r) => [r.name, r.farbe]))
        + this._tabelle(["Jahr", ...reihen.map((r) => r.name)], jahre.map((j, i) => [j, ...reihen.map((r) => fmtZahl(r.werte[i], 0))]));
    }
    const jahre = km.jahre || [];
    if (!jahre.length) return `<div class="leer klein">Noch keine Krankmeldungen</div>`;
    return this._saeulen({ labels: jahre.map((j) => j.jahr), reihen: [{ name: "Kalendertage", farbe: this._farben[0], werte: jahre.map((j) => j.tage) }], breite, fmt: (v) => fmtZahl(v, 0),
      tipZusatz: (i) => `<div class="tz"><b>${fmtZahl(jahre[i].arbeitstage, 0)}</b> Arbeitstage</div><div class="tz"><b>${fmtZahl(jahre[i].faelle, 0)}</b> Krankheitsfälle</div>` })
      + this._tabelle(["Jahr", "Kalendertage", "Arbeitstage", "Bescheinigungen", "Fälle"], jahre.map((j) => [esc(j.jahr), fmtZahl(j.tage, 0), fmtZahl(j.arbeitstage, 0), fmtZahl(j.bescheinigungen, 0), fmtZahl(j.faelle, 0)]));
  }

  _kostenDiagramme(breite) {
    const k = this._a.kosten || {};
    if (!k.vorhanden) return "";
    const jahre = Object.keys(k.jahre || {}).sort();
    const reihen = BEREICH_REIHE.filter((b) => jahre.some((j) => k.jahre[j][b])).map((b) => ({ name: this._bName(b, true), farbe: this._bFarbe(b), werte: jahre.map((j) => k.jahre[j][b] || 0) }));
    let html = this._karte("Kosten je Jahr (Patientenquittung)", this._saeulen({ labels: jahre, reihen, breite, fmt: (v) => eur(v).replace(",00", ""), achsFmt: (v) => fmtZahl(v, 0) })
      + (reihen.length > 1 ? this._legende(reihen.map((r) => [r.name, r.farbe])) : "")
      + this._tabelle(["Jahr", ...reihen.map((r) => r.name)], jahre.map((j, i) => [j, ...reihen.map((r) => eur(r.werte[i]))])), "Was die Kasse für die zugeordneten Leistungen bezahlt hat");
    const zj = Object.keys(k.zuzahlung || {}).sort();
    if (zj.length) html += this._karte("Zuzahlungen je Jahr", this._saeulen({ labels: zj, reihen: [{ name: "Zuzahlung/Eigenanteil", farbe: this._farben[0], werte: zj.map((j) => k.zuzahlung[j]) }], breite, fmt: (v) => eur(v), achsFmt: (v) => fmtZahl(v, 0) })
      + this._tabelle(["Jahr", "Zuzahlungen"], zj.map((j) => [j, eur(k.zuzahlung[j])])), "Belastungsgrenze: 2 % der Bruttoeinnahmen nach Freibeträgen, bei chronisch Kranken 1 % – ausgerechnet im Reiter „Zuzahlungen“");
    return html;
  }

  _kommDiagramme(breite) {
    const komm = this._komm();
    if (!komm.length) return "";
    const jahre = [...new Set(komm.map((c) => String(c.datum || "").slice(0, 4)).filter(Boolean))].sort();
    const richtungen = [["eingang", "von der Kasse"], ["ausgang", "an die Kasse"], ["dokument", "Dokument"]];
    const reihen = richtungen.map(([r, n], i) => ({ name: n, farbe: this._farben[i], werte: jahre.map((j) => komm.filter((c) => c.richtung === r && String(c.datum || "").startsWith(j)).length) })).filter((r) => r.werte.some((v) => v));
    const gruende = {};
    komm.forEach((c) => { gruende[c.grund] = (gruende[c.grund] || 0) + 1; });
    const gz = Object.entries(gruende).sort((x, y) => y[1] - x[1]);
    return this._karte("Kommunikation je Jahr", this._saeulen({ labels: jahre, reihen, breite, fmt: (v) => fmtZahl(v, 0) }) + (reihen.length > 1 ? this._legende(reihen.map((r) => [r.name, r.farbe])) : "")
      + this._tabelle(["Jahr", ...reihen.map((r) => r.name)], jahre.map((j, i) => [j, ...reihen.map((r) => fmtZahl(r.werte[i], 0))])), "Mails, Schreiben und eigene Einträge")
      + this._karte("Gründe der Kommunikation", this._balken(gz.map(([g, n]) => ({ name: this._d.wissen?.gruende?.[g] || g, wert: n })), { breite, fmt: (v) => fmtZahl(v, 0), nameBreite: 230 })
        + this._tabelle(["Grund", "Einträge"], gz.map(([g, n]) => [esc(this._d.wissen?.gruende?.[g] || g), fmtZahl(n, 0)])), "");
  }

  _dosisDiagramme(breite) {
    const meds = (this._a.medikamente || []).filter((m) => (m.aenderungen || []).some((x) => ["staerke", "tagesdosis"].includes(x.art)) && !m.ausgeblendet).slice(0, 4);
    return meds.map((m) => this._karte(`Dosisverlauf: ${m.name}`, this._dosisVerlauf(m, breite), "Wirkstärke je Rezept – und die Tagesdosis, wenn die Medikationsliste eine Dosierung nennt")).join("");
  }

  _dosisVerlauf(m, breite = this._w) {
    const zahl = (t) => Number(String(t || "").replace(/[^\d,.]/g, "").replace(",", "."));
    const verlauf = (m.verlauf || []).filter((v) => v.datum);
    const staerke = verlauf.filter((v) => v.wert).map((v) => ({ datum: v.datum, wert: v.wert, text: `${v.staerke}${v.dosierung ? ` · ${v.dosierung}` : ""}` }));
    const tagesdosis = verlauf.filter((v) => v.tagesdosis && zahl(v.tagesdosis)).map((v) => ({ datum: v.datum, wert: zahl(v.tagesdosis), text: `${v.tagesdosis}${v.dosierung ? ` (${v.dosierung})` : ""}` }));
    if (staerke.length < 2 && tagesdosis.length < 2) return "";
    const einheit = (m.staerken || [])[0]?.einheit || "";
    const reihen = [{ name: "Stärke je Einheit", farbe: this._farben[0], punkte: staerke }];
    if (tagesdosis.length) reihen.push({ name: "Tagesdosis laut Dosierung", farbe: this._farben[1], punkte: tagesdosis });
    return `<h4>Verlauf</h4>` + this._linien({ reihen, breite, hoehe: 180, einheit: ` ${einheit}`, stufen: true })
      + (reihen.length > 1 ? this._legende(reihen.map((r) => [r.name, r.farbe]), true) : "")
      + this._tabelle(["Datum", "Stärke", "Dosierung", "Tagesdosis", "Mittel"], verlauf.map((v) => [datum(v.datum), esc(v.staerke || "–"), esc(v.dosierung || "–"), esc(v.tagesdosis || "–"), esc(v.name)]));
  }


  // ------------------------------------------------------------------ Tab: Erkrankungen

  _tab_erkrankungen() {
    const a = this._a;
    const alle = a.erkrankungen || [];
    const z = this._efilter.zeige;
    const liste = alle.filter((e) => (z === "ausgeblendet" ? e.ausgeblendet : !e.ausgeblendet)
      && (z !== "aktuell" || e.aktuell) && (z !== "dauerhaft" || e.status === "dauerhaft") && (z !== "verdacht" || e.status === "verdacht"));
    const n = (fn) => alle.filter(fn).length;
    const kacheln = [
      this._kachel("Erkrankungen", fmtZahl(alle.length, 0), "ICD-Kategorien in den Daten", "mdi:clipboard-text-outline"),
      this._kachel("dauerhaft", fmtZahl(n((e) => e.status === "dauerhaft"), 0), "über mindestens ein Jahr diagnostiziert", "mdi:infinity"),
      this._kachel("aktuell", fmtZahl(n((e) => e.aktuell && e.status !== "verdacht"), 0), "Diagnose in den letzten 12 Monaten", "mdi:calendar-check"),
      this._kachel("Verdacht", fmtZahl(n((e) => e.status === "verdacht"), 0), "nur als Verdachtsdiagnose", "mdi:help-circle-outline"),
      this._kachel("ausgeschlossen", fmtZahl((a.ausgeschlossen || []).length, 0), "ausdrücklich ausgeschlossen", "mdi:close-circle-outline"),
    ].join("");
    const opt = (w, t) => `<option value="${w}" ${z === w ? "selected" : ""}>${t}</option>`;
    const filter = `<div class="filter"><select data-filter="_efilter.zeige">${opt("aktiv", "alle Erkrankungen")}${opt("aktuell", "nur aktuelle")}${opt("dauerhaft", "nur dauerhafte")}${opt("verdacht", "nur Verdacht")}${opt("ausgeblendet", "ausgeblendete")}</select><span class="anzahl">${liste.length} Einträge</span></div>`;
    return `<div class="kacheln">${kacheln}</div>
      <div class="hinweis">„Erstmals festgestellt“ ist die erste Diagnose in den vorliegenden Daten (die Leistungsauskunft reicht bis zu 10 Jahre zurück). Steht die Diagnose schon am Anfang der Daten, ist sie vermutlich älter. Die Diagnosen stammen aus der Abrechnung der Praxen.</div>
      ${this._karte("Zeitverlauf", this._erkZeitstrahl(this._w))}
      ${filter}<div class="erkrankungen">${liste.map((e) => this._erkrankung(e)).join("") || `<div class="leer klein">Keine Erkrankungen für diese Auswahl</div>`}</div>
      ${this._abgeleitet()}${this._ausgeschlossen()}`;
  }

  _erkrankung(e, immer = false) { // immer: an Ort und Stelle eingeblendet, ganz offen
    const id = `e:${e.icd}`;
    const offen = immer || this._offen.has(id);
    const st = ERKRANKUNG_STATUS[e.status] || [e.status, "mdi:circle-small"];
    const seit = e.seit_datenbeginn ? `mindestens seit ${datum(e.erstmals)}` : `erstmals festgestellt ${datum(e.erstmals)}`;
    let detail = "";
    if (offen) {
      const codes = (e.codes || []).map((c) => `<tr><td><a class="icd" href="${esc(c.link)}" target="_blank" rel="noopener">${esc(c.icd)}</a></td><td>${esc(c.t || this._icdText(c.icd))}</td><td class="zahl">${fmtZahl(c.anzahl, 0)}×</td></tr>`).join("");
      const aerzte = (e.aerzte || []).map((x) => `<li><button class="link" data-aktion="gehe" data-tab="aerzte" data-id="a:${esc(x.key)}">${esc(this._erbName(x.key, true))}</button> <span class="klein">${fmtZahl(x.anzahl, 0)}×</span></li>`).join("");
      const meds = (e.medikamente || []).map((m) => `<li><button class="link" data-aktion="gehe" data-tab="medikamente" data-id="m:${esc(m.key)}">${esc(m.name)}</button> <span class="klein">${zeitraum(m.erstes, m.letztes)} · ${mz(m.rezepte, "Rezept", "Rezepte")}</span></li>`).join("");
      const person = this._person === "alle" ? (this._zeilen().find((z) => (z.dg || []).some((d) => d[0].startsWith(e.icd)))?.p || "") : this._person;
      detail = `<div class="detail">
        <table class="fakten"><tbody>
          <tr><th>Erste Diagnose</th><td>${datum(e.erstmals)}${e.seit_datenbeginn ? " (Beginn der Daten – vermutlich älter)" : ""}</td></tr>
          ${e.verdacht_vorher || e.erste_erwaehnung < e.erstmals ? `<tr><th>Erste Erwähnung</th><td>${datum(e.erste_erwaehnung)} (zunächst als Verdacht)</td></tr>` : ""}
          <tr><th>Zuletzt</th><td>${datum(e.zuletzt)}</td></tr>
          <tr><th>Quartale mit Diagnose</th><td>${fmtZahl(e.anzahl_quartale, 0)} (${esc((e.jahre || []).join(", "))})</td></tr>
          ${(e.seiten || []).length ? `<tr><th>Seite</th><td>${esc(e.seiten.map((s) => this._d.wissen?.seite?.[s] || s).join(", "))}</td></tr>` : ""}
          <tr><th>Bereich</th><td>${esc(e.kapitel)} ${esc(e.kapitel_name)}</td></tr>
        </tbody></table>
        <h4>Diagnoseschlüssel</h4><div class="tab-scroll"><table class="liste"><tbody>${codes}</tbody></table></div>
        ${aerzte ? `<h4>Diagnostiziert von</h4><ul class="klein-liste">${aerzte}</ul>` : ""}
        ${meds ? `<h4>Passende Medikamente im Zeitraum</h4><ul class="klein-liste">${meds}</ul>` : ""}
        ${e.notiz ? `<div class="notiz"><ha-icon icon="mdi:note-text-outline"></ha-icon> ${esc(e.notiz)}</div>` : ""}
        <div class="links"><a href="${esc(e.link)}" target="_blank" rel="noopener"><ha-icon icon="mdi:open-in-new"></ha-icon> ICD-Erklärung (gesund.bund.de)</a>
          <a href="https://www.google.com/search?q=${encodeURIComponent(`${e.icd} ${e.name}`)}" target="_blank" rel="noopener"><ha-icon icon="mdi:magnify"></ha-icon> Recherche</a>
          <button class="link" data-aktion="gehe" data-tab="leistungen" data-text="${esc(e.icd)}"><ha-icon icon="mdi:format-list-bulleted"></ha-icon> Leistungen mit ${esc(e.icd)}</button></div>
        <details class="bearbeiten"><summary>Bearbeiten</summary>
          <form data-form="erkrankung" data-id="${esc(e.icd)}" data-person="${esc(person)}" class="formular">
            <label>Eigener Name<input name="name" value="${esc(e.name)}"></label>
            <label class="zeile"><input type="checkbox" name="ausgeblendet" ${e.ausgeblendet ? "checked" : ""}> ausblenden</label>
            <label class="breit-feld">Notiz<textarea name="notiz" rows="2">${esc(e.notiz || "")}</textarea></label>
            <div class="knoepfe"><button class="knopf" type="submit">Speichern</button></div>
          </form></details>
      </div>`;
    }
    return `<div class="eintrag ${e.aktuell ? "" : "frueher"}" ${immer ? "" : ` data-anker="${esc(id)}"`}>
      <div class="e-kopf"${immer ? "" : ` data-aktion="aufklappen" data-id="${esc(id)}"${PebsKlappen.kopf(offen)} tabindex="0"`}>
        <span class="icd-gross">${esc(e.icd)}</span>
        <div class="e-name"><b>${esc(e.name)}</b>${this._cz(`_erkrankung:${id}`)}<div class="klein">${seit} · zuletzt ${datum(e.zuletzt)} · ${mz(e.anzahl_quartale, "Quartal", "Quartale")}</div></div>
        <div class="e-chips">${this._chip(st[0], st[1], `st-${e.status}`)}${e.aktuell && e.status !== "verdacht" ? this._chip("aktuell", "", "aktuell") : ""}${e.krankenhaus ? this._chip("Krankenhaus", "mdi:hospital-building") : ""}${(e.medikamente || []).length ? this._chip(String(e.medikamente.length), "mdi:pill") : ""}</div>
      </div>${detail}${offen ? this._eintragWg(`_erkrankung:${id}`, `Erkrankung: ${e.name} (${e.icd})`) : ""}${offen && !immer ? PebsKlappen.fuss(`data-aktion="aufklappen" data-id="${esc(id)}"`) : ""}</div>`;
  }

  _abgeleitet() {
    const liste = this._a.abgeleitet || [];
    if (!liste.length) return "";
    return `<h3>Aus Medikamenten abgeleitet</h3><div class="hinweis">Für diese Mittel steht keine passende Diagnose in den Daten. Die Anwendung ist die übliche laut Wirkstoff – sie kann im Einzelfall eine andere sein.</div>
      <div class="tab-scroll"><table class="liste"><thead><tr><th>Mittel</th><th>Übliche Anwendung</th><th>Zeitraum</th><th class="zahl">Rezepte</th></tr></thead><tbody>${liste.map((m) => `<tr><td><button class="link" data-aktion="gehe" data-tab="medikamente" data-id="m:${esc(m.key)}"><b>${esc(m.name)}</b></button><div class="klein">${esc(m.gruppe_name)}</div></td><td>${esc(m.anwendung || "–")}</td><td>${zeitraum(m.erstes, m.letztes)}${m.aktuell ? ` ${this._chip("aktuell", "", "aktuell")}` : ""}</td><td class="zahl">${fmtZahl(m.rezepte, 0)}</td></tr>`).join("")}</tbody></table></div>`;
  }

  _ausgeschlossen() {
    const liste = this._a.ausgeschlossen || [];
    if (!liste.length) return "";
    return `<h3>Ausgeschlossene Diagnosen</h3><div class="hinweis">Mit dem Zusatz „A“ abgerechnet: Der Verdacht wurde geprüft und ausgeschlossen.</div>
      <ul class="klein-liste">${liste.map((x) => `<li><a class="icd" href="${esc(x.link)}" target="_blank" rel="noopener">${esc(x.icd)}</a> ${esc(x.name)} <span class="klein">${datum(x.datum)}${x.anzahl > 1 ? ` · ${x.anzahl}×` : ""}</span></li>`).join("")}</ul>`;
  }

  // ------------------------------------------------------------------ Tab: Medikamente

  _tab_medikamente() {
    const a = this._a; const k = this._kpi;
    const alle = a.medikamente || [];
    const z = this._mfilter.zeige;
    const liste = alle.filter((m) => (z === "ausgeblendet" ? m.ausgeblendet : !m.ausgeblendet) && (z !== "aktuell" || m.aktuell) && (z !== "dauer" || m.dauer));
    const aend = (a.dosis_aenderungen || []);
    const echte = aend.filter((x) => ["staerke", "tagesdosis"].includes(x.art));
    const kacheln = [
      this._kachel("aktuell", fmtZahl(k.medikamente_aktuell, 0), `${fmtZahl(k.dauermedikamente, 0)} davon dauerhaft`, "mdi:pill"),
      this._kachel("Medikamente", fmtZahl(k.medikamente, 0), "Wirkstoffe insgesamt", "mdi:pill-multiple"),
      this._kachel("Rezepte", fmtZahl(k.rezepte, 0), `${fmtZahl(k.packungen, 1)} Packungen`, "mdi:prescription"),
      this._kachel("Letztes Rezept", datum(k.letztes_rezept), esc((k.letztes_rezept_mittel || []).slice(0, 2).join(", ")), "mdi:calendar"),
      this._kachel("Nächstes Rezept", k.naechstes_rezept ? datum(k.naechstes_rezept) : "–", k.naechstes_rezept ? `geschätzt · in ${tage(tageBis(k.naechstes_rezept))}` : "nach den bisherigen Abständen", "mdi:calendar-clock"),
      this._kachel("Dosisänderungen", fmtZahl(echte.length, 0), "Stärke oder Tagesdosis geändert", "mdi:swap-vertical"),
    ].join("");
    const opt = (w, t) => `<option value="${w}" ${z === w ? "selected" : ""}>${t}</option>`;
    const zeigeAend = this._offen.has("alle-dosis") ? aend : aend.slice(0, 6);
    return `<div class="kacheln">${kacheln}</div>
      <div class="raster"><section class="box">${this._letztesRezept()}</section><section class="box">${this._naechsteRezepte()}</section></div>
      ${aend.length ? `<h3>Dosisänderungen</h3><div class="dosis-liste">${zeigeAend.map((x) => this._dosisZeile(x, true)).join("")}</div>${aend.length > 6 ? `<button class="link" data-aktion="aufklappen" data-id="alle-dosis"${this._offen.has("alle-dosis") ? "" : " data-pebs-weiter"}>${this._offen.has("alle-dosis") ? "weniger" : `alle ${aend.length} zeigen`}</button>` : ""}
        <div class="hinweis">Erkannt aus der Wirkstärke der verordneten Packungen und – wenn vorhanden – der Dosierangabe der Medikationsliste. „Verbrauch“ ist eine Schätzung aus den Rezeptabständen.</div>` : ""}
      ${this._karte("Zeitverlauf", this._medZeitstrahl(this._w))}
      <div class="filter"><select data-filter="_mfilter.zeige">${opt("aktuell", "aktuelle Medikamente")}${opt("dauer", "Dauermedikation")}${opt("alle", "alle Medikamente")}${opt("ausgeblendet", "ausgeblendete")}</select><span class="anzahl">${liste.length} Einträge</span></div>
      <div class="medikamente">${liste.map((m) => this._medikament(m)).join("") || `<div class="leer klein">Keine Medikamente für diese Auswahl</div>`}</div>`;
  }

  _medikament(m, immer = false) { // immer: an Ort und Stelle eingeblendet, ganz offen
    const id = `m:${m.key}`;
    const offen = immer || this._offen.has(id);
    let detail = "";
    if (offen) {
      const quelleText = { wissen: "laut Wirkstoffliste der Integration", ki: "von der KI-Recherche eingeordnet", wikipedia: "laut Wikipedia", eigen: "eigene Angabe" }[m.anwendung_quelle] || "";
      const quelle = m.anwendung_url && /^https:\/\//.test(m.anwendung_url) ? `<a href="${esc(m.anwendung_url)}" target="_blank" rel="noopener noreferrer">${quelleText}</a>` : quelleText;
      const staerken = (m.staerken || []).map((s) => `<tr><td>${esc(s.text)}</td><td>${zeitraum(s.erstes, s.letztes)}</td><td class="zahl">${fmtZahl(s.anzahl, 0)}×</td></tr>`).join("");
      const erk = (m.erkrankungen || []).map((c) => { const e = (this._a.erkrankungen || []).find((x) => x.icd === c); return `<button class="echip" data-aktion="gehe" data-tab="erkrankungen" data-id="e:${esc(c)}"><b>${esc(c)}</b> ${esc(e?.name || "")}</button>`; }).join("");
      const jahre = Object.entries(m.jahre || {});
      detail = `<div class="detail">
        <table class="fakten"><tbody>
          <tr><th>Anwendung</th><td>${esc(m.anwendung || "unbekannt")}${quelle ? ` <span class="klein">(${quelle})</span>` : ""}</td></tr>
          <tr><th>Wirkstoff</th><td>${esc(m.wirkstoff || "–")}${m.atc ? ` <span class="klein">ATC ${esc(m.atc)}</span>` : ""} · ${esc(m.gruppe_name)}</td></tr>
          <tr><th>Verordnet</th><td>${zeitraum(m.erstes, m.letztes)} · ${mz(m.rezepte, "Rezept", "Rezepte")} · ${fmtZahl(m.packungen, 1)} Packungen</td></tr>
          ${m.intervall ? `<tr><th>Üblicher Abstand</th><td>etwa alle ${fmtZahl(m.intervall, 0)} Tage${m.naechstes ? ` · nächstes Rezept etwa ${datum(m.naechstes)}${m.naechstes < heuteIso() ? " (nach dem Datenstand)" : ""}` : ""}</td></tr>` : ""}
          ${m.kosten ? `<tr><th>Kosten (Patientenquittung)</th><td>${eur(m.kosten)}</td></tr>` : ""}
          <tr><th>Verordnet von</th><td>${(m.verordner || []).map((v) => `${esc(this._erbName(v.key, true))} <span class="klein">${v.anzahl}×</span>`).join(", ") || "–"}</td></tr>
          <tr><th>Apotheke</th><td>${(m.apotheken || []).map((v) => `${esc(this._erbName(v.key))} <span class="klein">${v.anzahl}×</span>`).join(", ") || "–"}</td></tr>
          <tr><th>Präparate</th><td>${(m.produkte || []).map((p) => `${esc(p.name)} <span class="klein">${p.anzahl}×</span>`).join(", ")}</td></tr>
          ${(m.pzn || []).length ? `<tr><th>PZN</th><td class="klein">${esc(m.pzn.join(", "))}</td></tr>` : ""}
        </tbody></table>
        ${staerken ? `<h4>Stärken</h4><table class="liste"><tbody>${staerken}</tbody></table>` : ""}
        ${(m.aenderungen || []).length ? `<h4>Änderungen</h4><div class="dosis-liste">${m.aenderungen.slice().reverse().map((x) => this._dosisZeile(x)).join("")}</div>` : ""}
        ${this._dosisVerlauf(m)}
        ${jahre.length > 1 ? `<h4>Packungen je Jahr</h4>${this._saeulen({ labels: jahre.map((j) => j[0]), reihen: [{ name: "Packungen", farbe: this._farben[0], werte: jahre.map((j) => j[1]) }], hoehe: 150, fmt: (v) => fmtZahl(v, 1) })}` : ""}
        ${erk ? `<h4>Passende Erkrankungen</h4><div class="chips">${erk}</div>` : ""}
        ${m.notiz ? `<div class="notiz"><ha-icon icon="mdi:note-text-outline"></ha-icon> ${esc(m.notiz)}</div>` : ""}
        <div class="links"><a href="${esc(m.suche)}" target="_blank" rel="noopener"><ha-icon icon="mdi:magnify"></ha-icon> Wofür ist das? (Recherche)</a>
          <a href="https://www.gelbe-liste.de/suche?term=${encodeURIComponent(m.wirkstoff || m.name)}" target="_blank" rel="noopener"><ha-icon icon="mdi:open-in-new"></ha-icon> Gelbe Liste</a>
          <button class="link" data-aktion="gehe" data-tab="leistungen" data-text="${esc((m.produkte || [])[0]?.name?.split(" ")[0] || m.name)}" data-bereich="arznei"><ha-icon icon="mdi:format-list-bulleted"></ha-icon> alle Rezepte</button></div>
        <details class="bearbeiten"><summary>Bearbeiten</summary>
          <form data-form="medikament" data-id="${esc(m.key)}" class="formular">
            <label class="breit-feld">Anwendung (wofür?)<input name="anwendung" value="${esc(m.anwendung_quelle === "eigen" ? m.anwendung : "")}" placeholder="${esc(m.anwendung || "")}"></label>
            <label>Gruppe<input name="gruppe_name" value="" placeholder="${esc(m.gruppe_name)}"></label>
            <label>Zugehörige Erkrankung (ICD)<input name="icd" value="" placeholder="z. B. ${esc((m.icd || [])[0] || "J45")}"></label>
            <label class="zeile"><input type="checkbox" name="ausgeblendet" ${m.ausgeblendet ? "checked" : ""}> ausblenden</label>
            <label class="breit-feld">Notiz<textarea name="notiz" rows="2">${esc(m.notiz || "")}</textarea></label>
            <div class="knoepfe"><button class="knopf" type="submit">Speichern</button></div><small>Leere Felder = Angabe aus der Wirkstoffliste.</small>
          </form></details>
      </div>`;
    }
    const naechst = m.naechstes && m.naechstes >= heuteIso() ? ` · nächstes etwa ${datum(m.naechstes)}` : "";
    return `<div class="eintrag ${m.aktuell ? "" : "frueher"}" ${immer ? "" : ` data-anker="${esc(id)}"`}>
      <div class="e-kopf"${immer ? "" : ` data-aktion="aufklappen" data-id="${esc(id)}"${PebsKlappen.kopf(offen)} tabindex="0"`}>
        <ha-icon class="e-icon" icon="mdi:pill"></ha-icon>
        <div class="e-name"><b>${esc(m.name)}</b>${this._cz(`_medikament:${id}`)} <span class="klein">${esc(m.gruppe_name)}</span><div class="klein">${esc(m.anwendung ? m.anwendung.slice(0, 110) + (m.anwendung.length > 110 ? "…" : "") : "Anwendung unbekannt – Recherche öffnen")}</div>
          <div class="klein">zuletzt ${datum(m.letztes)} · ${mz(m.rezepte, "Rezept", "Rezepte")}${naechst}</div></div>
        <div class="e-chips">${m.aktuell ? this._chip("aktuell", "", "aktuell") : ""}${m.dauer ? this._chip("dauerhaft", "mdi:infinity") : ""}${(m.aenderungen || []).some((x) => ["staerke", "tagesdosis"].includes(x.art)) ? this._chip("Dosis geändert", "mdi:swap-vertical") : ""}</div>
      </div>${detail}${offen ? this._eintragWg(`_medikament:${id}`, `Medikament: ${m.name}`) : ""}${offen && !immer ? PebsKlappen.fuss(`data-aktion="aufklappen" data-id="${esc(id)}"`) : ""}</div>`;
  }

  // ------------------------------------------------------------------ Tab: Ärzte & Einrichtungen

  _tab_aerzte() {
    const a = this._a;
    const alle = (a.aerzte || []);
    const typen = [...new Set(alle.map((x) => x.typ).filter(Boolean))];
    const t = this._afilter.typ;
    const liste = alle.filter((x) => !t || x.typ === t);
    const opt = (w, txt) => `<option value="${esc(w)}" ${t === w ? "selected" : ""}>${esc(txt)}</option>`;
    const fach = (a.fachrichtungen || []).filter((x) => x.faelle);
    return `${fach.length ? this._karte("Fachrichtungen", this._balken(fach.map((x) => ({ name: x.name, wert: x.faelle })), { fmt: (v) => fmtZahl(v, 0), nameBreite: 230 })
        + this._tabelle(["Fachrichtung", "Fälle", "Praxen", "Rezepte", "zuletzt"], fach.map((x) => [esc(x.name), fmtZahl(x.faelle, 0), fmtZahl(x.aerzte, 0), fmtZahl(x.rezepte, 0), datum(x.letzter)])), "Behandlungsfälle je Fachrichtung – die Fachrichtung steht in der Arztnummer (LANR)") : ""}
      <div class="filter"><select data-pebs-az data-filter="_afilter.typ">${opt("", `alle (${alle.length})`)}${typen.map((x) => opt(x, `${x} (${alle.filter((y) => y.typ === x).length})`)).join("")}</select><span class="anzahl">${liste.length} Einträge</span></div>
      <div class="aerzte">${liste.map((x) => this._arzt(x)).join("") || `<div class="leer klein">Keine Einträge</div>`}</div>`;
  }

  _arzt(x, immer = false) { // immer: an Ort und Stelle eingeblendet, ganz offen
    const id = `a:${x.key}`;
    const offen = immer || this._offen.has(id);
    const icon = { Arztpraxis: "mdi:stethoscope", Zahnarztpraxis: "mdi:tooth-outline", "Krankenhaus/Reha": "mdi:hospital-building", Apotheke: "mdi:pharmacy", Hilfsmittellieferant: "mdi:medical-bag" }[x.typ] || "mdi:domain";
    let detail = "";
    if (offen) {
      const e = this._erb(x.key) || {};
      const diag = (x.diagnosen || []).map((d) => { const er = (this._a.erkrankungen || []).find((y) => y.icd === d.icd); return `<button class="echip" data-aktion="gehe" data-tab="erkrankungen" data-id="e:${esc(d.icd)}"><b>${esc(d.icd)}</b> ${esc(er?.name || this._icdText(d.icd))} <span class="klein">${d.anzahl}×</span></button>`; }).join("");
      const meds = (x.medikamente || []).map((m) => `${esc(m.name)} <span class="klein">${m.anzahl}×</span>`).join(", ");
      detail = `<div class="detail"><table class="fakten"><tbody>
        ${e.adresse ? `<tr><th>Adresse</th><td>${esc(e.adresse)}</td></tr>` : ""}
        ${x.fach_name ? `<tr><th>Fachrichtung</th><td>${esc(x.fach_name)}</td></tr>` : ""}
        ${e.lanr ? `<tr><th>Arztnummer (LANR)</th><td>${esc(e.lanr)}</td></tr>` : ""}${e.nr && !e.lanr ? `<tr><th>Kennnummer</th><td>${esc(e.nr)}</td></tr>` : ""}
        <tr><th>Kontakte</th><td>${fmtZahl(x.kontakte, 0)} (${Object.entries(x.bereiche || {}).map(([b, n]) => `${esc(this._bName(b, true))} ${n}`).join(", ")})</td></tr>
        <tr><th>Zeitraum</th><td>${zeitraum(x.erster, x.letzter)}</td></tr>
        ${meds ? `<tr><th>Verordnet</th><td>${meds}</td></tr>` : ""}
      </tbody></table>
      ${diag ? `<h4>Diagnosen</h4><div class="chips">${diag}</div>` : ""}
      <div class="links"><button class="link" data-aktion="gehe" data-tab="leistungen" data-text="${esc(x.name)}"><ha-icon icon="mdi:format-list-bulleted"></ha-icon> alle Leistungen</button>
        <a href="https://www.google.com/maps/search/${encodeURIComponent(`${x.name} ${e.adresse || x.ort || ""}`)}" target="_blank" rel="noopener"><ha-icon icon="mdi:map-marker-outline"></ha-icon> Karte</a></div></div>`;
    }
    return `<div class="eintrag" data-anker="${esc(id)}"><div class="e-kopf"${immer ? "" : ` data-aktion="aufklappen" data-id="${esc(id)}"${PebsKlappen.kopf(offen)} tabindex="0"`}>
      <ha-icon class="e-icon" icon="${icon}"></ha-icon>
      <div class="e-name"><b>${esc(x.name)}</b>${this._cz(`_arzt:${id}`)} <span class="klein">${esc(x.fach_name || x.typ || "")}${x.ort ? ` · ${esc(x.ort)}` : ""}</span>
        <div class="klein">${x.faelle ? `${mz(x.faelle, "Behandlungsfall", "Behandlungsfälle")} · ` : ""}${x.rezepte ? `${mz(x.rezepte, "Rezept", "Rezepte")} · ` : ""}${mz(x.kontakte, "Kontakt", "Kontakte")} · zuletzt ${datum(x.letzter)}</div></div></div>${detail}${offen ? this._eintragWg(`_arzt:${id}`, `Arzt/Einrichtung: ${x.name}`) : ""}${offen && !immer ? PebsKlappen.fuss(`data-aktion="aufklappen" data-id="${esc(id)}"`) : ""}</div>`;
  }

  // ------------------------------------------------------------------ Tab: Zahnarzt

  _tab_zahn() {
    const z = this._a.zahn || {};
    if (!z.termine) return `<div class="leer">Keine zahnärztlichen Leistungen in den Daten.</div>`;
    const zeilen = this._zeilen().filter((x) => x.b === "zahn");
    const jahre = Object.keys(z.termine_jahre || {}).sort();
    const stufe = { ohne: "ohne Bonus", fuenf: "5 Jahre lückenlos", zehn: "10 Jahre lückenlos" }[z.stufe] || z.stufe;
    return `<div class="kacheln">
        ${this._kachel("Zuschuss bis Ende 2026", `${z.prozent_2026} %`, esc(stufe), "mdi:trophy-outline")}
        ${this._kachel("Zuschuss ab 2027", `${z.prozent_2027} %`, "nach dem Beitragsstabilisierungsgesetz", "mdi:calendar-arrow-right")}
        ${this._kachel("Lückenlos seit", z.lueckenlos_seit ? String(z.lueckenlos_seit) : "–", "eine Kontrolle je Kalenderjahr", "mdi:link-variant")}
        ${this._kachel("Letzte Kontrolle", datum(z.letzte_kontrolle), z.dieses_jahr_offen ? `für ${heuteIso().slice(0, 4)} noch keine in den Daten` : "", "mdi:calendar-check")}
        ${this._kachel("Termine", fmtZahl(z.termine, 0), "zahnärztliche Abrechnungen", "mdi:tooth-outline")}
      </div>
      ${this._karte("Bonusheft-Kette", this._kette(z.kette), "Gezählt wird die Kontrolluntersuchung (BEMA 01) je Kalenderjahr. Lücken können am Datenstand liegen – das Bonusheft selbst ist maßgeblich.")}
      ${z.zehn_mit_einer_luecke ? `<div class="hinweis">In 10 Jahren fehlt nur eine Kontrolle – dafür gibt es eine einmalige Ausnahme im Bonusheft.</div>` : ""}
      ${jahre.length ? this._karte("Zahnarzttermine je Jahr", this._saeulen({ labels: jahre, reihen: [{ name: "Termine", farbe: this._bFarbe("zahn"), werte: jahre.map((j) => z.termine_jahre[j]) }], fmt: (v) => fmtZahl(v, 0), hoehe: 180 })) : ""}
      ${(z.behandlungen || []).length ? `<h3>Häufigste Behandlungen</h3><div class="tab-scroll"><table class="liste"><tbody>${z.behandlungen.map((b) => `<tr><td>${esc(b.t)}</td><td class="zahl">${fmtZahl(b.anzahl, 0)}×</td></tr>`).join("")}</tbody></table></div>` : ""}
      <h3>Behandlungen</h3><div class="leistungen">${zeilen.map((x) => this._leistungZeile(x)).join("")}</div>
      <div class="hinweis-box info"><ha-icon icon="mdi:information-outline"></ha-icon><div><b>Festzuschuss zum Zahnersatz</b><p>Bis Ende 2026: 60 %, mit 5 Jahren lückenlosem Bonusheft 70 %, mit 10 Jahren 75 %. Ab 1. Januar 2027 sinken die Sätze auf 50 %, 60 % und 65 %.</p>${this._quelle("bonus")}${this._quelle("bstabg")}</div></div>`;
  }

  // ------------------------------------------------------------------ Tab: Krankmeldungen

  _personAuswahl(name, gewaehlt = "", leerText = "automatisch") {
    const p = this._aktivePersonen;
    if (p.length < 2 && name !== "hochladen_person") return p.length === 1 ? `<input type="hidden" name="${name}" value="${esc(p[0].key)}">` : "";
    return `<label>Person<select data-pebs-az name="${name}"><option value="">${esc(leerText)}</option>${p.map((x) => `<option value="${esc(x.key)}" ${x.key === gewaehlt ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</select></label>`;
  }

  _tab_krankmeldungen() {
    const km = this._a.krankmeldungen || {};
    const g = km.gesamt || {};
    const jahr = heuteIso().slice(0, 4);
    const kacheln = [
      this._kachel(`Krankheitstage ${jahr}`, fmtZahl(g.dieses_jahr, 0), `${fmtZahl(g.dieses_jahr_arbeitstage, 0)} Arbeitstage`, "mdi:bed-outline"),
      this._kachel(`Krankheitstage ${Number(jahr) - 1}`, fmtZahl(g.letztes_jahr, 0), `${fmtZahl(g.letztes_jahr_arbeitstage, 0)} Arbeitstage`, "mdi:calendar-blank-outline"),
      this._kachel("Krankheitstage gesamt", fmtZahl(g.tage, 0), `${fmtZahl(g.arbeitstage, 0)} Arbeitstage · ${fmtZahl(g.bescheinigungen, 0)} Bescheinigungen`, "mdi:sigma"),
      this._kachel("Krankheitsfälle", fmtZahl(g.faelle, 0), g.schnitt_tage_fall ? `Ø ${fmtZahl(g.schnitt_tage_fall, 1)} Tage je Fall` : "", "mdi:counter"),
      this._kachel("Längster Fall", tage(g.laengster_fall || 0), "zusammenhängend", "mdi:arrow-expand-horizontal"),
      this._kachel("Letzte Krankmeldung", datum(g.letzte), "", "mdi:calendar"),
    ].join("");
    const jahre = (km.jahre || []).slice().reverse();
    const mehrere = this._person === "alle" && this._aktivePersonen.length > 1;
    const faelle = (km.faelle || []).map((f) => `<tr><td>${zeitraum(f.von, f.bis)}${mehrere && f.person ? `<div class="klein">${esc(this._personName(f.person))}</div>` : ""}</td><td class="zahl">${fmtZahl(f.tage, 0)}</td><td class="zahl">${fmtZahl(f.arbeitstage, 0)}</td><td>${esc((f.diagnosen || []).join(", ") || "–")}</td><td class="zahl">${(f.bescheinigungen || []).length}</td><td>${f.ueber_6_wochen ? this._status("kritisch", "über 6 Wochen", "mdi:alert") : f.nahe_6_wochen ? this._status("pruefen", "nahe 6 Wochen", "mdi:alert-outline") : ""}</td></tr>`).join("");
    const beleg = (b) => (b.manuell ? "eigener Eintrag" : `${b.url ? `<a href="${esc(b.url)}" target="_blank" rel="noopener"${pebsPaperless(b.url, b.titel)}>${esc(b.titel || "öffnen")}</a>` : esc(b.titel || "Dokument")}${b.quelle && QUELLE_NAME[b.quelle] ? ` (${esc(QUELLE_NAME[b.quelle])})` : ""}`);
    const liste = (km.liste || []).map((k) => {
      const weitere = (k.belege || []).filter((b) => b.id !== k.id);
      return `<div class="km" data-anker="km:${esc(k.id)}">
        <div class="l-datum">${zeitraum(k.von, k.bis)}</div>
        <div class="l-inhalt"><div class="l-kopf"><b>${tage(k.tage)}</b>${this._cz(`km:${k.id}`)} <span class="klein">${fmtZahl(k.arbeitstage, 0)} Arbeitstage</span>${k.art ? this._chip(k.art === "folge" ? "Folgebescheinigung" : "Erstbescheinigung") : ""}${k.arbeitsunfall ? this._chip("Arbeitsunfall", "mdi:hard-hat", "verdacht") : ""}${k.unsicher ? this._chip("Daten prüfen", "mdi:alert-outline", "verdacht") : ""}${weitere.length ? this._chip(`${weitere.length + 1} Belege · zählt einmal`, "mdi:content-copy") : ""}${mehrere && !k.person && !k.manuell ? this._chip("ohne Person", "mdi:account-question-outline", "verdacht") : ""}${mehrere && k.person ? `<span class="klein">${esc(this._personName(k.person))}</span>` : ""}</div>
        ${(k.diagnosen || []).length ? `<div class="klein">Diagnose: ${k.diagnosen.map((d) => `<a class="icd" href="https://gesund.bund.de/icd-code-suche/${esc(d.icd.toLowerCase().replace(".", "-").slice(0, 5))}" target="_blank" rel="noopener">${esc(d.icd)}</a> ${esc(d.t || this._icdText(d.icd))}`).join(", ")}</div>` : ""}
        ${k.festgestellt ? `<div class="klein">festgestellt am ${datum(k.festgestellt)}</div>` : ""}${k.notiz ? `<div class="klein">${esc(k.notiz)}</div>` : ""}
        ${k.zeitraum_aus === "dateiname" ? `<div class="klein">Zeitraum aus dem Dateinamen${k.zeitraum_text ? ` – im Text steht ${zeitraum(k.zeitraum_text.von, k.zeitraum_text.bis)}` : ""}</div>` : ""}
        <div class="klein quelle-zeile">${k.manuell ? `eigener Eintrag · <button class="link" data-aktion="km-loeschen" data-id="${esc(k.id)}">löschen</button>` : `${esc(QUELLE_ART[k.quelle_art] || "Dokument")}: ${beleg(k)}`}</div>
        ${weitere.length ? `<div class="klein quelle-zeile">Auch abgelegt als ${weitere.map(beleg).join(" · ")}</div>` : ""}${this._eintragWg(`km:${k.id}`, `Krankmeldung ${zeitraum(k.von, k.bis)}`, ".km", true)}</div></div>`;
    }).join("");
    const zusammengefasst = [g.doppelte_belege ? `${mz(g.doppelte_belege, "doppelter Beleg", "doppelte Belege")} zusammengefasst` : "", g.ueberlappende_tage ? `${mz(g.ueberlappende_tage, "überlappender Tag", "überlappende Tage")} nur einmal gezählt` : "", g.ohne_person && mehrere ? `${mz(g.ohne_person, "Krankmeldung", "Krankmeldungen")} ohne Person – unter „Dokumente“ zuordnen` : ""].filter(Boolean).join(" · ");
    return `<div class="kacheln">${kacheln}</div>
      <div class="diagramm-raster">${this._karte("Krankheitstage je Jahr", this._kmJahre(this._wHalb), "Kalendertage – Arbeitstage im Tooltip und in der Tabelle")}
      ${Object.values(km.monate || {}).some((v) => v) ? this._karte("Krankheitstage nach Monat", this._saeulen({ labels: MONATE, reihen: [{ name: "Krankheitstage", farbe: this._farben[0], werte: MONATE.map((_, i) => km.monate[String(i + 1)] || 0) }], breite: this._wHalb, fmt: (v) => fmtZahl(v, 0) }), "über alle Jahre") : ""}</div>
      ${jahre.length ? `<h3>Je Jahr</h3><div class="tab-scroll"><table class="liste"><thead><tr><th>Jahr</th><th class="zahl">Bescheinigungen</th><th class="zahl">Fälle</th><th class="zahl">Kalendertage</th><th class="zahl">Arbeitstage</th></tr></thead><tbody>${jahre.map((j) => `<tr><td>${esc(j.jahr)}</td><td class="zahl">${fmtZahl(j.bescheinigungen, 0)}</td><td class="zahl">${fmtZahl(j.faelle, 0)}</td><td class="zahl">${fmtZahl(j.tage, 0)}</td><td class="zahl">${fmtZahl(j.arbeitstage, 0)}</td></tr>`).join("")}</tbody></table></div>
        <div class="klein">Arbeitstage: Montag bis Freitag ohne gesetzliche Feiertage in ${esc(this._d?.einstellungen?.land_name || "Baden-Württemberg")}.</div>` : ""}
      ${faelle ? `<h3>Krankheitsfälle</h3><div class="klein">Aneinander anschließende Krankmeldungen (auch über Wochenenden und Feiertage) zählen als ein Fall.</div><div class="tab-scroll"><table class="liste"><thead><tr><th>Zeitraum</th><th class="zahl">Tage</th><th class="zahl">Arbeitstage</th><th>Diagnosen</th><th class="zahl">Bescheinigungen</th><th></th></tr></thead><tbody>${faelle}</tbody></table></div>` : ""}
      <h3>Krankmeldungen</h3>${zusammengefasst ? `<div class="klein">${zusammengefasst}</div>` : ""}<div class="km-liste">${liste || `<div class="leer klein">Noch keine Krankmeldungen. AU-Bescheinigungen werden in Paperless, Synology Drive und hochgeladenen Dateien erkannt – oder hier von Hand eingetragen.</div>`}</div>
      <details class="neu" ${(km.liste || []).length ? "" : "open"}><summary>Krankmeldung eintragen</summary>
        <form data-form="krankmeldung" class="formular">
          ${this._personAuswahl("person", this._person !== "alle" ? this._person : "", "bitte wählen")}
          <label>arbeitsunfähig seit<input type="date" name="von" required></label>
          <label>bis einschließlich<input type="date" name="bis"></label>
          <label>Art<select name="art"><option value="erst">Erstbescheinigung</option><option value="folge">Folgebescheinigung</option></select></label>
          <label>Diagnose (ICD, optional)<input name="diagnose" placeholder="z. B. J06.9"></label>
          <label class="zeile"><input type="checkbox" name="arbeitsunfall"> Arbeitsunfall</label>
          <label class="breit-feld">Notiz<input name="notiz"></label>
          <div class="knoepfe"><button class="knopf" type="submit">Speichern</button><button class="knopf flach" type="button" data-aktion="zu-hochladen">AU-Bescheinigung hochladen</button></div>
        </form></details>
      <div class="hinweis-box info"><ha-icon icon="mdi:information-outline"></ha-icon><div><b>Lohnfortzahlung und Krankengeld</b><p>Der Arbeitgeber zahlt bei derselben Krankheit bis zu 6 Wochen (42 Kalendertage) weiter, danach zahlt die Krankenkasse Krankengeld (höchstens 78 Wochen innerhalb von 3 Jahren). Krankmeldungen wegen derselben Krankheit werden zusammengerechnet – außer, es lagen 6 Monate dazwischen oder seit Beginn der ersten sind 12 Monate vergangen.</p>${this._quelle("efzg")}</div></div>`;
  }

  // ------------------------------------------------------------------ Tab: Zuzahlungen (Belastungsgrenze, ganzer Haushalt)

  get _zz() { return this._d?.zuzahlung || null; }

  // Offen/zu der aufklappbaren Bereiche merken (übersteht das Neuzeichnen); standard gilt, solange nichts geklickt wurde
  _zzIstOffen(key, standard = false) { return this._zzOffen.has(key) ? this._zzOffen.get(key) : standard; }

  _zzArt(e) { return e.art ? (this._zz?.arten?.[e.art] || e.art) : this._bName(e.bereich, true); }

  _zzFarbe(j) {
    if (j.verjaehrt) return this._grau;
    if (j.status === "erreicht") return ["offen", "abgelehnt"].includes(j.antrag) ? STATUS.ernst : STATUS.gut;
    return j.status === "offen" ? "var(--akzent)" : this._grau;
  }

  _zzStatusText(j) {
    if (j.verjaehrt) return `verjährt seit ${datum(j.frist)}`;
    if (j.status === "erreicht") return `Grenze erreicht – ${eur(j.zu_viel)} zu viel gezahlt`;
    if (j.status === "offen") return `noch ${eur(j.rest)} bis zur Grenze`;
    return "Einnahmen fehlen";
  }

  _zzAntragText(j) {
    const am = j.antrag_datum ? ` am ${datum(j.antrag_datum)}` : "";
    const e = j.einstellungen || {};
    return {
      beantragt: `Antrag gestellt${am}.`, befreit: `Befreit${j.antrag_datum ? ` seit ${datum(j.antrag_datum)}` : ""}.`,
      erstattet: `Erstattet${e.erstattet ? `: ${eur(e.erstattet)}` : ""}${am}.`, vorauszahlung: `Vorauszahlung geleistet${am}.`,
      abgelehnt: `Antrag abgelehnt${am}.`,
    }[j.antrag] || "";
  }

  _tab_zuzahlung() {
    const z = this._zz;
    if (!z) return `<div class="leer">Die Zuzahlungen werden berechnet …</div>`;
    const jahre = z.jahre || [];
    const dieses = Number(heuteIso().slice(0, 4));
    if (!jahre.some((x) => x.jahr === this._zjahr)) this._zjahr = (jahre.find((x) => x.jahr === dieses) || jahre[0])?.jahr ?? null;
    const j = jahre.find((x) => x.jahr === this._zjahr);
    if (!j) return `<div class="leer">Noch keine Zuzahlungen bekannt.</div>`;
    const chips = `<div class="personen-wahl">${jahre.map((x) => `<button class="pchip ${x.jahr === j.jahr ? "an" : ""}" data-aktion="zz-jahr" data-jahr="${x.jahr}" title="${esc(this._zzStatusText(x))}"><i style="background:${this._zzFarbe(x)}"></i>${x.jahr}${x.verjaehrt ? " · verjährt" : ""}</button>`).join("")}</div>`;
    const haushalt = this._person !== "alle" ? `<div class="hinweis">Die Belastungsgrenze gilt für den ganzen Haushalt – dieser Reiter zeigt immer alle Personen.</div>` : "";
    return chips + haushalt + this._zzKopf(j) + `<div class="kacheln">${this._zzKacheln(j)}</div>`
      + this._zzRechnung(j) + this._zzAufteilung(j) + this._zzListe(j) + this._zzHaushaltForm(j) + this._zzBelegForm(j);
  }

  _zzKopf(j) {
    const dieses = Number(heuteIso().slice(0, 4));
    let titel; let text = "";
    if (j.status === "erreicht") {
      titel = `Belastungsgrenze ${j.jahr} erreicht${j.erreicht_am ? ` am ${datum(j.erreicht_am)}` : ""}`;
      const antrag = this._zzAntragText(j);
      if (j.verjaehrt) text = `${eur(j.zu_viel)} über der Grenze – für ${j.jahr} ist die Frist am ${datum(j.frist)} abgelaufen.`;
      else if (antrag && j.antrag !== "abgelehnt") text = `${eur(j.zu_viel)} über der Grenze. ${antrag}`;
      else if (j.jahr < dieses) text = `${eur(j.zu_viel)} über der Grenze – die Krankenkasse erstattet das auf Antrag, möglich bis ${datum(j.frist)}. ${antrag}`;
      else text = `${eur(j.zu_viel)} über der Grenze – mit dem Antrag erstattet die Krankenkasse das und stellt einen Befreiungsausweis für den Rest des Jahres aus. ${antrag}`;
    } else if (j.status === "offen") {
      titel = j.jahr > dieses ? `Belastungsgrenze ${j.jahr}: ${eur(j.grenze)} (Schätzung)` : `Noch ${eur(j.rest)} bis zur Belastungsgrenze ${j.jahr}`;
      text = [j.prognose ? `Hochgerechnet bis Jahresende etwa ${eur(j.prognose)} – nur aus den bekannten Zuzahlungen.` : "",
        j.schaetzung ? `Bei gleichen Leistungen wie ${j.jahr - 1} wären es bis zu ${eur(j.schaetzung)}${j.schaetzung_faktor > 1 ? " (ab 2027 bis zu +50 %)" : ""}${j.vorauszahlung_lohnt ? " – die Vorauszahlung lohnt sich wahrscheinlich." : "."}` : "",
        this._zzAntragText(j)].filter(Boolean).join(" ");
    } else {
      titel = `Zuzahlungen ${j.jahr}: ${eur(j.summe)}`;
      text = j.verjaehrt
        ? `Für ${j.jahr} ist die Frist am ${datum(j.frist)} abgelaufen – eine Erstattung ist nicht mehr möglich.`
        : `Für die Belastungsgrenze fehlen die Bruttoeinnahmen des Haushalts von ${j.jahr} – unten unter „Haushalt und Einnahmen ${j.jahr}“ eintragen.`;
    }
    let balken = "";
    if (j.grenze !== null && j.grenze !== undefined) {
      const anteil = j.grenze > 0 ? Math.min(1, j.summe / j.grenze) : (j.summe > 0 ? 1 : 0);
      balken = `<div class="zz-balken" role="img" aria-label="${esc(`${fmtZahl(anteil * 100, 0)} Prozent der Belastungsgrenze`)}"><i style="width:${(anteil * 100).toFixed(1)}%;background:${j.status === "erreicht" ? "var(--gut)" : "var(--akzent)"}"></i></div>
        <div class="zz-balken-text"><span>${eur(j.summe)} Zuzahlungen</span><span>${j.anteil !== null && j.anteil !== undefined ? `${fmtZahl(j.anteil * 100, 0)} % · ` : ""}Grenze ${eur(j.grenze)}</span></div>`;
    }
    const notizen = [
      j.einnahmen_aus ? `Einnahmen von ${j.einnahmen_aus} übernommen – Schätzung, bis du die von ${j.jahr} einträgst.` : "",
      !j.eingestellt && j.uebernommen_aus ? `Haushalt (Partner, Kinder, chronisch krank) wie ${j.uebernommen_aus}.` : "",
      j.verjaehrt ? "" : `Antrag und Erstattung für ${j.jahr} möglich bis ${datum(j.frist)}.`,
    ].filter(Boolean);
    return `<div class="zz-kopf" style="--f:${this._zzFarbe(j)}"><div class="gross">${esc(titel)}</div>${text ? `<p>${esc(text)}</p>` : ""}${balken}${notizen.map((n) => `<div class="klein">${esc(n)}</div>`).join("")}</div>`;
  }

  _zzKacheln(j) {
    const e = j.einstellungen || {};
    return [
      this._kachel(`Zuzahlungen ${j.jahr}`, eur(j.summe), `${mz(j.anzahl, "Eintrag", "Einträge")} · Kasse ${eur(j.summe_kasse)} · Belege ${eur(j.summe_belege)}`, "mdi:cash-multiple"),
      this._kachel("Belastungsgrenze", j.grenze !== null && j.grenze !== undefined ? eur(j.grenze) : "–", j.grenze !== null && j.grenze !== undefined ? `${j.prozent} % von ${eur(j.massgeblich)}${e.chronisch ? " · chronisch krank" : ""}` : "Einnahmen fehlen", "mdi:shield-check-outline"),
      j.status === "erreicht"
        ? this._kachel("Zu viel gezahlt", eur(j.zu_viel), j.erreicht_am ? `Grenze erreicht am ${datum(j.erreicht_am)}` : "", "mdi:cash-refund")
        : this._kachel("Noch bis zur Grenze", j.rest !== null && j.rest !== undefined ? eur(j.rest) : "–", j.anteil !== null && j.anteil !== undefined ? `${fmtZahl(j.anteil * 100, 0)} % erreicht` : "", "mdi:flag-checkered"),
      j.prognose ? this._kachel("Hochrechnung", eur(j.prognose), "bis Jahresende, aus den bekannten Zuzahlungen", "mdi:chart-line") : "",
      j.schaetzung ? this._kachel(`Schätzung ${j.jahr}`, eur(j.schaetzung), j.schaetzung_faktor > 1 ? `aus ${j.jahr - 1}, mit bis zu +50 %` : `aus ${j.jahr - 1}`, "mdi:crystal-ball") : "",
      this._kachel("Frist", datum(j.frist), j.verjaehrt ? "abgelaufen" : (this._zz?.antrag?.[j.antrag] || ""), "mdi:calendar-alert"),
    ].join("");
  }

  _zzRechnung(j) {
    const fb = j.freibetraege || {};
    const e = j.einstellungen || {};
    const z = [];
    const minus = (p) => [`− ${esc(p.name)}`, `−${eur(p.betrag)}`];
    if (j.brutto !== null && j.brutto !== undefined) {
      z.push(["<b>Bruttoeinnahmen des Haushalts</b>", `<b>${eur(j.brutto)}</b>`]);
      if ((e.einnahmen || []).length > 1) (e.einnahmen || []).forEach((x) => z.push([`<span class="zz-einzug">${esc(x.name)}</span>`, `<span class="zz-einzug">${eur(x.betrag)}</span>`]));
      (fb.posten || []).forEach((p) => z.push(minus(p)));
      z.push(["<b>= maßgebliche Einnahmen</b>", `<b>${eur(j.massgeblich)}</b>`]);
      z.push([`× ${j.prozent} %${e.chronisch ? " (schwerwiegend chronisch krank im Haushalt)" : ""}`, ""]);
      z.push([`<b>= Belastungsgrenze ${j.jahr}</b>`, `<b>${eur(j.grenze)}</b>`]);
    } else {
      z.push(["Bruttoeinnahmen des Haushalts", "<i>fehlen noch</i>"]);
      (fb.posten || []).forEach((p) => z.push(minus(p)));
      z.push([`× ${j.prozent} % = Belastungsgrenze ${j.jahr}`, "–"]);
    }
    z.push([`Gesetzliche Zuzahlungen ${j.jahr}`, eur(j.summe)]);
    if (j.status === "erreicht") z.push(["<b>= zu viel gezahlt (Erstattung)</b>", `<b>${eur(j.zu_viel)}</b>`]);
    else if (j.status === "offen") z.push(["<b>= noch bis zur Grenze</b>", `<b>${eur(j.rest)}</b>`]);
    const tabelle = `<div class="tab-scroll"><table class="zz-rechnung"><tbody>${z.map(([a, b]) => `<tr><td>${a}</td><td class="zahl">${b}</td></tr>`).join("")}</tbody></table></div>`;
    const notizen = [
      `Werte ${fb.jahr_werte}: Bezugsgröße ${eur(fb.bezugsgroesse)} → Ehe- oder Lebenspartner ${eur(fb.partner_betrag)}, jeder weitere Angehörige ${eur(fb.weitere_betrag)}, je Kind ${eur(fb.kind_betrag)}.`,
      fb.geschaetzt ? `Für ${j.jahr} sind die Werte noch nicht bekannt – gerechnet mit denen von ${fb.jahr_werte}.` : "",
      fb.vorbehalt || "",
      !(fb.posten || []).length ? "Ohne Partner, Kinder oder weitere Angehörige gibt es keine Freibeträge – unter „Haushalt und Einnahmen“ eintragen." : "",
    ].filter(Boolean);
    const text = PebsWeitergeben.text(
      `Zuzahlungen und Belastungsgrenze ${j.jahr} (ganzer Haushalt)`,
      j.brutto !== null && j.brutto !== undefined ? `Bruttoeinnahmen: ${eur(j.brutto)}` : "Bruttoeinnahmen: noch nicht eingetragen",
      (fb.posten || []).map((p) => `− ${p.name}: ${eur(p.betrag)}`),
      j.massgeblich !== null && j.massgeblich !== undefined ? `Maßgebliche Einnahmen: ${eur(j.massgeblich)}` : "",
      j.grenze !== null && j.grenze !== undefined ? `Belastungsgrenze (${j.prozent} %): ${eur(j.grenze)}` : "",
      `Gesetzliche Zuzahlungen: ${eur(j.summe)} (Kassendaten ${eur(j.summe_kasse)}, eigene Belege ${eur(j.summe_belege)})`,
      j.status === "erreicht" ? `Zu viel gezahlt: ${eur(j.zu_viel)}${j.erreicht_am ? ` – Grenze erreicht am ${datum(j.erreicht_am)}` : ""}` : j.status === "offen" ? `Noch bis zur Grenze: ${eur(j.rest)}` : "",
      j.verjaehrt ? "" : `Antrag und Erstattung möglich bis ${datum(j.frist)}`,
    );
    const wg = PebsWeitergeben.knoepfe(this, { id: `zz:${j.jahr}`, titel: `Zuzahlungen und Belastungsgrenze ${j.jahr}`, text, quelle: HERKUNFT, tags: ["Gesundheit", "Finanzen"] });
    return `<section class="box zz-box"><h4>So wird gerechnet</h4>${tabelle}${notizen.map((n) => `<div class="klein">${esc(n)}</div>`).join("")}${this._quelle(fb.quelle)}${fb.vorbehalt_quelle ? this._quelle(fb.vorbehalt_quelle) : ""}${this._quelle("zuzahlung")}${this._quelle("zz_chroniker")}${wg}</section>`;
  }

  _zzAufteilung(j) {
    if (!j.anzahl) return "";
    const farbBereich = { arznei: "arznei", hilfsmittel: "hilfsmittel", heilmittel: "heilmittel", krankenhaus: "krankenhaus", reha: "krankenhaus" };
    const gruppen = {};
    for (const e of j.eintraege || []) {
      if (!e.zaehlt) continue;
      const b = farbBereich[e.art] || "sonstige";
      if (!gruppen[b]) gruppen[b] = MONATE.map(() => 0);
      gruppen[b][Number(String(e.datum).slice(5, 7)) - 1] += e.betrag;
    }
    const reihen = BEREICH_REIHE.filter((b) => gruppen[b]).map((b) => ({ name: this._bName(b, true), farbe: this._bFarbe(b), werte: gruppen[b].map((v) => Math.round(v * 100) / 100) }));
    const summen = MONATE.map((_, i) => reihen.reduce((s, r) => s + r.werte[i], 0));
    const diagramm = this._saeulen({ labels: MONATE, reihen, breite: this._wHalb, hoehe: 190, fmt: (v) => eur(v), achsFmt: (v) => fmtZahl(v, 0) })
      + (reihen.length > 1 ? this._legende(reihen.map((r) => [r.name, r.farbe])) : "")
      + this._tabelle(["Monat", ...reihen.map((r) => r.name), "Summe"], MONATE.map((m, i) => [m, ...reihen.map((r) => eur(r.werte[i])), eur(summen[i])]));
    const arten = `<div class="tab-scroll"><table class="liste"><thead><tr><th>Art</th><th class="zahl">Einträge</th><th class="zahl">Summe</th></tr></thead><tbody>${(j.je_art || []).map((a) => `<tr><td><ha-icon class="mini" icon="${esc(this._zz?.arten_icons?.[a.art] || "mdi:circle-small")}"></ha-icon> ${esc(a.name)}</td><td class="zahl">${fmtZahl(a.anzahl, 0)}</td><td class="zahl">${eur(a.summe)}</td></tr>`).join("")}</tbody></table></div>`;
    const mehrere = (j.je_person || []).length > 1 || this._aktivePersonen.length > 1;
    const personen = mehrere ? `<div class="tab-scroll"><table class="liste"><thead><tr><th>Person</th><th class="zahl">Einträge</th><th class="zahl">Summe</th></tr></thead><tbody>${(j.je_person || []).map((p) => `<tr><td>${p.person ? `<i class="punkt" style="background:${this._personFarbe(p.person)}"></i>` : ""}${esc(this._personName(p.person))}</td><td class="zahl">${fmtZahl(p.anzahl, 0)}</td><td class="zahl">${eur(p.summe)}</td></tr>`).join("")}</tbody></table></div><div class="klein">Kinder unter 18 zahlen keine Zuzahlungen (außer Fahrkosten) – ihr Anteil ist daher meist 0.</div>` : "";
    return `<div class="diagramm-raster">${this._karte(`Zuzahlungen ${j.jahr} je Monat`, diagramm, "nur angerechnete Zuzahlungen, nach Bereich")}${this._karte("Nach Art", arten)}${personen ? this._karte("Nach Person", personen) : ""}</div>`;
  }

  _zzListe(j) {
    const liste = (j.eintraege || []).slice().reverse();
    if (!liste.length) return `<div class="leer klein">Für ${j.jahr} sind noch keine Zuzahlungen bekannt. Sie kommen aus der Patientenquittung der Kasse – oder trag unten Belege ein.</div>`;
    const index = new Map((this._d?.zeilen || []).map((x) => [x.id, x]));
    const mehrere = this._aktivePersonen.length > 1;
    const html = liste.map((e) => {
      const z = e.zeile ? index.get(e.zeile) : null;
      const was = e.quelle === "beleg"
        ? [e.ort, e.preis ? `Preis ${eur(e.preis)}` : "", e.tage ? tage(e.tage) : "", e.notiz].filter(Boolean).join(" · ")
        : (z ? [z.e ? this._erbName(z.e) : "", (z.am || []).map((m) => m.n).filter(Boolean).slice(0, 2).join(", ")].filter(Boolean).join(" · ") : "");
      const chips = [
        e.quelle === "beleg" ? this._chip("eigener Beleg", "mdi:receipt-text-outline") : this._chip(QUELLE_ART[z?.qa] || "Kassendaten", "mdi:bank-outline"),
        e.berechnet ? this._chip("ausgerechnet", "mdi:calculator") : "",
        !e.zaehlt ? this._chip(e.doppelt ? "doppelt – zählt einmal" : "zählt nicht", "mdi:minus-circle-outline", "aus") : "",
      ].join("");
      const knoepfe = e.quelle === "beleg" ? `<div class="klein quelle-zeile"><button class="link" data-aktion="zz-beleg-bearbeiten" data-id="${esc(e.id)}">bearbeiten</button> · <button class="link" data-aktion="zz-beleg-loeschen" data-id="${esc(e.id)}">löschen</button></div>` : "";
      return `<div class="leistung${e.zaehlt ? "" : " zz-aus"}"><div class="l-datum">${datum(e.datum)}</div><div class="l-inhalt"><div class="l-kopf"><b class="geld">${eur(e.betrag)}</b> <span>${esc(this._zzArt(e))}</span>${chips}${mehrere ? `<span class="klein">${esc(this._personName(e.person))}</span>` : ""}</div>${was ? `<div class="klein">${esc(was)}</div>` : ""}${e.grund ? `<div class="klein">${esc(e.grund)}</div>` : ""}${knoepfe}</div></div>`;
    }).join("");
    const n = j.nicht_angerechnet || {};
    const nicht = [
      n.keine_zuzahlung?.anzahl ? `${eur(n.keine_zuzahlung.summe)} keine gesetzliche Zuzahlung (z. B. Eigenanteil Zahnersatz)` : "",
      n.doppelt?.anzahl ? `${mz(n.doppelt.anzahl, "Beleg", "Belege")} auch in den Kassendaten (${eur(n.doppelt.summe)} zählen einmal)` : "",
      n.ausgelassen?.anzahl ? `${eur(n.ausgelassen.summe)} nicht gezählt – Einstellung „${this._zz?.quellen?.[j.einstellungen?.quelle] || ""}“` : "",
    ].filter(Boolean);
    return `<details class="neu" data-zz="liste"${this._zzIstOffen("liste", false) ? " open" : ""}><summary>Alle Einträge ${j.jahr} (${fmtZahl(liste.length, 0)})</summary>
      ${nicht.length ? `<div class="klein">Nicht angerechnet: ${esc(nicht.join(" · "))}</div>` : ""}<div class="zz-liste">${html}</div></details>`;
  }

  _zzHaushaltForm(j) {
    const z = this._zz || {};
    const e = j.einstellungen || {};
    const einnahmen = [...(e.einnahmen || []), { name: "", betrag: "" }, { name: "", betrag: "" }];
    // je Jahr merken: ohne Einnahmen steht das Formular offen, sonst zu
    const offen = this._zzIstOffen(`haushalt:${j.jahr}`, j.status === "einnahmen_fehlen" && !j.verjaehrt && Number(j.jahr) <= Number(heuteIso().slice(0, 4)));
    const merk = !j.eingestellt && (j.uebernommen_aus || j.einnahmen_aus) ? ` · vorausgefüllt aus ${j.einnahmen_aus || j.uebernommen_aus}` : "";
    const auswahl = (name, werte, gewaehlt) => `<select name="${name}">${Object.entries(werte || {}).map(([k, v]) => `<option value="${esc(k)}" ${k === gewaehlt ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>`;
    return `<details class="neu" data-zz="haushalt:${j.jahr}"${offen ? " open" : ""}><summary>Haushalt und Einnahmen ${j.jahr}${esc(merk)}</summary>
      <form data-form="zz-jahr" data-id="${j.jahr}" class="formular">
        <small>Bruttoeinnahmen aller im Haushalt im Kalenderjahr ${j.jahr} (du, Ehe- oder Lebenspartner, Kinder): Gehälter und Renten brutto, Einnahmen aus Vermietung, Zinsen und Kapitalerträge. Kinder-, Pflege- und Wohngeld zählen nicht. Die Integration zählt alles zusammen.</small>
        ${einnahmen.map((x, i) => `<div class="breit-feld zz-paar"><label>Einnahme ${i + 1}<input name="e_name_${i}" value="${esc(x.name)}" placeholder="z. B. Gehalt brutto"></label><label>Betrag im Jahr (€)<input name="e_betrag_${i}" inputmode="decimal" value="${x.betrag !== "" ? esc(fmtEingabe(x.betrag)) : ""}" placeholder="0,00"></label></div>`).join("")}
        ${(e.einnahmen || []).length ? `<div class="breit-feld klein">Summe: <b>${eur((e.einnahmen || []).reduce((s, x) => s + Number(x.betrag || 0), 0))}</b> – mehr Zeilen gibt es nach dem Speichern.</div>` : ""}
        <label class="zeile"><input type="checkbox" name="partner" ${e.partner ? "checked" : ""}> Ehe- oder Lebenspartner im Haushalt</label>
        <label>Kinder<input type="number" name="kinder" min="0" max="20" step="1" value="${Number(e.kinder || 0)}"></label>
        <label>weitere Angehörige<input type="number" name="weitere" min="0" max="20" step="1" value="${Number(e.weitere || 0)}"></label>
        <label class="zeile"><input type="checkbox" name="chronisch" ${e.chronisch ? "checked" : ""}> jemand im Haushalt ist schwerwiegend chronisch krank (1 %)</label>
        <label>Zuzahlungen zählen aus${auswahl("quelle", z.quellen, e.quelle || "beides")}</label>
        <label>Antrag bei der Kasse${auswahl("antrag", z.antrag, e.antrag || "offen")}</label>
        <label>Datum zum Antrag<input type="date" name="antrag_datum" value="${esc(e.antrag_datum || "")}"></label>
        <label>erstattet (€)<input name="erstattet" inputmode="decimal" value="${e.erstattet ? esc(fmtEingabe(e.erstattet)) : ""}" placeholder="0,00"></label>
        <label class="breit-feld">Notiz<textarea name="notiz" rows="2">${esc(e.notiz || "")}</textarea></label>
        <small>Kinder zählen bis zum Jahr, in dem sie 18 werden, danach, solange sie familienversichert sind. Partner ohne Trauschein zählen nicht. Schwerwiegend chronisch krank: seit mindestens einem Jahr mindestens einmal im Quartal wegen derselben Krankheit in ärztlicher Behandlung und z. B. Pflegegrad 3, GdB 60 oder eine dauerhafte Versorgung nötig – die Kasse braucht dazu eine Bescheinigung vom Arzt. Dann gilt 1 % für den ganzen Haushalt.</small>
        <div class="knoepfe"><button class="knopf" type="submit">Speichern</button>${j.eingestellt ? `<button class="knopf flach" type="button" data-aktion="zz-jahr-loeschen" data-jahr="${j.jahr}">Angaben ${j.jahr} löschen</button>` : ""}</div>
      </form></details>`;
  }

  _zzBelegForm(j) {
    const z = this._zz || {};
    const b = this._zzBearbeiten ? (j.eintraege || []).find((e) => e.id === this._zzBearbeiten && e.quelle === "beleg") : null;
    const heute = heuteIso();
    const r = (z.regeln || {})[j.jahr >= 2027 ? "ab_2027" : "bis_2026"] || {};
    const offen = b ? true : this._zzIstOffen("beleg", false);
    const vorgabe = b?.datum || (String(j.jahr) === heute.slice(0, 4) ? heute : "");
    const arten = Object.entries(z.arten || {}).map(([k, n]) => `<option value="${esc(k)}" ${k === (b?.art || "arznei") ? "selected" : ""}>${esc(n)}</option>`).join("");
    return `<details class="neu" data-zz="beleg"${offen ? " open" : ""}><summary>${b ? `Beleg vom ${datum(b.datum)} bearbeiten` : `Beleg eintragen (${j.jahr})`}</summary>
      <form data-form="zz-beleg" data-id="${esc(b?.id || "")}" class="formular">
        <label>Datum<input type="date" name="datum" value="${esc(vorgabe)}" min="${j.jahr}-01-01" max="${j.jahr}-12-31" required></label>
        ${this._personAuswahl("person", b ? b.person : (this._person !== "alle" ? this._person : ""), "ohne Zuordnung")}
        <label>Art<select name="art">${arten}</select></label>
        <label>Zuzahlung laut Quittung (€)<input name="betrag" inputmode="decimal" value="${b && !b.berechnet ? esc(fmtEingabe(b.betrag)) : ""}" placeholder="${b?.berechnet ? esc(`${fmtEingabe(b.betrag)} (ausgerechnet)`) : "z. B. 5,00"}"></label>
        <label>oder Preis (€) zum Ausrechnen<input name="preis" inputmode="decimal" value="${b?.preis ? esc(fmtEingabe(b.preis)) : ""}" placeholder="Apothekenpreis"></label>
        <label>oder Tage (Krankenhaus, Reha)<input type="number" name="tage" min="0" max="366" step="1" value="${b?.tage || ""}"></label>
        <label>Abgabestelle<input name="ort" value="${esc(b?.ort || "")}" placeholder="Apotheke, Praxis, Klinik"></label>
        <label class="breit-feld">Notiz<input name="notiz" value="${esc(b?.notiz || "")}"></label>
        <small>Am genauesten ist der Betrag auf der Quittung. Ohne Betrag rechnet die Integration die gesetzliche Zuzahlung ${j.jahr} aus: 10 % des Preises, mindestens ${eur(r.min)}, höchstens ${eur(r.max)} je Packung, Hilfsmittel oder Fahrt (nie mehr als der Preis); Heilmittel und häusliche Krankenpflege 10 % plus ${eur(r.verordnung)} je Verordnung; Krankenhaus und Reha ${eur(r.tag)} je Tag (Krankenhaus höchstens ${z.kh_tage_max || 28} Tage im Jahr). Steht der Beleg mit gleichem Betrag auch in den Kassendaten, zählt er einmal.</small>
        <div class="knoepfe"><button class="knopf" type="submit">${b ? "Änderung speichern" : "Beleg speichern"}</button>${b ? `<button class="knopf flach" type="button" data-aktion="zz-beleg-abbrechen">Abbrechen</button>` : ""}</div>
      </form></details>`;
  }

  /* Zugeklappte Erklärung oben im Reiter: wie die Befreiung funktioniert, welche Summen gebildet werden, Freibeträge
     je Jahr, was die Kasse braucht, Fristen, Vorauszahlung und die Änderungen ab 2027 – jeweils mit Quelle. */
  _zzErklaert() {
    const z = this._zz || {};
    const r26 = (z.regeln || {}).bis_2026 || {};
    const r27 = (z.regeln || {}).ab_2027 || {};
    const werte = Object.entries(z.werte || {}).sort(([a], [b]) => Number(b) - Number(a));
    const vorbehalt = werte.find(([, w]) => w.vorbehalt);
    const dieses = Number(heuteIso().slice(0, 4));
    const teil = (titel, html, quellen = []) => `<h4>${titel}</h4>${html}${quellen.map((q) => this._quelle(q)).join("")}`;
    const inhalt = [
      teil("Kurz", `<p>Gesetzlich Versicherte zahlen je Kalenderjahr höchstens <b>2 %</b> der Bruttoeinnahmen des Haushalts (nach Freibeträgen) an Zuzahlungen – <b>1 %</b>, wenn mindestens eine Person im Haushalt schwerwiegend chronisch krank ist; das gilt dann für die ganze Familie. Was darüber liegt, erstattet die Krankenkasse auf Antrag, und für den Rest des Jahres gibt es einen Befreiungsausweis.</p>`, ["zuzahlung", "zz_chroniker"]),
      teil("Diese Summen werden gebildet", `<ol class="klein-liste">
          <li><b>Bruttoeinnahmen</b> aller im Haushalt im Kalenderjahr: Gehälter und Renten brutto, Einnahmen aus Vermietung, Zinsen und Kapitalerträge. Kinder-, Pflege- und Wohngeld zählen nicht.</li>
          <li><b>minus Freibeträge:</b> Ehe- oder Lebenspartner 15 % der Bezugsgröße, jeder weitere Angehörige 10 %, jedes Kind der steuerliche Kinderfreibetrag (Tabelle unten). Kinder zählen bis zum Jahr, in dem sie 18 werden, danach, solange sie familienversichert sind.</li>
          <li>davon <b>2 % bzw. 1 %</b> = Belastungsgrenze.</li>
          <li><b>Summe aller gesetzlichen Zuzahlungen</b> aller im Haushalt im selben Jahr.</li>
          <li>Ist die Summe größer als die Grenze → <b>Antrag</b> stellen.</li></ol>
        <p>Beispiel der Verbraucherzentrale (2026): 75.000 € brutto, Ehepaar mit 2 Kindern → 75.000 € − 7.119 € − 2 × 9.756 € = 48.369 € → Grenze 967,38 € (bei 1 %: 483,69 €). Mit euren Zahlen rechnet das der Reiter je Jahr unter „So wird gerechnet“.</p>
        <div class="tab-scroll"><table class="liste"><thead><tr><th>Jahr</th><th class="zahl">Bezugsgröße</th><th class="zahl">Partner (15 %)</th><th class="zahl">weitere (10 %)</th><th class="zahl">je Kind</th></tr></thead><tbody>${werte.map(([jahr, w]) => `<tr><td>${esc(jahr)}${w.vorbehalt ? " *" : ""}</td><td class="zahl">${eur(w.bezugsgroesse)}</td><td class="zahl">${eur(w.partner)}</td><td class="zahl">${eur(w.weitere)}</td><td class="zahl">${eur(w.kind)}</td></tr>`).join("")}</tbody></table></div>
        ${vorbehalt ? `<div class="klein">* ${esc(vorbehalt[1].vorbehalt)}</div>` : ""}`, ["zz_verbraucher", "zz_freibetraege", "zz_2027", "zz_kind_2027"]),
      teil("Was zählt – und was nicht", `<p>Angerechnet werden die gesetzlichen Zuzahlungen aller im Haushalt: Arznei- und Verbandmittel, Heilmittel (z. B. Physiotherapie), Hilfsmittel, Krankenhaus und Reha, Fahrkosten, häusliche Krankenpflege und Haushaltshilfe. Nicht angerechnet: Eigenanteile beim Zahnersatz, Mehrkosten über dem Festbetrag, rezeptfreie oder privat bezahlte Mittel und Leistungen.</p>`, ["zz_anrechenbar"]),
      teil("Was die Krankenkasse braucht", `<ul class="klein-liste">
          <li>den <b>Antrag</b> auf Befreiung bzw. Erstattung – je Kalenderjahr einen,</li>
          <li><b>Einkommensnachweise</b> aller im Haushalt (z. B. Lohnabrechnungen, Steuer- oder Rentenbescheid),</li>
          <li>die <b>Quittungen</b> mit Namen – viele Apotheken drucken eine Jahresaufstellung,</li>
          <li>für 1 % die <b>Bescheinigung vom Arzt</b> über die schwerwiegende chronische Erkrankung.</li></ul>
        <p>Kinder unter 18 zahlen keine Zuzahlungen – außer Fahrkosten.</p>`, ["zz_verbraucher"]),
      teil("Fristen und Vorauszahlung", `<p>Für vergangene Jahre erstattet die Kasse bis vier Jahre nach Jahresende – die Ansprüche aus ${dieses - 4} verjähren am 31.12.${dieses}. Ein schriftlicher Antrag hemmt die Verjährung. Die Kachel „Frist“ zeigt das Datum je Jahr.</p>
        <p><b>Vorauszahlung:</b> Wer sicher über die Grenze kommt, zahlt sie vorab und ist ab dem ersten Rezept befreit – bei der DAK für das kommende Jahr vom 15.09. bis 31.12. Das lohnt sich nur, wenn die Grenze wirklich erreicht wird; ab September steht dafür hier eine Schätzung fürs kommende Jahr.</p>`, ["zz_verjaehrung", "zz_vorauszahlung"]),
      teil("Ab 1. Januar 2027: Zuzahlungen +50 %", `<p>Je Packung 10 % des Preises, mindestens ${eur(r27.min)} statt ${eur(r26.min)}, höchstens ${eur(r27.max)} statt ${eur(r26.max)}; Krankenhaus ${eur(r27.tag)} statt ${eur(r26.tag)} je Tag; Heilmittel 10 % plus ${eur(r27.verordnung)} statt ${eur(r26.verordnung)} je Verordnung. Die Belastungsgrenze bleibt bei 2 % bzw. 1 % – sie ist mit höheren Zuzahlungen nur schneller erreicht.</p>`, ["zz_regeln_2027"]),
    ].join("");
    return `<details class="neu zz-erklaert" data-zz="erklaert"${this._zzIstOffen("erklaert", false) ? " open" : ""}><summary>Zuzahlungsbefreiung – kurz erklärt (Rechnung, Freibeträge, Antrag, Fristen)</summary><div class="zz-erklaert-text">${inhalt}</div></details>`;
  }

  // ------------------------------------------------------------------ Tab: Kommunikation

  _tab_kommunikation() {
    const w = this._d?.wissen || {};
    const alle = this._komm();
    const f = this._kfilter; const q = norm(f.text);
    const liste = alle.filter((c) => (!f.richtung || c.richtung === f.richtung) && (!f.grund || c.grund === f.grund) && (!f.kanal || c.kanal === f.kanal)
      && (!f.jahr || String(c.datum || "").startsWith(f.jahr)) && (!q || this._treffer(norm([c.betreff, c.notiz, c.auszug, c.von, c.an].join(" ")), q)));
    const jahr = heuteIso().slice(0, 4);
    const letzte = alle[0];
    const kacheln = [
      this._kachel("Einträge", fmtZahl(alle.length, 0), `${fmtZahl(alle.filter((c) => String(c.datum || "").startsWith(jahr)).length, 0)} in ${jahr}`, "mdi:email-multiple-outline"),
      this._kachel("von der Kasse", fmtZahl(alle.filter((c) => c.richtung === "eingang").length, 0), "Mails, Schreiben, Postfach", "mdi:arrow-down-bold-circle-outline"),
      this._kachel("an die Kasse", fmtZahl(alle.filter((c) => c.richtung === "ausgang").length, 0), "eigene Mails, Anrufe, Anträge", "mdi:arrow-up-bold-circle-outline"),
      this._kachel("Letzter Kontakt", datum(letzte?.datum), esc(w.gruende?.[letzte?.grund] || ""), "mdi:calendar"),
    ].join("");
    const zaehl = (fn) => { const c = {}; alle.forEach((x) => { const k = fn(x); if (k) c[k] = (c[k] || 0) + 1; }); return c; };
    const opt = (wert, text, an) => `<option value="${esc(wert)}" ${an ? "selected" : ""}>${esc(text)}</option>`;
    const nG = zaehl((c) => c.grund); const nK = zaehl((c) => c.kanal); const nJ = zaehl((c) => String(c.datum || "").slice(0, 4));
    const filter = `<div class="filter">
      <select data-pebs-az data-filter="_kfilter.richtung">${opt("", "alle Richtungen", !f.richtung)}${Object.entries(w.richtungen || {}).map(([k, v]) => opt(k, v, f.richtung === k)).join("")}</select>
      <select data-pebs-az data-filter="_kfilter.grund">${opt("", "alle Gründe", !f.grund)}${Object.keys(nG).sort((a, b) => nG[b] - nG[a]).map((k) => opt(k, `${w.gruende?.[k] || k} (${nG[k]})`, f.grund === k)).join("")}</select>
      <select data-pebs-az data-filter="_kfilter.kanal">${opt("", "alle Wege", !f.kanal)}${Object.keys(nK).map((k) => opt(k, `${w.kanaele?.[k] || k} (${nK[k]})`, f.kanal === k)).join("")}</select>
      <select data-filter="_kfilter.jahr">${opt("", "alle Jahre", !f.jahr)}${Object.keys(nJ).sort().reverse().map((k) => opt(k, `${k} (${nJ[k]})`, f.jahr === k)).join("")}</select>
      <input type="search" data-filter="_kfilter.text" data-fokus="ktext" placeholder="Betreff, Text …" value="${esc(f.text)}"><span class="anzahl">${liste.length} Einträge</span></div>`;
    const zeilen = liste.slice(0, this._offen.has("komm-alle") ? 2000 : 80).map((c) => {
      const link = c.link ? `<a href="${esc(c.link)}" target="_blank" rel="noopener"${pebsPaperless(c.link, c.betreff)}><ha-icon icon="mdi:open-in-new"></ha-icon> öffnen</a>` : "";
      return `<div class="komm" data-anker="c:${esc(c.id)}"><div class="l-datum">${datum(c.datum)}${c.zeit && String(c.zeit).length > 10 ? `<small>${esc(String(c.zeit).slice(11, 16))}</small>` : ""}</div>
        <ha-icon class="richtung r-${esc(c.richtung)}" icon="${RICHTUNG_ICON[c.richtung] || "mdi:circle-small"}" title="${esc(w.richtungen?.[c.richtung] || "")}"></ha-icon>
        <div class="l-inhalt"><div class="l-kopf"><b>${esc(c.betreff)}</b>${this._cz(`komm:${c.id}`)}</div>
          <div class="klein"><span class="chip"><ha-icon icon="${esc(w.gruende_icons?.[c.grund] || "mdi:tag-outline")}"></ha-icon>${esc(w.gruende?.[c.grund] || c.grund)}</span> <ha-icon class="mini" icon="${KANAL_ICON[c.kanal] || "mdi:dots-horizontal"}"></ha-icon> ${esc(w.kanaele?.[c.kanal] || c.kanal)}${c.von && c.richtung === "eingang" ? ` · ${esc(c.von)}` : ""}${(c.anhaenge || []).length ? ` · <ha-icon class="mini" icon="mdi:paperclip"></ha-icon>${c.anhaenge.length}` : ""}${this._person === "alle" && c.person && this._aktivePersonen.length > 1 ? ` · ${esc(this._personName(c.person))}` : ""}</div>
          ${c.auszug ? `<div class="auszug">${esc(c.auszug)}</div>` : ""}${c.notiz ? `<div class="notiz"><ha-icon icon="mdi:note-text-outline"></ha-icon> ${esc(c.notiz)}</div>` : ""}
          <div class="klein quelle-zeile">${esc(QUELLE_NAME[c.quelle] || c.quelle || "")} ${link}${c.eigen ? ` · <button class="link" data-aktion="komm-loeschen" data-id="${esc(c.id)}">löschen</button>` : ""}</div>${this._eintragWg(`komm:${c.id}`, `Krankenkasse: ${c.betreff || "Eintrag"} (${datum(c.datum)})`, ".komm", true)}</div></div>`;
    }).join("");
    return `<div class="kacheln">${kacheln}</div>
      <div class="diagramm-raster">${this._kommDiagramme(this._wHalb)}</div>
      ${filter}<div class="komm-liste">${zeilen || `<div class="leer klein">Keine Einträge. Mails von und an die Kasse kommen über die IMAP-Integration, Schreiben aus Paperless.</div>`}</div>
      ${liste.length > 80 && !this._offen.has("komm-alle") ? `<div class="mitte"><button class="knopf flach" data-aktion="aufklappen" data-id="komm-alle" data-pebs-weiter>alle ${liste.length} zeigen</button></div>` : ""}
      <details class="neu"><summary>Eintrag hinzufügen (z. B. Telefonat)</summary>
        <form data-form="kommunikation" class="formular">
          <label>Datum<input type="date" name="datum" value="${heuteIso()}" required></label>
          <label>Richtung<select data-pebs-az name="richtung">${Object.entries(w.richtungen || {}).map(([k, v]) => `<option value="${esc(k)}" ${k === "ausgang" ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></label>
          <label>Weg<select data-pebs-az name="kanal">${Object.entries(w.kanaele || {}).map(([k, v]) => `<option value="${esc(k)}" ${k === "telefon" ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></label>
          <label>Grund<select data-pebs-az name="grund"><option value="">aus dem Betreff erkennen</option>${Object.entries(w.gruende || {}).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join("")}</select></label>
          ${this._personAuswahl("person", this._person !== "alle" ? this._person : "", "alle/keine")}
          <label class="breit-feld">Betreff<input name="betreff" placeholder="z. B. Rückfrage zum Hilfsmittelantrag"></label>
          <label class="breit-feld">Notiz<textarea name="notiz" rows="2" placeholder="Ergebnis, Ansprechpartner, Vorgangsnummer …"></textarea></label>
          <div class="knoepfe"><button class="knopf" type="submit">Speichern</button></div>
        </form></details>`;
  }

  // ------------------------------------------------------------------ Tab: Dokumente & Import

  _tab_dokumente() {
    const d = this._d || {};
    const e = d.einstellungen || {};
    const quellen = (d.status || {}).quellen || {};
    const doks = this._dokListe();
    const quelleZeile = (name, q, icon) => {
      if (!q) return "";
      const z = q.zustand || "–";
      const teile = [];
      if (q.dateien !== undefined) teile.push(`${q.dateien} Dateien`);
      if (q.treffer !== undefined) teile.push(`${q.treffer} Treffer`);
      if (q.relevant !== undefined) teile.push(`${q.relevant} ausgewertet`);
      if (q.neu_gelesen) teile.push(`${q.neu_gelesen} neu gelesen`);
      if (q.kommunikation) teile.push(`${q.kommunikation.treffer} Mails mit der Kasse`);
      if (q.dokumente) teile.push(`${q.dokumente.treffer} Mails mit PDF`);
      if ((q.ordner || []).length) teile.push(`Ordner: ${q.ordner.map((o) => `${o}${(q.zentral || []).includes(o) ? " (peBs Ordnerstruktur)" : ""}`).join(", ")}${q.automatisch ? " (automatisch gefunden)" : ""}`);
      if ((q.fehlend || []).length) teile.push(`fehlt: ${q.fehlend.join(", ")}`);
      return `<tr><td><ha-icon class="mini" icon="${icon}"></ha-icon> ${esc(name)}${q.name ? ` <span class="klein">${esc(q.name)}</span>` : ""}</td><td>${z === "ok" ? this._status("gut", "verbunden", "mdi:check-circle-outline") : z === "fehler" ? this._status("kritisch", "Fehler", "mdi:alert-circle-outline") : `<span class="klein">${esc(z)}</span>`}</td><td class="klein">${esc(teile.join(" · "))}${q.text ? ` ${esc(q.text)}` : ""}</td></tr>`;
    };
    const liste = doks.map((x) => {
      const icon = { leistungsauskunft: "mdi:file-table-outline", medikationsliste: "mdi:pill", patientenquittung: "mdi:receipt-text-outline", krankmeldung: "mdi:bed-outline", leer: "mdi:file-hidden" }[x.art] || "mdi:file-document-outline";
      const oeffnen = x.quelle === "datei" ? `<button class="link" data-aktion="datei-oeffnen" data-name="${esc(x.key.slice(6))}"${pebsAnsehen({ pfad: `/api/${DOMAIN}/datei/${encodeURIComponent(x.key.slice(6))}`, titel: x.titel || x.key.slice(6) })}><ha-icon icon="mdi:file-eye-outline"></ha-icon> öffnen</button>`
        : x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener"${pebsPaperless(x.url, x.titel)}><ha-icon icon="mdi:open-in-new"></ha-icon> öffnen</a>` : "";
      const bereiche = Object.entries(x.bereiche || {}).map(([b, n]) => `${esc(this._bName(b, true))} ${n}`).join(", ");
      return `<div class="dok ${x.ausgeblendet ? "aus" : ""}"><ha-icon class="e-icon" icon="${icon}"></ha-icon>
        <div class="l-inhalt"><div class="l-kopf"><b>${esc(x.titel)}</b>${this._cz(`dok:${x.key}`)}${this._chip(x.art_name)}${x.ausgeblendet ? this._chip("ausgeblendet", "mdi:eye-off-outline") : ""}</div>
          <div class="klein">${esc(QUELLE_NAME[x.quelle] || x.quelle)}${x.datenstand ? ` · Datenstand ${datum(x.datenstand)}` : x.datum ? ` · ${datum(x.datum)}` : ""}${x.zeitraum?.von ? ` · Zeitraum ${zeitraum(x.zeitraum.von, x.zeitraum.bis)}` : ""}</div>
          <div class="klein">${[x.zeilen ? `${mz(x.zeilen, "Leistung", "Leistungen")}${bereiche ? ` (${bereiche})` : ""}` : "", x.krankmeldungen ? mz(x.krankmeldungen, "Krankmeldung", "Krankmeldungen") : "", x.unsicher ? `${x.unsicher} unsicher gelesen` : "", x.weg === "text" ? "aus dem Text gelesen" : ""].filter(Boolean).join(" · ")}</div>
          ${(x.hinweise || []).map((h) => `<div class="klein warn">${esc(h)}</div>`).join("")}
          ${this._eintragWg(`dok:${x.key}`, `Dokument: ${x.titel}`, ".dok", true)}
          ${this._verbundHtml(`dok:${x.key}`, String(x.key || "").startsWith("paperless:") ? [x.key] : [])}
          <div class="dok-aktionen">${oeffnen}
            ${!x.person && !x.ausgeblendet && (x.zeilen || x.krankmeldungen) && this._imBerater() ? `<button class="knopf" data-aktion="berater" data-gruppe="person" data-id="${esc(this._dokKennung(x.key))}"><ha-icon icon="mdi:account-tie-voice-outline"></ha-icon>Für wen? Im Berater entscheiden</button>` : ""}
            <span class="dok-person"><select data-pebs-az data-dokperson="${esc(x.key)}"><option value="">Person: automatisch</option>${this._aktivePersonen.map((p) => `<option value="${esc(p.key)}" ${x.manuell_zugeordnet && x.person === p.key ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select><button class="link" data-aktion="dok-person" data-dok="${esc(x.key)}">zuordnen</button>${!x.manuell_zugeordnet && x.person ? ` <span class="klein">erkannt: ${esc(this._personName(x.person))}</span>` : ""}</span>
            ${x.quelle === "datei" && e.paperless ? `<button class="link" data-aktion="an-paperless" data-dok="${esc(x.key)}"><ha-icon icon="mdi:send-outline"></ha-icon> an Paperless</button>` : ""}
            <button class="link" data-aktion="dok-aus" data-dok="${esc(x.key)}" data-wert="${x.ausgeblendet ? "0" : "1"}"><ha-icon icon="${x.ausgeblendet ? "mdi:eye-outline" : "mdi:eye-off-outline"}"></ha-icon> ${x.ausgeblendet ? "einblenden" : "nicht auswerten"}</button></div>
        </div></div>`;
    }).join("");
    const ablage = this._assistentDa()
      ? `<section class="ablage"><ha-icon icon="mdi:cloud-upload-outline"></ha-icon>
        <div><b>Hochladen über den peBs Assistent</b><div class="klein">Leistungsauskunft, Patientenquittung, Medikationsliste oder Krankmeldung (AU) – hierher ziehen oder „Hochladen“. Der Assistent legt die Datei in Paperless ab und gibt sie nach der Texterkennung sofort hierher weiter; die Person wird erkannt (sonst unten am Dokument zuordnen). Ein Link führt zurück.</div></div>
        <div class="ablage-knoepfe"><button class="knopf" data-aktion="zu-hochladen"><ha-icon icon="mdi:file-upload-outline"></ha-icon><span>Hochladen</span></button></div>
        <div class="hochgeladen klein"></div></section>`
      : `<section class="ablage"><ha-icon icon="mdi:cloud-upload-outline"></ha-icon>
        <div><b>PDF hierher ziehen oder auswählen</b><div class="klein">Leistungsauskunft, Patientenquittung, Medikationsliste oder Krankmeldung (AU). Die Datei wird im Home-Assistant-Ordner „${esc((e.ordner || "").split("/").pop() || "pebs_kk_leistungen")}“ gespeichert und sofort ausgewertet.</div></div>
        <div class="ablage-knoepfe">${this._personAuswahl("hochladen_person", "", "Person automatisch erkennen")}<label class="knopf"><ha-icon icon="mdi:file-upload-outline"></ha-icon><span>Datei wählen</span><input type="file" accept=".pdf,application/pdf,.txt" multiple hidden></label></div>
        <div class="hochgeladen klein"></div></section>`;
    return `${ablage}
      <h3>Quellen</h3><div class="tab-scroll"><table class="liste"><tbody>
        ${quelleZeile("Ordner in Home Assistant", quellen.ordner, "mdi:folder-outline")}${quelleZeile("Paperless-ngx", quellen.paperless, "mdi:file-search-outline")}${quelleZeile("Synology Drive", quellen.drive, "mdi:cloud-outline")}${quelleZeile("Mailpostfach", quellen.mail, "mdi:email-outline")}
      </tbody></table></div>
      <div class="klein">Zuletzt durchsucht: ${d.status?.letzter_abruf ? `${datum(d.status.letzter_abruf)} ${String(d.status.letzter_abruf).slice(11, 16)}` : "noch nicht"} · Quellen und Suchbegriffe unter Einstellungen → Geräte & Dienste → ${esc("peBs Krankenkassenleistungen")} → Konfigurieren.</div>
      <h3>Dokumente <span class="klein">${doks.length}</span></h3><div class="dok-liste">${liste || `<div class="leer klein">Noch keine Dokumente.</div>`}</div>`;
  }

  // ------------------------------------------------------------------ Tab: Personen

  _tab_personen() {
    const d = this._d || {};
    const alle = d.personen || [];
    const aktiv = alle.filter((p) => !p.ziel); const zus = alle.filter((p) => p.ziel);
    const haOpt = (gewaehlt) => `<option value="">keine</option>${(d.ha_personen || []).map((h) => `<option value="${esc(h.id)}" ${h.id === gewaehlt ? "selected" : ""}>${esc(h.name)}</option>`).join("")}`;
    const karte = (p) => `<div class="eintrag person-karte" data-anker="p:${esc(p.key)}"><div class="e-kopf" data-aktion="aufklappen" data-id="p:${esc(p.key)}"${PebsKlappen.kopf(this._offen.has(`p:${p.key}`))} tabindex="0">
        <i class="punkt gross" style="background:${this._personFarbe(p.key)}"></i>
        <div class="e-name"><b>${esc(p.name)}</b> ${p.manuell ? this._chip("selbst angelegt") : this._chip("aus Dokumenten erkannt", "mdi:file-account-outline")}
          <div class="klein">${p.kvnr_maske ? `Versichertennummer ${esc(p.kvnr_maske)} · ` : ""}${mz(p.dokumente, "Dokument", "Dokumente")} · ${mz(p.leistungen, "Leistung", "Leistungen")}${p.leistungen ? ` · Datenstand ${datum(p.datenstand)}` : ""}${p.person_entity ? ` · verknüpft mit ${esc((d.ha_personen || []).find((h) => h.id === p.person_entity)?.name || p.person_entity)}` : ""}</div></div></div>
      ${this._offen.has(`p:${p.key}`) ? `<div class="detail"><form data-form="person" data-id="${esc(p.key)}" class="formular">
        <label>Name<input name="name" value="${esc(p.name)}"></label>
        <label>Person in Home Assistant<select data-pebs-az name="person_entity">${haOpt(p.person_entity || "")}</select>${!p.person_entity && p.person_entity_vorschlag ? `<small>Vorschlag: ${esc((d.ha_personen || []).find((h) => h.id === p.person_entity_vorschlag)?.name || p.person_entity_vorschlag)}</small>` : ""}</label>
        <label>Farbe<input type="color" name="farbe" value="${esc(p.farbe || this._personFarbe(p.key))}"></label>
        <label>Zusammenführen in<select data-pebs-az name="zusammenfuehren_in"><option value="">– nicht zusammenführen –</option>${aktiv.filter((x) => x.key !== p.key).map((x) => `<option value="${esc(x.key)}">${esc(x.name)}</option>`).join("")}</select><small>z. B. wenn dieselbe Person doppelt erkannt wurde</small></label>
        <label class="breit-feld">Notiz<input name="notiz" value="${esc(p.notiz || "")}"></label>
        <div class="knoepfe"><button class="knopf" type="submit">Speichern</button>${p.manuell ? `<button class="knopf flach" type="button" data-aktion="person-loeschen" data-id="${esc(p.key)}">Person löschen</button>` : ""}</div>
      </form></div>${PebsKlappen.fuss(`data-aktion="aufklappen" data-id="p:${esc(p.key)}"`)}` : ""}</div>`;
    return `<div class="hinweis">Personen werden über die Versichertennummer in der Leistungsauskunft erkannt. Krankmeldungen, Mails und Schreiben ohne Versichertennummer werden über den Vornamen zugeordnet – sonst unter „Dokumente“ von Hand.</div>
      <div class="personen-liste">${aktiv.map(karte).join("") || `<div class="leer klein">Noch keine Personen – sie entstehen mit der ersten Leistungsauskunft oder hier von Hand.</div>`}</div>
      ${zus.length ? `<h3>Zusammengeführt</h3><ul class="klein-liste">${zus.map((p) => `<li>${esc(p.name)} → ${esc(this._personName(p.ziel))} <form data-form="person" data-id="${esc(p.key)}" class="inline"><input type="hidden" name="zusammenfuehren_in" value=""><button class="link" type="submit">trennen</button></form></li>`).join("")}</ul>` : ""}
      <details class="neu" ${aktiv.length ? "" : "open"}><summary>Person anlegen</summary>
        <form data-form="person" class="formular">
          <label>Name<input name="name" required placeholder="Vorname Nachname"></label>
          <label>Person in Home Assistant<select data-pebs-az name="person_entity">${haOpt("")}</select></label>
          <label>Farbe<input type="color" name="farbe" value="${this._farben[aktiv.length % 8]}"></label>
          <div class="knoepfe"><button class="knopf" type="submit">Anlegen</button></div>
          <small>Für Personen, deren Leistungsauskunft (noch) fehlt – z. B. um Krankmeldungen einzutragen.</small>
        </form></details>`;
  }

  // ------------------------------------------------------------------ Stil

  _css() {
    const dunkel = this._dunkel;
    return `
      :host { display: block; --ink: var(--primary-text-color, ${dunkel ? "#efefef" : "#191919"}); --ink2: var(--secondary-text-color, ${dunkel ? "#9c9c9c" : "#666666"});
        --gitter: ${dunkel ? "#303030" : "#e7e7e7"}; --basis: ${dunkel ? "#474747" : "#c2c2c2"}; --flaeche: var(--card-background-color, ${dunkel ? "#191919" : "#ffffff"});
        --rand: ${dunkel ? "rgba(255,255,255,.10)" : "rgba(11,11,11,.10)"}; --akzent: var(--primary-color, #257de0); --leerfeld: ${dunkel ? "#262626" : "#f1f1f1"};
        --wash: ${dunkel ? "rgba(255,255,255,.04)" : "rgba(11,11,11,.025)"}; --gut: ${dunkel ? "#53c556" : "#006c10"}; }
      ha-card { padding: 12px 16px 8px; position: relative; color: var(--ink); }
      .kopf { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
      .titel { font-size: 20px; font-weight: 600; }
      .unter { color: var(--ink2); font-size: 12px; margin: 2px 0 6px; }
      .warn { color: ${STATUS.kritisch}; }
      .knoepfe { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; } .knoepfe.mitte, .mitte { justify-content: center; text-align: center; margin: 8px 0; }
      .knopf { display: inline-flex; align-items: center; gap: 4px; border: 1px solid var(--akzent); background: var(--akzent); color: var(--text-primary-color, #fff); border-radius: 18px; padding: 5px 12px; font: inherit; font-size: 13px; cursor: pointer; white-space: nowrap; }
      .knopf.flach { background: transparent; color: var(--akzent); border-color: var(--rand); }
      .knopf.klein { font-size: 12px; padding: 3px 9px; }
      .knopf ha-icon { --mdc-icon-size: 18px; }
      .knopf.dreht ha-icon { animation: drehen 1s linear infinite; } @keyframes drehen { to { transform: rotate(360deg); } }
      .link { border: 0; background: none; color: var(--akzent); cursor: pointer; padding: 0; font: inherit; font-size: inherit; text-align: left; }
      .link ha-icon, .links ha-icon { --mdc-icon-size: 15px; vertical-align: -2px; }
      a { color: var(--akzent); text-decoration: none; }
      .personen-wahl { display: flex; gap: 6px; flex-wrap: wrap; margin: 2px 0 8px; }
      .pchip { border: 1px solid var(--rand); background: transparent; color: var(--ink); border-radius: 16px; padding: 4px 12px; font: inherit; font-size: 13px; cursor: pointer; display: inline-flex; align-items: center; gap: 6px; }
      .pchip.an { border-color: var(--akzent); background: color-mix(in srgb, var(--akzent) 12%, transparent); font-weight: 600; }
      .pchip i, .punkt { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; vertical-align: 0; } .punkt.gross { width: 14px; height: 14px; flex: none; }
      .suchzeile { display: flex; align-items: center; gap: 6px; border: 1px solid var(--rand); border-radius: 20px; padding: 2px 6px 2px 10px; margin: 4px 0; }
      .suchzeile ha-icon { --mdc-icon-size: 18px; color: var(--ink2); }
      .suchzeile input { border: 0; flex: 1; background: transparent; padding: 6px 2px; outline: none; }
      .suchzeile .x { border: 0; background: none; cursor: pointer; color: var(--ink2); padding: 2px; }
      .suchergebnis:not(:empty) { border: 1px solid var(--rand); border-radius: 12px; padding: 8px 10px; margin: 4px 0 8px; max-height: 420px; overflow: auto; }
      .such-gruppen { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 8px 16px; }
      .sg-kopf { font-weight: 600; font-size: 13px; margin-bottom: 2px; }
      .treffer { display: flex; gap: 6px; align-items: center; width: 100%; border: 0; background: none; color: var(--ink); text-align: left; padding: 4px 6px; border-radius: 8px; cursor: pointer; font: inherit; font-size: 12px; }
      .treffer:hover, .treffer:focus-visible { background: var(--wash); } .treffer.mehr { color: var(--akzent); }
      .treffer span:not(.bchip) { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      .tabs { display: flex; gap: 4px; overflow-x: auto; padding: 4px 0 8px; border-bottom: 1px solid var(--rand); scrollbar-width: thin; }
      .tab { display: inline-flex; align-items: center; gap: 4px; border: 0; background: transparent; color: var(--ink2); padding: 6px 10px; border-radius: 16px; cursor: pointer; white-space: nowrap; font: inherit; font-size: 13px; }
      .tab.an { background: color-mix(in srgb, var(--akzent) 14%, transparent); color: var(--akzent); font-weight: 600; }
      .tab ha-icon { --mdc-icon-size: 18px; }
      .inhalt { padding-top: 8px; }
      .meldung { background: color-mix(in srgb, var(--akzent) 14%, var(--card-background-color, var(--ha-card-background, #fff))); padding: 6px 10px; border-radius: 8px; margin-top: 8px; font-size: 13px;
        position: sticky; top: calc(var(--header-height, 56px) + var(--safe-area-inset-top, 0px) + 6px); z-index: 5; box-shadow: 0 2px 8px rgba(0,0,0,.14); }
      .meldung-knopf { font-size: 13px; font-weight: 600; margin-left: 6px; text-decoration: underline; text-underline-offset: 2px; vertical-align: baseline; }
      .meldung-knopf ha-icon { --mdc-icon-size: 15px; vertical-align: -2px; margin-right: 2px; }
      .fuss { color: var(--ink2); font-size: 11px; padding-top: 12px; text-align: center; }
      h3 { font-size: 15px; margin: 18px 0 6px; } h4 { font-size: 13px; margin: 12px 0 4px; }
      .leer { padding: 24px; text-align: center; color: var(--ink2); } .leer.klein { padding: 8px; font-size: 13px; } .leer ha-icon { --mdc-icon-size: 32px; }
      .klein, small { font-size: 12px; color: var(--ink2); }
      .gross { font-size: 22px; font-weight: 600; margin: 2px 0; }
      .kacheln { display: grid; grid-template-columns: repeat(auto-fill, minmax(155px, 1fr)); gap: 8px; }
      .kachel { border: 1px solid var(--rand); border-radius: 12px; padding: 10px; position: relative; min-width: 0; }
      .kachel.klickbar { cursor: pointer; } .kachel.klickbar:hover { background: var(--wash); }
      .kachel ha-icon { position: absolute; right: 8px; top: 8px; color: var(--ink2); --mdc-icon-size: 18px; }
      .k-titel { font-size: 12px; color: var(--ink2); padding-right: 22px; } .k-wert { font-size: 22px; font-weight: 600; margin: 2px 0; } .k-unter { font-size: 11px; color: var(--ink2); overflow-wrap: anywhere; }
      .raster { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 10px; margin-top: 12px; }
      .box { border: 1px solid var(--rand); border-radius: 12px; padding: 4px 12px 10px; min-width: 0; }
      .box h4 { margin-top: 8px; }
      ul.klein-liste, ul.diagnosen, ol.klein-liste { padding-left: 18px; margin: 4px 0; font-size: 13px; } ul.klein-liste li, ul.diagnosen li { margin: 2px 0; }
      ul.termine { list-style: none; padding: 0; margin: 4px 0; font-size: 13px; }
      ul.termine li { display: grid; grid-template-columns: minmax(80px, auto) 1fr; gap: 2px 10px; padding: 5px 0; border-bottom: 1px solid var(--rand); align-items: baseline; }
      ul.termine li > .klein:last-child { grid-column: 2; }
      .t-datum { font-variant-numeric: tabular-nums; white-space: nowrap; color: var(--ink2); font-size: 12px; }
      .chips { display: flex; flex-wrap: wrap; gap: 4px; margin: 4px 0; }
      .echip { border: 1px solid var(--rand); background: transparent; color: var(--ink); border-radius: 14px; padding: 2px 9px; font: inherit; font-size: 12px; cursor: pointer; display: inline-flex; align-items: center; gap: 3px; }
      .echip:hover { background: var(--wash); } .echip ha-icon { --mdc-icon-size: 14px; color: var(--ink2); }
      .chip { display: inline-flex; align-items: center; gap: 3px; font-size: 11px; border-radius: 10px; padding: 0 7px; border: 1px solid var(--rand); color: var(--ink2); white-space: nowrap; vertical-align: 1px; }
      .chip ha-icon { --mdc-icon-size: 13px; }
      .chip.aktuell { color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 45%, transparent); }
      .chip.verdacht { color: ${dunkel ? "#f2a66f" : "#a6501d"}; border-color: ${STATUS.ernst}; } .chip.aus { text-decoration: line-through; }
      .chip.st-dauerhaft { color: var(--ink); border-color: var(--basis); font-weight: 600; }
      .bchip { display: inline-flex; align-items: center; gap: 3px; font-size: 11px; color: var(--ink2); white-space: nowrap; margin-right: 4px; }
      .bchip i { display: inline-block; width: 8px; height: 8px; border-radius: 2px; } .bchip ha-icon { --mdc-icon-size: 14px; }
      .status { display: inline-flex; align-items: center; gap: 3px; font-size: 11px; font-weight: 600; color: var(--ink); border: 1px solid var(--f); border-radius: 10px; padding: 0 7px 0 4px; white-space: nowrap; }
      .status ha-icon { --mdc-icon-size: 14px; color: var(--f); }
      .hinweis { font-size: 12px; color: var(--ink2); background: var(--wash); border-radius: 8px; padding: 6px 10px; margin: 8px 0; }
      .hinweis-box { display: flex; gap: 10px; border: 1px solid var(--rand); border-left: 3px solid var(--ink2); border-radius: 10px; padding: 8px 10px; margin: 6px 0; }
      .hinweis-box.pruefen { border-left-color: ${STATUS.ernst}; } .hinweis-box.warnung { border-left-color: ${STATUS.kritisch}; } .hinweis-box.info { border-left-color: var(--akzent); }
      .hinweis-box > ha-icon { color: var(--ink2); --mdc-icon-size: 20px; flex: none; margin-top: 2px; }
      .hinweis-box p { margin: 3px 0; font-size: 13px; }
      /* ab 1.14.0: Hinweise abhaken – wie „Zu tun“ im peBs Assistenten */
      h3.h-ueberschrift { display: flex; align-items: center; gap: 8px; }
      span.zahl { background: var(--akzent); color: var(--text-primary-color, #fff); border-radius: 10px; font-size: 11px; padding: 0 6px; font-weight: 600; flex: none; }
      .hinweis-box > .haken { flex: none; align-self: flex-start; border: 0; background: none; cursor: pointer; padding: 0; margin-top: 1px; color: var(--ink2); }
      .haken ha-icon { --mdc-icon-size: 24px; } .haken.an { color: ${STATUS.gut}; } .haken.an.ohne-tun { color: var(--ink2); }
      .h-inhalt { flex: 1; min-width: 0; }
      .h-titel { display: flex; gap: 6px; align-items: center; } .h-titel ha-icon { --mdc-icon-size: 16px; color: var(--ink2); flex: none; }
      .hinweis-box.zu .h-titel b { color: var(--ink2); } .hinweis-box.zu p { color: var(--ink2); }
      .hinweis-box.zu:not(.ohne-tun) .h-titel b { text-decoration: line-through; } .hinweis-box.ohne-tun .h-titel b { font-style: italic; }
      .hinweis-box.zu, .hinweis-box.zurueck { border-left-color: var(--basis); } .hinweis-box.zurueck { border-left-style: dashed; }
      .h-chips { align-items: center; margin: 6px 0 2px; }
      .chip.gut { color: var(--gut); border-color: color-mix(in srgb, ${STATUS.gut} 50%, transparent); }
      .chip.spaeter { color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 50%, transparent); }
      .chip.wieder { background: var(--akzent); color: var(--text-primary-color, #fff); border-color: var(--akzent); font-weight: 600; }
      .chip.warn { color: ${STATUS.kritisch}; border-color: color-mix(in srgb, ${STATUS.kritisch} 50%, transparent); }
      .klein-link { font-size: 11px; }
      .pebs-wissen { display: flex; gap: 6px; align-items: flex-start; margin: 6px 0; padding: 5px 8px; border-radius: 8px; font-size: 13px; line-height: 1.4; background: color-mix(in srgb, var(--info-color, #039be5) 10%, transparent); border: 1px solid color-mix(in srgb, var(--info-color, #039be5) 40%, transparent); }
      .pebs-wissen ha-icon { --mdc-icon-size: 18px; flex: none; color: var(--info-color, #039be5); }
      .st-wahl { border: 1px solid var(--rand); border-radius: 10px; background: transparent; color: var(--ink2); font: inherit; font-size: 11px; padding: 0 4px; height: 20px; cursor: pointer; }
      .st-wahl option, .st-wahl optgroup { color: initial; }
      .st-wahl.st-zu_pruefen { color: ${dunkel ? "#f5c542" : "#8a6100"}; border-color: color-mix(in srgb, ${STATUS.warnung} 60%, transparent); font-weight: 600; }
      .st-wahl.st-zu_klaeren { color: ${dunkel ? "#f2a66f" : "#a6501d"}; border-color: color-mix(in srgb, ${STATUS.ernst} 60%, transparent); font-weight: 600; }
      .st-wahl.st-wartet, .st-wahl.st-spaeter { color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 60%, transparent); font-weight: 600; }
      .st-wahl.st-erledigt { color: var(--gut); }
      .st-wahl.st-hat_sich_erledigt, .st-wahl.st-abgelehnt, .st-wahl.st-ignoriert { color: var(--ink2); font-style: italic; }
      .spaeter-form { display: grid; gap: 6px; margin: 4px 0 8px; padding: 8px 10px; border: 1px solid color-mix(in srgb, var(--akzent) 45%, transparent); border-radius: 10px; }
      .spaeter-form > .klein ha-icon { --mdc-icon-size: 16px; margin-right: 4px; vertical-align: -3px; }
      .spaeter-form .knopf small { color: inherit; opacity: .85; font-weight: 400; margin-left: 2px; }
      .sf-zeile { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; } .sf-zeile input { width: auto; min-width: 150px; }
      .h-details { margin: 6px 0 2px; border: 1px solid var(--rand); border-radius: 8px; }
      .h-dkopf { display: flex; gap: 6px; align-items: center; min-height: 34px; box-sizing: border-box; padding: 4px 8px; font-size: 12px; color: var(--akzent); cursor: pointer; }
      .h-dkopf ha-icon { --mdc-icon-size: 16px; flex: none; } .h-dkopf b { font-weight: 600; }
      .h-dinhalt { padding: 2px 10px 8px; border-top: 1px solid var(--rand); }
      .h-teil { margin-top: 8px; font-size: 13px; } .h-teil > .klein { margin: 2px 0; }
      .h-teil-kopf { display: flex; gap: 5px; align-items: center; font-weight: 600; font-size: 12px; color: var(--ink2); margin-bottom: 2px; }
      .h-teil-kopf ha-icon { --mdc-icon-size: 15px; }
      .h-dok, .h-buchung, .h-zahlung { padding: 4px 0; border-bottom: 1px solid var(--rand); }
      .h-dok .links { margin: 2px 0 0; }
      .h-text { font-size: 12px; color: var(--ink2); overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow-wrap: anywhere; }
      b.minus { color: ${STATUS.kritisch}; } b.plus { color: var(--gut); }
      .kk-dok { margin: 6px 0 4px; min-height: 40px; }
      .kk-dok-inhalt { border: 1px solid var(--rand); border-radius: 10px; padding: 6px; background: var(--flaeche); }
      .kk-dok-leiste { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin: 0 0 6px; } .kk-dok-leiste ha-icon { --mdc-icon-size: 16px; }
      .kk-dok-seiten { overflow: auto; max-height: 75vh; -webkit-overflow-scrolling: touch; touch-action: pan-x pan-y; }
      .kk-dok-seite { display: block; margin: 0 0 6px; box-shadow: 0 0 0 1px var(--rand); background: #fff; }
      .kk-dok-bild { display: block; max-width: none; height: auto; }
      .kk-dok-text { white-space: pre-wrap; font-size: 12px; max-height: 60vh; overflow: auto; margin: 0; }
      .aufklapp { border: 0; font: inherit; cursor: pointer; display: flex; align-items: center; }
      .aufklapp.bereich { width: 100%; box-sizing: border-box; margin: 12px 0 6px; padding: 6px 10px; border-radius: 8px; background: color-mix(in srgb, var(--akzent) ${dunkel ? 17 : 10}%, transparent); color: var(--ink); font-size: 13px; font-weight: 700; gap: 6px; text-align: left; }
      .aufklapp.bereich ha-icon { --mdc-icon-size: 16px; color: var(--akzent); flex: none; }
      .aufklapp.bereich.grau { background: color-mix(in srgb, var(--ink) ${dunkel ? 10 : 6}%, transparent); color: var(--ink2); } .aufklapp.bereich.grau ha-icon { color: var(--ink2); }
      .aufklapp .ek-text { min-width: 0; display: inline-flex; align-items: center; gap: 6px; }
      .aufklapp.fuss-knopf { width: 100%; box-sizing: border-box; justify-content: flex-end; gap: 2px; margin: 8px 0 14px; padding: 6px 10px; border-radius: 8px; background: color-mix(in srgb, var(--ink) ${dunkel ? 10 : 6}%, transparent); color: var(--ink2); font-size: 12px; font-weight: 600; text-align: right; }
      .aufklapp.fuss-knopf ha-icon { --mdc-icon-size: 18px; color: var(--ink2); flex: none; }
      .quellen { font-size: 11px; color: var(--ink2); margin: 3px 0; }
      .diagramm { display: block; max-width: 100%; overflow: visible; }
      .diagramm text { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }
      .diagramm [tabindex]:focus { outline: none; } .diagramm rect[data-tip]:hover, .diagramm rect[data-tip]:focus { fill: var(--wash); }
      .gitter { stroke: var(--gitter); stroke-width: 1; } .basis { stroke: var(--basis); stroke-width: 1; }
      .achse { fill: var(--ink2); font-size: 11px; font-variant-numeric: tabular-nums; } .wert { fill: var(--ink); font-size: 11px; font-variant-numeric: tabular-nums; }
      .ring { stroke: var(--flaeche); stroke-width: 2; }
      .diagramm-raster { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 10px; }
      .diagrammkarte { border: 1px solid var(--rand); border-radius: 12px; padding: 4px 12px 8px; min-width: 0; margin: 10px 0; }
      .diagramm-raster .diagrammkarte { margin: 0; } .diagramm-raster .diagrammkarte.voll { grid-column: 1 / -1; }
      .diagrammkarte h4 { margin: 8px 0 2px; }
      .legende { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 12px; margin: 6px 0; color: var(--ink2); }
      .legende i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 5px; vertical-align: -1px; } .legende i.linie { height: 2px; vertical-align: 3px; }
      .skala { display: flex; align-items: center; gap: 2px; font-size: 11px; color: var(--ink2); margin: 4px 0; } .skala i { display: inline-block; width: 14px; height: 10px; } .skala span { margin: 0 4px; }
      .tooltip { position: absolute; z-index: 5; max-width: 260px; background: var(--flaeche); color: var(--ink); border: 1px solid var(--rand); border-radius: 8px; padding: 6px 8px; font-size: 12px; box-shadow: 0 2px 8px rgba(0,0,0,.18); pointer-events: none; }
      :is(.tooltip, .pebs-mk-inhalt) .tk { color: var(--ink2); margin-bottom: 2px; } :is(.tooltip, .pebs-mk-inhalt) .tz { display: flex; align-items: center; gap: 5px; } :is(.tooltip, .pebs-mk-inhalt) .tz b { font-variant-numeric: tabular-nums; }
      :is(.tooltip, .pebs-mk-inhalt) i { display: inline-block; width: 10px; height: 3px; border-radius: 2px; } :is(.tooltip, .pebs-mk-inhalt) .summe { border-top: 1px solid var(--rand); margin-top: 2px; padding-top: 2px; }
      details summary { cursor: pointer; color: var(--akzent); font-size: 12px; margin: 4px 0; }
      .tab-scroll { overflow-x: auto; }
      table { border-collapse: collapse; width: 100%; font-size: 12px; } th, td { text-align: left; padding: 4px 6px; border-bottom: 1px solid var(--rand); vertical-align: top; }
      th { color: var(--ink2); font-weight: 600; } td.zahl, th.zahl { text-align: right; font-variant-numeric: tabular-nums; }
      table.liste tr.klickbar { cursor: pointer; } table.liste tr.klickbar:hover { background: var(--wash); }
      .fakten th { color: var(--ink2); font-weight: 400; width: 34%; }
      .filter { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin: 10px 0 8px; }
      .filter input[type=search] { min-width: 160px; flex: 1; }
      select, input, textarea { font: inherit; font-size: 13px; padding: 4px 6px; border: 1px solid var(--rand); border-radius: 6px; background: var(--flaeche); color: var(--ink); box-sizing: border-box; max-width: 100%; }
      input[type=color] { padding: 0 2px; height: 30px; width: 60px; }
      .anzahl { font-size: 12px; color: var(--ink2); margin-left: auto; } .anzahl-zeile { font-size: 12px; color: var(--ink2); margin-bottom: 4px; }
      .jahr-kopf { position: sticky; top: 0; background: var(--flaeche); font-weight: 600; font-size: 13px; padding: 8px 0 4px; border-bottom: 1px solid var(--basis); z-index: 1; }
      .leistung, .km, .komm, .dok { display: flex; gap: 10px; padding: 8px 2px; border-bottom: 1px solid var(--rand); }
      .l-datum { min-width: 92px; max-width: 110px; flex: none; font-size: 12px; color: var(--ink2); font-variant-numeric: tabular-nums; }
      .l-datum small { display: block; }
      .l-inhalt { flex: 1; min-width: 0; font-size: 13px; }
      .l-kopf { display: flex; flex-wrap: wrap; gap: 4px 6px; align-items: center; }
      .icd { font-variant-numeric: tabular-nums; font-weight: 600; } .icd-gross { font-weight: 700; font-size: 13px; min-width: 42px; color: var(--ink); }
      .geld { color: var(--ink); } .quelle-zeile { margin-top: 2px; }
      .auszug { font-size: 12px; color: var(--ink2); margin-top: 2px; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
      .notiz { font-size: 12px; margin: 4px 0; } .notiz ha-icon, ha-icon.mini { --mdc-icon-size: 14px; color: var(--ink2); vertical-align: -2px; }
      .richtung { --mdc-icon-size: 20px; color: var(--ink2); flex: none; } .richtung.r-eingang { color: var(--akzent); }
      .eintrag { border: 1px solid var(--rand); border-radius: 12px; margin: 6px 0; } .eintrag.frueher { opacity: .82; }
      .e-kopf { display: flex; gap: 10px; align-items: center; padding: 8px 10px; cursor: pointer; }
      .e-kopf:hover { background: var(--wash); border-radius: 12px; }
      .e-icon { color: var(--ink2); --mdc-icon-size: 20px; flex: none; }
      .e-name { flex: 1; min-width: 0; } .e-name b { font-size: 14px; }
      .e-chips { display: flex; gap: 4px; flex-wrap: wrap; justify-content: flex-end; }
      .pfeil { color: var(--ink2); --mdc-icon-size: 20px; flex: none; }
      .detail { padding: 0 12px 10px 14px; border-top: 1px solid var(--rand); }
      .links { display: flex; flex-wrap: wrap; gap: 6px 14px; font-size: 12px; margin: 8px 0; }
      .dosis-liste { display: flex; flex-direction: column; }
      .dosis { display: flex; gap: 8px; align-items: baseline; padding: 5px 0; border-bottom: 1px solid var(--rand); font-size: 13px; }
      .dosis ha-icon { --mdc-icon-size: 16px; color: var(--ink2); flex: none; align-self: center; }
      .kette { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0; }
      .glied { display: flex; flex-direction: column; align-items: center; gap: 2px; }
      .glied span { width: 28px; height: 28px; border-radius: 8px; background: color-mix(in srgb, var(--f) 18%, transparent); border: 2px solid var(--f); display: flex; align-items: center; justify-content: center; }
      .glied ha-icon { --mdc-icon-size: 16px; color: var(--ink); }
      .ablage { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; border: 2px dashed var(--basis); border-radius: 14px; padding: 14px; margin: 4px 0 8px; }
      .ablage.ueber { border-color: var(--akzent); background: color-mix(in srgb, var(--akzent) 8%, transparent); }
      .ablage > ha-icon { --mdc-icon-size: 32px; color: var(--akzent); }
      .ablage > div:nth-child(2) { flex: 1; min-width: 200px; }
      .ablage-knoepfe { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; } .ablage-knoepfe label { font-size: 12px; color: var(--ink2); display: flex; flex-direction: column; }
      .ablage-knoepfe label.knopf { flex-direction: row; color: var(--text-primary-color, #fff); font-size: 13px; }
      .hochgeladen { width: 100%; }
      .dok.aus { opacity: .6; }
      .dok-aktionen { display: flex; flex-wrap: wrap; gap: 6px 14px; align-items: center; font-size: 12px; margin-top: 4px; }
      .dok-person { display: inline-flex; gap: 6px; align-items: center; } .dok-person select { font-size: 12px; padding: 2px 4px; max-width: 200px; }
      .formular { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 6px 10px; margin: 8px 0; font-size: 12px; }
      .formular label { display: flex; flex-direction: column; gap: 2px; color: var(--ink2); } .formular label.zeile { flex-direction: row; align-items: center; gap: 6px; }
      .formular .breit-feld, .formular .knoepfe, .formular > small { grid-column: 1 / -1; }
      form.inline { display: inline; }
      details.neu, details.bearbeiten, details.anleitung { margin: 10px 0; }
      .willkommen { text-align: center; padding: 18px 8px; } .willkommen > ha-icon { --mdc-icon-size: 40px; color: var(--akzent); } .willkommen p { max-width: 560px; margin: 8px auto; font-size: 13px; }
      @media (max-width: 520px) { .breit { display: none; } .l-datum { min-width: 74px; } .kacheln { grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); } }
      @media print { .tabs, .knoepfe, .suchzeile, details.bearbeiten, form, .ablage, details.pebs-hilfe, #pl { display: none; } }
      details.pebs-hilfe { border: 1px dashed var(--divider-color); border-radius: 10px; padding: 6px 10px; margin: 8px 0; }
      .zz-kopf { border: 1px solid var(--rand); border-left: 4px solid var(--f, var(--akzent)); border-radius: 12px; padding: 10px 12px; margin: 4px 0 10px; }
      .zz-kopf .gross { font-size: 18px; } .zz-kopf p { margin: 4px 0; font-size: 13px; }
      .zz-balken { height: 12px; border-radius: 6px; background: var(--leerfeld); overflow: hidden; margin: 8px 0 4px; }
      .zz-balken i { display: block; height: 100%; border-radius: 6px; min-width: 2px; }
      .zz-balken-text { display: flex; justify-content: space-between; gap: 8px; flex-wrap: wrap; font-size: 12px; color: var(--ink2); font-variant-numeric: tabular-nums; }
      .zz-box { margin: 10px 0; } table.zz-rechnung td { font-size: 13px; } table.zz-rechnung td:first-child { width: 72%; }
      details.zz-erklaert { border: 1px dashed var(--divider-color, var(--rand)); border-radius: 10px; padding: 6px 10px; margin: 4px 0 10px; }
      .zz-erklaert-text { font-size: 13px; } .zz-erklaert-text p { margin: 4px 0 8px; } .zz-erklaert-text h4 { margin: 12px 0 2px; }
      .zz-paar { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 1fr); gap: 6px 10px; }
      .zz-einzug { padding-left: 14px; color: var(--ink2); } .zz-aus { opacity: .62; } .zz-liste { max-height: 560px; overflow: auto; }
      details.pebs-hilfe > summary { cursor: pointer; list-style: none; display: flex; gap: 6px; align-items: center; color: var(--akzent); font-size: 13px; font-weight: 500; margin: 0; }
      details.pebs-hilfe > summary::-webkit-details-marker { display: none; }
      details.pebs-hilfe > summary ha-icon { --mdc-icon-size: 18px; flex: none; }
      .pebs-hilfe-text { font-size: 13px; line-height: 1.45; padding-top: 6px; color: var(--primary-text-color); }
      .pebs-hilfe-text ul { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 5px; }
      .pebs-hilfe-text p { margin: 6px 0 0; } .pebs-hilfe-text b { font-weight: 600; }
    `;
  }
}

if (!customElements.get("pebs-kk-leistungen-karte")) {
  customElements.define("pebs-kk-leistungen-karte", PebsKKLeistungenKarte);
  window.customCards = window.customCards || [];
  window.customCards.push({ type: "pebs-kk-leistungen-karte", name: "peBs Krankenkassenleistungen", description: "Leistungen, Erkrankungen, Medikamente mit Dosisänderungen, Krankmeldungen, Kommunikation mit der Kasse und viele Diagramme", preview: false });
  console.info(`%c peBs Krankenkassenleistungen %c ${VERSION} `, "background:#257de0;color:#fff;border-radius:3px 0 0 3px", "background:#191919;color:#fff;border-radius:0 3px 3px 0");
}
