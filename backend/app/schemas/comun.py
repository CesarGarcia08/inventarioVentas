"""Piezas compartidas por los esquemas de entrada y salida."""

import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import Query
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    model_validator,
)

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


# --- Cuerpos de entrada ---
class Entrada(BaseModel):
    """Base de los cuerpos de entrada: los campos desconocidos (como `stock`) dan 422."""

    model_config = ConfigDict(extra="forbid")


class Cambios(Entrada):
    """Base de los PATCH: solo se cambia lo que se envía.

    Los campos se declaran con su tipo sin `None` y por defecto `None`: el valor por defecto
    no se valida (campo ausente), pero un `null` enviado sí, y da 422. Un campo que sí admite
    `null` (borra el texto) lo declara con `| None`. Qué campos llegaron lo dice `model_fields_set`.
    """

    @model_validator(mode="after")
    def _al_menos_un_campo(self):
        if not self.model_fields_set:
            raise ValueError("Envía al menos un campo para modificar.")
        return self


# --- Textos ---
def texto_obligatorio(largo_maximo: int):
    """Texto obligatorio: sin espacios laterales, no vacío, con largo máximo y sin NUL."""
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=largo_maximo),
        AfterValidator(sin_caracter_nulo),
    ]


def vacio_a_nada(valor: str) -> str | None:
    return valor or None


def texto_opcional(largo_maximo: int):
    """Texto opcional: recortado, sin NUL y, si queda vacío, se guarda como `null`."""
    return (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, max_length=largo_maximo),
            AfterValidator(sin_caracter_nulo),
            AfterValidator(vacio_a_nada),
        ]
        | None
    )
