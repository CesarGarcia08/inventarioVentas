"""Reloj de la aplicación: "hoy" en `America/Panama` (RN-17).

Las pruebas lo sustituyen cambiando `app.reloj.ahora` (`hoy` lo usa), así que quien lo necesita
llama `reloj.hoy()` por módulo y nunca guarda la función en otro nombre (`from ... import hoy`).
"""

from datetime import UTC, date, datetime

from app.schemas.comun import ZONA_PANAMA


def ahora() -> datetime:
    """El instante actual, con zona (UTC)."""
    return datetime.now(UTC)


def hoy() -> date:
    """El día de hoy en Panamá: un instante de las 23:59 allí ya es el día siguiente en UTC."""
    return ahora().astimezone(ZONA_PANAMA).date()
