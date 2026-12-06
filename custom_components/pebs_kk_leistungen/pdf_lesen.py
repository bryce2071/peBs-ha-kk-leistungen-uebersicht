"""PDF lesen: einfacher Text und Textstücke mit Position (für Tabellen mit mehrzeiligen Zellen).

Die Leistungsauskunft ist eine Tabelle, deren Zellen über mehrere Zeilen gehen. Der einfache Text vermischt die
Spalten Zeile für Zeile; mit den Positionen lassen sich die Spalten sauber trennen.
"""

from __future__ import annotations

import logging
import math
import re
from io import BytesIO
from typing import Any

_LOGGER = logging.getLogger(__name__)
MAX_SEITEN = 250


def pypdf_version() -> str:
    try:
        import pypdf  # noqa: PLC0415

        return str(getattr(pypdf, "__version__", "?"))
    except Exception:  # noqa: BLE001
        return "fehlt"


def _pypdf_hauptversion() -> int:
    m = re.match(r"(\d+)", pypdf_version())
    return int(m.group(1)) if m else 0


def ist_pdf(daten: bytes | None) -> bool:
    return bool(daten) and daten[:1024].lstrip().startswith(b"%PDF")


def _leser(daten: bytes) -> Any:
    import pypdf  # noqa: PLC0415 – erst bei Bedarf laden

    leser = pypdf.PdfReader(BytesIO(daten))
    if leser.is_encrypted:
        try:
            leser.decrypt("")
        except Exception as err:  # noqa: BLE001
            raise ValueError("PDF ist mit Passwort geschützt") from err
    return leser


def text(daten: bytes, max_seiten: int = MAX_SEITEN) -> str:
    """Einfacher Text aller Seiten (gescannte Seiten ohne Textebene bleiben leer)."""
    try:
        leser = _leser(daten)
    except Exception as err:  # noqa: BLE001 – kaputte PDFs sollen den Lauf nicht abbrechen
        _LOGGER.debug("PDF nicht lesbar: %s", err)
        return ""
    teile = []
    for seite in leser.pages[:max_seiten]:
        try:
            teile.append(seite.extract_text() or "")
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Seite nicht lesbar: %s", err)
            teile.append("")
    return "\n".join(teile)


EINHEIT = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
NBSP = " "


def _mal(a: list[float], b: list[float]) -> list[float]:
    """Zwei PDF-Matrizen [a b c d e f] verketten (erst a, dann b)."""
    return [a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3],
            a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5]]


def _matrix(wert: Any) -> list[float]:
    try:
        m = [float(v) for v in wert]
    except (TypeError, ValueError):
        return list(EINHEIT)
    return m if len(m) == 6 else list(EINHEIT)


def _ressourcen(objekt: Any) -> Any:
    """/Resources einer Seite (auch vom Seitenbaum geerbt)."""
    o, tiefe = objekt, 0
    while o is not None and tiefe < 30:
        try:
            res = o.get("/Resources")
            if res is not None:
                return res.get_object()
            o = o.get("/Parent")
            o = o.get_object() if o is not None else None
        except Exception:  # noqa: BLE001
            return None
        tiefe += 1
    return None


def _xobjekt(ressourcen: Any, name: Any) -> Any:
    try:
        return ressourcen.get_object()["/XObject"].get_object()[name].get_object()
    except Exception:  # noqa: BLE001
        return None


_TEXTBEFEHLE = (b"Tj", b"TJ", b"'", b'"')


