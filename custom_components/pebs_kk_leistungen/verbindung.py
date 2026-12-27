"""Getrennte Verbindungen zu NAS und Paperless noch einmal versuchen (gleiche Datei in peBs Strom & Wasser und
peBs Krankenkassenleistungen).

Kurz nach dem Start von Home Assistant fragen viele Integrationen gleichzeitig, und die NAS trennt dann manchmal die
Verbindung. aiohttp versucht es bei PROPFIND (Synology Drive) nicht von selbst noch einmal. ``nochmal`` wiederholt den
Abruf nach kurzer Pause; klappt es auch dann nicht, kommt ein ``Verbindungsfehler`` – ein OSError, den die
Koordinatoren schon abfangen. Nur für Abrufe, die lesen, nie für etwas, das auf dem Server etwas ändert.
"""

from __future__ import annotations

import asyncio
import functools
import logging
from collections.abc import Awaitable, Callable
from typing import Any

_LOGGER = logging.getLogger(__name__)
PAUSEN_S = (2, 8)  # Pausen vor dem zweiten und dritten Versuch
NACHHOLEN_S = 600  # so lange nach einem Lauf mit Ausfall noch einmal alles holen …
NACHHOLEN_MAX = 3  # … höchstens so oft hintereinander

_stand = {"ausfaelle": 0}


class Verbindungsfehler(OSError):
    """Der Server war auch nach mehreren Versuchen nicht erreichbar."""


def ausfaelle() -> int:
    """Zahl der Abrufe seit dem Start, die endgültig an der Verbindung gescheitert sind (davor/danach vergleichen)."""
    return _stand["ausfaelle"]


def nochmal(abruf: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
    """Dekorator für einen lesenden Abruf. Zeitüberschreitungen werden nicht wiederholt (sie dauern schon lange)."""

    @functools.wraps(abruf)
    async def versuchen(*args: Any, **kwargs: Any) -> Any:
        import aiohttp  # noqa: PLC0415

        for pause in (*PAUSEN_S, None):
            try:
                return await abruf(*args, **kwargs)
            except TimeoutError:
                _stand["ausfaelle"] += 1
                raise
            except (aiohttp.ClientConnectionError, aiohttp.ClientPayloadError) as err:
                if pause is None:
                    _stand["ausfaelle"] += 1
                    raise Verbindungsfehler(f"Verbindung getrennt, auch nach {len(PAUSEN_S) + 1} Versuchen "
                                            f"({err or type(err).__name__})") from err
                _LOGGER.debug("Verbindung getrennt (%s) – neuer Versuch in %s s", type(err).__name__, pause)
            await asyncio.sleep(pause)
        return None  # nicht erreichbar

    return versuchen
