"""Esquemas de M3: proveedores y compras (api.md, sección 6)."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.comun import (
    ID_MAXIMO,
    Cambios,
    DineroEntrada,
    DineroSalida,
    Entrada,
    FechaHoraSalida,
    IdEntrada,
    texto_obligatorio,
    texto_opcional,
)
from app.schemas.inventario import UsuarioResumen

NombreProveedor = texto_obligatorio(150)
Contacto = texto_opcional(100)
Telefono = texto_opcional(30)
Email = texto_opcional(255)
NumeroDocumento = texto_opcional(50)
Notas = texto_opcional(2000)
Cantidad = Annotated[int, Field(strict=True, ge=1, le=ID_MAXIMO)]
CostoUnitario = Annotated[DineroEntrada, Field(ge=0)]


# ---------- Entrada ----------


class ProveedorCrear(Entrada):
    nombre: NombreProveedor
    contacto: Contacto = None
    telefono: Telefono = None
    email: Email = None


class ProveedorCambios(Cambios):
    # Los datos de contacto admiten `null` (borran el valor); el nombre y `activo`, no.
    nombre: NombreProveedor = None
    contacto: Contacto = None
    telefono: Telefono = None
    email: Email = None
    activo: Annotated[bool, Field(strict=True)] = None


class ArticuloCompra(Entrada):
    variante_id: IdEntrada
    cantidad: Cantidad
    costo_unitario: CostoUnitario


# Tope por compra: evita una consulta y un bloqueo enormes con un cuerpo de miles de líneas.
ARTICULOS_MAXIMO = 200


class CompraCrear(Entrada):
    proveedor_id: IdEntrada
    numero_documento: NumeroDocumento = None
    notas: Notas = None
    articulos: Annotated[list[ArticuloCompra], Field(min_length=1, max_length=ARTICULOS_MAXIMO)]

    @field_validator("articulos")
    @classmethod
    def _sin_variantes_repetidas(cls, articulos: list[ArticuloCompra]) -> list[ArticuloCompra]:
        ids = [articulo.variante_id for articulo in articulos]
        if len(set(ids)) != len(ids):
            raise ValueError("Una variante no puede repetirse en la misma compra.")
        return articulos


# ---------- Salida ----------


class _Salida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProveedorSalida(_Salida):
    id: int
    nombre: str
    contacto: str | None
    telefono: str | None
    email: str | None
    activo: bool


class ProveedorResumen(_Salida):
    id: int
    nombre: str


class ArticuloCompraSalida(_Salida):
    variante_id: int
    sku: str
    cantidad: int
    costo_unitario: DineroSalida


class CompraResumen(_Salida):
    """Fila del listado: sin los artículos (se piden con `GET /api/compras/{id}`)."""

    id: int
    proveedor: ProveedorResumen
    usuario: UsuarioResumen
    fecha: FechaHoraSalida
    numero_documento: str | None
    notas: str | None
    total: DineroSalida


class CompraSalida(CompraResumen):
    articulos: list[ArticuloCompraSalida]