def _ohne_leer(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


class _Besucher:
    """Sammelt die Textstücke einer Seite mit ihrer Position auf der Seite.

    Zwei Eigenheiten von pypdf werden ausgeglichen:
    - pypdf meldet ein Textstück mit der Position, die beim letzten Zeilenwechsel galt. Beginnt ein neuer Textblock
      auf derselben Grundlinie wie der vorige (Spaltenköpfe, einzeilige Zellen) und wird die Schrift vor der
      Position gesetzt, bleibt diese gemerkte Position auf dem Blockanfang stehen (links unten auf der Seite).
      Deshalb gilt hier die Position beim ersten Textbefehl des Stücks.
    - Text in Formularen (Form-XObjects) kommt mit Positionen relativ zum Formular und wird (bis pypdf 6) danach
      noch einmal als Ganzes gemeldet. Die Stücke werden mit der Lage des Formulars umgerechnet, die doppelte
      Meldung verworfen.
    """

    def __init__(self, seite: Any, hoehe: float, x0: float, y0: float) -> None:
        self.seite_res = _ressourcen(seite)
        self.hoehe, self.x0, self.y0 = hoehe, x0, y0
        self.teile: list[dict[str, Any]] = []
        self.stapel: list[dict[str, Any]] = []
        self.formulare = 0
        self.doppelt = 0
        self.mehrzeilig = 0
        self.korrigiert = 0
        self.getrennt = 0
        self.seite_erste: tuple[list[float], list[float]] | None = None
        # ab pypdf 7 wird Formulartext nicht mehr ein zweites Mal gemeldet
        self.doppelt_moeglich = _pypdf_hauptversion() < 7

    def _besitzer(self) -> dict[str, Any] | None:
        """Formular, dessen Inhalt gerade gelesen wird (None: die Seite selbst)."""
        for rahmen in reversed(self.stapel):
            if rahmen["form"] and rahmen["innen"]:
                return rahmen
        return None

    def vorher(self, op: bytes, operanden: Any, cm: list[float], _tm: list[float]) -> None:
        if self.stapel and self.stapel[-1]["form"]:
            self.stapel[-1]["innen"] = True
        if op != b"Do":
            return
        besitzer = self._besitzer()
        res = besitzer["res"] if besitzer else self.seite_res
        xo = _xobjekt(res, operanden[0]) if operanden else None
        if xo is None or xo.get("/Subtype") != "/Form":
            self.stapel.append({"form": False})
            return
        basis = besitzer["matrix"] if besitzer else EINHEIT
        matrix = _mal(_matrix(xo.get("/Matrix", EINHEIT)), _mal(_matrix(cm), basis))
        try:
            eigene = xo.get("/Resources")
            eigene = eigene.get_object() if eigene is not None else None
        except Exception:  # noqa: BLE001
            eigene = None
        self.formulare += 1
        self.stapel.append({"form": True, "innen": False, "matrix": matrix, "res": eigene or res, "puffer": []})

    def nachher(self, op: bytes, _operanden: Any, cm: list[float], tm: list[float]) -> None:
        if op in _TEXTBEFEHLE:
            # Erst nach dem Befehl: neuere pypdf-Versionen melden das vorige Stück während des nächsten Textbefehls.
            # Die Matrizen danach sind die Startposition dieses Textes (pypdf rückt sie beim Text nicht weiter).
            besitzer = self._besitzer()
            if besitzer is None:
                if self.seite_erste is None:
                    self.seite_erste = (list(cm), list(tm))
            elif besitzer.get("erste") is None:
                besitzer["erste"] = (list(cm), list(tm))
            return
        if op != b"Do" or not self.stapel:
            return
        rahmen = self.stapel.pop()
        if not rahmen["form"]:
            return
        puffer = rahmen["puffer"]
        doppelt = None
        if self.doppelt_moeglich and puffer and \
                _ohne_leer(puffer[-1][0]) == _ohne_leer("".join(p[0] for p in puffer[:-1])):
            doppelt = puffer.pop()
            if doppelt[0].strip():
                self.doppelt += 1
        for t, cm, tm, groesse, nur_vergleich in puffer:
            if not nur_vergleich:
                self._aufnehmen(t, _mal(_matrix(cm), rahmen["matrix"]), tm, groesse)
        besitzer = self._besitzer()
        if besitzer is not None and doppelt is not None:
            # steht auch in der Ausgabe des äußeren Formulars – nur für dessen Vergleich merken
            besitzer["puffer"].append((doppelt[0], doppelt[1], doppelt[2], doppelt[3], True))

    def text(self, t: str, cm: list[float], tm: list[float], _schrift: Any, groesse: float) -> None:
        besitzer = self._besitzer()
        # jede Meldung schließt ein Stück ab – auch leere oder nur aus Leerzeichen
        if besitzer is None:
            erste, self.seite_erste = self.seite_erste, None
        else:
            erste, besitzer["erste"] = besitzer.get("erste"), None
        if t and t.strip() and erste is not None:
            # Position beim ersten Textbefehl dieses Stücks statt der von pypdf gemerkten
            if _mal(_matrix(tm), _matrix(cm))[4:] != _mal(_matrix(erste[1]), _matrix(erste[0]))[4:]:
                self.korrigiert += 1
            cm, tm = erste
        if besitzer is not None:
            besitzer["puffer"].append((t or "", list(cm), list(tm), groesse, False))
            return
        self._aufnehmen(t, cm, tm, groesse)

    def _aufnehmen(self, t: str, cm: list[float], tm: list[float], groesse: float) -> None:
        if not t or not t.strip():
            return
        m = _mal(_matrix(tm), _matrix(cm))  # Position und senkrechte Skalierung auf der Seite
        h = abs(float(groesse or 0)) * (math.hypot(m[2], m[3]) or 1.0)
        if h <= 0:
            h = 9.0
        stuecke = t.split("\n")
        if sum(1 for s in stuecke if s.strip()) > 1:
            self.mehrzeilig += 1
        for i, stueck in enumerate(stuecke):
            if stueck.strip():
                self.teile.append({"x": round(m[4] - self.x0, 2),
                                   "y": round(self.hoehe - (m[5] - self.y0) + i * h * 1.2, 2),
                                   "t": re.sub(r"\s+", " ", stueck.replace(NBSP, " ")).strip(), "h": round(h, 2)})


_NEU_GESETZT = (b"Tm", b"Td", b"TD", b"T*")
_NEUE_ZEILE_MIT_TEXT = (b"'", b'"')


def _stuecke_trennen(seite: Any) -> int:
    """Nach jedem Setzen der Textposition ein wirkungsloses „1 0 0 1 0 0 cm“ einfügen (nur für das Auslesen).

    pypdf fasst Text auf derselben Grundlinie zu einem Stück zusammen, wenn kein Textblock dazwischen endet – dann
    landen nebeneinanderliegende Zellen in einer Spalte –, und merkt sich je nach Erzeuger die falsche Position.
    Bei „cm“ gibt pypdf das bisherige Stück aus und merkt sich die aktuelle Position; so beginnt an jeder neu
    gesetzten Position ein eigenes Stück mit der richtigen Lage. Die PDF selbst bleibt unverändert (die Seite
    gehört zu einem nur hier genutzten Leser). Rückgabe: Zahl der Einfügungen.
    """
    try:
        from pypdf.generic import NameObject, NumberObject  # noqa: PLC0415

        inhalt = seite.get_contents()
        if inhalt is None:
            return 0
        alt = inhalt.operations
    except Exception as err:  # noqa: BLE001 – dann eben ohne Trennung
        _LOGGER.debug("Inhalt der Seite nicht zerlegbar: %s", err)
        return 0
    # Erzeuger, die jedes Zeichen einzeln setzen: dort setzt pypdf die Wörter besser selbst zusammen
    textbefehle = zeichen = 0
    for operanden, op in alt:
        if op in (b"Tj", b"'", b'"', b"TJ") and operanden:
            textbefehle += 1
            stuecke = operanden[0] if op == b"TJ" else operanden[-1:]
            try:
                zeichen += sum(len(x) for x in stuecke if isinstance(x, (str, bytes)))
            except TypeError:
                pass
    if not textbefehle or zeichen / textbefehle < 3:
        return 0
    einheit = [NumberObject(1), NumberObject(0), NumberObject(0), NumberObject(1), NumberObject(0), NumberObject(0)]
    neu: list[tuple[Any, bytes]] = []
    zahl = 0
    for operanden, op in alt:
        if op in _NEUE_ZEILE_MIT_TEXT:
            neu.append((list(einheit), b"cm"))
            zahl += 1
        neu.append((operanden, op))
        if op in _NEU_GESETZT:
            neu.append((list(einheit), b"cm"))
            zahl += 1
    if not zahl:
        return 0
    try:
        inhalt.operations = neu
        seite[NameObject("/Contents")] = inhalt
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Getrennter Inhalt nicht gesetzt: %s", err)
        return 0
    return zahl


def seiten(daten: bytes, max_seiten: int = MAX_SEITEN, trennen: bool = False) -> list[dict[str, Any]]:
    """Je Seite Breite, Höhe und Textstücke {x, y (von oben), t, h}, sortiert nach Zeile und Spalte.

    trennen: Text an jeder neu gesetzten Position in ein eigenes Stück trennen (für Tabellen, deren Zellen sonst
    zusammenfließen). Nicht für das Erkennen des Dokuments – Überschriften mit einzeln gesetzten Buchstaben oder
    Wörtern würden dabei zerfallen.
    """
    leser = _leser(daten)
    aus: list[dict[str, Any]] = []
    for nr, seite in enumerate(leser.pages[:max_seiten], 1):
        try:
            if int(seite.get("/Rotate") or 0) % 360:
                seite.transfer_rotation_to_content()
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Drehung von Seite %s nicht übernommen: %s", nr, err)
        box = seite.mediabox
        breite, hoehe = float(box.width), float(box.height)
        b = _Besucher(seite, hoehe, float(box.left), float(box.bottom))
        b.getrennt = _stuecke_trennen(seite) if trennen else 0
        try:
            seite.extract_text(visitor_text=b.text, visitor_operand_before=b.vorher, visitor_operand_after=b.nachher)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Positionen von Seite %s nicht lesbar: %s", nr, err)
        while b.stapel:  # nicht abgeschlossene Formulare (Lesefehler): Gesammeltes trotzdem übernehmen
            b.nachher(b"Do", None, EINHEIT, EINHEIT)
        b.teile.sort(key=lambda s: (s["y"], s["x"]))
        aus.append({"nr": nr, "breite": breite, "hoehe": hoehe, "teile": b.teile,
                    "formulare": b.formulare, "doppelt": b.doppelt, "mehrzeilig": b.mehrzeilig,
                    "korrigiert": b.korrigiert, "getrennt": b.getrennt})
    return aus


def zeilen(teile: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Textstücke zu Zeilen gruppieren (gleiche Höhe ± Toleranz); innerhalb der Zeile nach x sortiert."""
    if not teile:
        return []
    hoehen = sorted(s["h"] for s in teile if s.get("h"))
    median = hoehen[len(hoehen) // 2] if hoehen else 9.0
    toleranz = max(1.2, median * 0.4)
    aus: list[dict[str, Any]] = []
    for s in sorted(teile, key=lambda s: (s["y"], s["x"])):
        if aus and abs(s["y"] - aus[-1]["y"]) <= toleranz:
            aus[-1]["teile"].append(s)
        else:
            aus.append({"y": s["y"], "teile": [s]})
    for z in aus:
        z["teile"].sort(key=lambda s: s["x"])
        z["text"] = " ".join(s["t"] for s in z["teile"]).strip()
    return aus


def zusammensetzen(teile: list[dict[str, Any]]) -> str:
    """Stücke einer Zeile innerhalb einer Spalte verbinden (Einzelzeichen-PDFs ohne Leerzeichen dazwischen)."""
    if not teile:
        return ""
    teile = sorted(teile, key=lambda s: s["x"])
    aus = teile[0]["t"]
    ende = teile[0]["x"] + len(teile[0]["t"]) * teile[0]["h"] * 0.5
    for s in teile[1:]:
        luecke = s["x"] - ende
        aus += ("" if luecke < s["h"] * 0.15 and len(s["t"]) <= 2 else " ") + s["t"]
        ende = s["x"] + len(s["t"]) * s["h"] * 0.5
    return re.sub(r"\s+", " ", aus).strip()
