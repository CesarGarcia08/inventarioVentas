"""Piezas compartidas por los esquemas de entrada y salida."""

import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import Query
from pydantic import AfterValidator, BeforeValidator, Field, PlainSerializer

# Panamá no tiene horario de verano: es UTC-5 todo el año. Un desfase fijo evita depender de los
# datos de zona horaria del sistema (`tzdata`), que en Windows no vienen incluidos.
ZONA_PANAMA = timezone(timedelta(hours=-5), "America/Panama")

ID_MAXIMO = 2_147_483_647  # el mayor valor de un INTEGER de PostgreSQL
MAXIMO_PAGINA = 1_000_000  # evita desbordar el OFFSET de la consulta
TAMANO_MAXIMO = 100


def sin_caracter_nulo(valor: str) -> str:
    """Rechaza con 422 lo que PostgreSQL o la codificación UTF-8 no aceptan en un texto.

    Son el carácter nulo y los sustitutos sueltos (`\\ud800`).
    """
    if "\x00" in valor:
        raise ValueError("El texto contiene un carácter no permitido.")
    try:
        valor.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("El texto contiene un carácter no permitido.") from None
    return valor


def _busqueda_valida(valor: str | None) -> str | None:
    # Una búsqueda en blanco es lo mismo que no buscar.
    return None if valor is None else sin_caracter_nulo(valor).strip() or None


# --- Parámetros de consulta (query) comunes ---
Busqueda = Annotated[str | None, Query(max_length=150), AfterValidator(_busqueda_valida)]
IdFiltro = Annotated[int | None, Query(ge=1, le=ID_MAXIMO)]
Pagina = Annotated[int, Query(ge=1, le=MAXIMO_PAGINA)]
Tamano = Annotated[int, Query(ge=1, le=TAMANO_MAXIMO)]

# --- Ids y enteros en cuerpos JSON: solo enteros de verdad (ni 5.0, ni "5", ni true) ---
IdEntrada = Annotated[int, Field(strict=True, ge=1, le=ID_MAXIMO)]
EnteroNoNegativo = Annotated[int, Field(strict=True, ge=0, le=ID_MAXIMO)]

# --- Dinero ---
# Entra como texto ("45.50"), con hasta 2 decimales y 10 dígitos enteros (cabe en NUMERIC(12,2)).
# No se aceptan números JSON: un float como 0.1 ya perdió precisión antes de llegar aquí.
_DINERO = re.compile(r"[0-9]{1,10}(\.[0-9]{1,2})?")


def _a_dinero(valor: object) -> Decimal:
    if not isinstance(valor, str):
        raise ValueError('El dinero se envía como texto, por ejemplo "45.50".')
    texto = valor.strip()
    if not _DINERO.fullmatch(texto):
        raise ValueError("Use un monto positivo con hasta 2 decimales, por ejemplo 45.50.")
    return Decimal(texto)


DineroEntrada = Annotated[Decimal, BeforeValidator(_a_dinero)]
# Sale como texto con 2 decimales.
DineroSalida = Annotated[Decimal, PlainSerializer(lambda d: f"{d:.2f}", return_type=str)]


# --- Marcas de tiempo ---
# Se guardan en UTC y salen en hora de Panamá: "2026-12-14T15:30:00-05:00".
FechaHoraSalida = Annotated[
    datetime,
    PlainSerializer(lambda f: f.astimezone(ZONA_PANAMA).isoformat(), return_type=str),
]
