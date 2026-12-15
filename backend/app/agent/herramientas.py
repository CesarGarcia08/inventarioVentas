"""Lista blanca de las cinco herramientas MCP y validación de sus argumentos (RN-25, RN-26).

El agente solo ejecuta una herramienta si su nombre está aquí y sus argumentos pasan la
validación; el servidor MCP las vuelve a validar. Lo que diga el modelo nunca decide qué se ejecuta.
"""

import re
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

_FECHA = re.compile(r"\d{4}-\d{2}-\d{2}")


class _Argumentos(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _texto_sin_nulo(valor: str) -> str:
    if "\x00" in valor:
        raise ValueError("carácter no permitido")
    return valor


class _Fechas(_Argumentos):
    desde: str
    hasta: str

    @field_validator("desde", "hasta")
    @classmethod
    def _fecha(cls, valor: str) -> str:
        valor = valor.strip()
        if not _FECHA.fullmatch(valor):
            raise ValueError("debe ser una fecha AAAA-MM-DD")
        date.fromisoformat(valor)  # ValueError si no existe (2026-02-31)
        return valor


class ConsultarStock(_Argumentos):
    sku: str | None = Field(default=None, max_length=40)
    producto: str | None = Field(default=None, max_length=150)
    categoria: str | None = Field(default=None, max_length=80)
    talla: str | None = Field(default=None, max_length=20)
    color: str | None = Field(default=None, max_length=30)

    @field_validator("sku", "producto", "categoria", "talla", "color")
    @classmethod
    def _sin_nulo(cls, valor: str | None) -> str | None:
        return valor if valor is None else _texto_sin_nulo(valor)


class StockBajo(_Argumentos):
    pass


class VentasPorPeriodo(_Fechas):
    pass


class MasVendidos(_Fechas):
    agrupar_por: Literal["producto", "talla"] = "producto"
    categoria: str | None = Field(default=None, max_length=80)
    limite: int = Field(default=10, ge=1, le=100)

    @field_validator("categoria")
    @classmethod
    def _sin_nulo(cls, valor: str | None) -> str | None:
        return valor if valor is None else _texto_sin_nulo(valor)


class ValorInventario(_Argumentos):
    pass


ESQUEMAS: dict[str, type[BaseModel]] = {
    "consultar_stock": ConsultarStock,
    "stock_bajo": StockBajo,
    "ventas_por_periodo": VentasPorPeriodo,
    "mas_vendidos": MasVendidos,
    "valor_inventario": ValorInventario,
}
NOMBRES = frozenset(ESQUEMAS)


class ErrorHerramienta(Exception):
    """El modelo pidió algo inválido. El mensaje se le devuelve al modelo (sin eco de valores)."""


def _definicion(nombre: str, descripcion: str, propiedades: dict, requeridos: list[str]) -> dict:
    return {
        "type": "function",
        "function": {
            "name": nombre,
            "description": descripcion,
            "parameters": {"type": "object", "properties": propiedades, "required": requeridos},
        },
    }


_FECHA_P = {"type": "string", "description": "Fecha AAAA-MM-DD"}
_TXT = "string"

# Descripciones fijas y cortas (un modelo de 4B): no dependen de los datos.
DEFINICIONES: list[dict] = [
    _definicion(
        "consultar_stock",
        "Stock de variantes de ropa. Todos los filtros son opcionales.",
        {
            "sku": {"type": _TXT, "description": "SKU exacto"},
            "producto": {"type": _TXT, "description": "Parte del nombre del producto"},
            "categoria": {"type": _TXT, "description": "Categoría, por ejemplo Jeans"},
            "talla": {"type": _TXT},
            "color": {"type": _TXT},
        },
        [],
    ),
    _definicion("stock_bajo", "Variantes con stock igual o menor al mínimo.", {}, []),
    _definicion(
        "ventas_por_periodo",
        "Ventas, devoluciones y neto por día entre dos fechas.",
        {"desde": _FECHA_P, "hasta": _FECHA_P},
        ["desde", "hasta"],
    ),
    _definicion(
        "mas_vendidos",
        "Lo más vendido en un período, por producto o por talla.",
        {
            "desde": _FECHA_P,
            "hasta": _FECHA_P,
            "agrupar_por": {"type": _TXT, "enum": ["producto", "talla"]},
            "categoria": {"type": _TXT, "description": "Categoría, por ejemplo Jeans"},
            "limite": {"type": "integer", "description": "De 1 a 100"},
        },
        ["desde", "hasta"],
    ),
    _definicion(
        "valor_inventario", "Valor actual del inventario a costo y a precio de venta.", {}, []
    ),
]


# Formato esperado de cada campo, para que un modelo pequeño pueda corregirse.
FORMATOS = {
    "desde": "fecha real AAAA-MM-DD, por ejemplo 2026-12-01",
    "hasta": "fecha real AAAA-MM-DD, por ejemplo 2026-12-31",
    "agrupar_por": "'producto' o 'talla'",
    "limite": "número entero de 1 a 100",
    "sku": "texto de hasta 40 caracteres",
    "producto": "texto de hasta 150 caracteres",
    "categoria": "texto de hasta 80 caracteres",
    "talla": "texto de hasta 20 caracteres",
    "color": "texto de hasta 30 caracteres",
}
_CAMPOS_TEXTO = ("sku", "producto", "categoria", "talla", "color")


def _normalizar(argumentos: dict[str, Any]) -> dict[str, Any]:
    """Descarta vacíos y arregla lo típico de un modelo pequeño: tallas como número, mayúsculas."""
    limpios: dict[str, Any] = {}
    for clave, valor in argumentos.items():
        if valor is None or (isinstance(valor, str) and not valor.strip()):
            continue
        if (
            clave in _CAMPOS_TEXTO
            and isinstance(valor, int | float)
            and not isinstance(valor, bool)
        ):
            valor = str(int(valor)) if float(valor).is_integer() else str(valor)
        elif clave == "agrupar_por" and isinstance(valor, str):
            valor = valor.strip().lower()
        limpios[clave] = valor
    return limpios


def validar_llamada(nombre: Any, argumentos: Any) -> tuple[str, dict[str, Any]]:
    """Devuelve (nombre, argumentos limpios) o lanza ErrorHerramienta.

    Los mensajes dicen el formato esperado pero nunca repiten lo que envió el modelo.
    """
    if not isinstance(nombre, str) or nombre not in ESQUEMAS:
        raise ErrorHerramienta("Esa herramienta no existe. Usa solo las herramientas disponibles.")
    if argumentos is None:
        argumentos = {}
    if not isinstance(argumentos, dict):
        raise ErrorHerramienta("Los argumentos deben ser un objeto JSON con nombre y valor.")
    esquema = ESQUEMAS[nombre]
    limpios = _normalizar(argumentos)
    permitidos = sorted(esquema.model_fields)
    if any(k not in esquema.model_fields for k in limpios):
        lista = ", ".join(permitidos) if permitidos else "ninguno"
        raise ErrorHerramienta(
            f"Hay argumentos que esta herramienta no tiene. Permitidos: {lista}."
        )
    try:
        validados = esquema.model_validate(limpios)
    except ValidationError as error:
        campos = sorted({str(e["loc"][0]) if e["loc"] else "" for e in error.errors()} - {""})
        detalle = "; ".join(f"{c}: {FORMATOS.get(c, 'valor válido')}" for c in campos)
        raise ErrorHerramienta(f"Argumentos inválidos. Formato esperado: {detalle}.") from None
    if isinstance(validados, _Fechas) and validados.desde > validados.hasta:
        raise ErrorHerramienta("'desde' no puede ser posterior a 'hasta'.")
    return nombre, validados.model_dump(exclude_unset=True, exclude_none=True)
