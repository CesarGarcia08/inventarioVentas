"""Esquemas de M2: categorías, productos y variantes (api.md, sección 5).

Hay un esquema de salida para el administrador y otro para el vendedor. El del vendedor
no declara `precio_costo`, así que el campo no puede aparecer en su respuesta (RN-09).
"""

from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.schemas.comun import (
    DineroEntrada,
    DineroSalida,
    EnteroNoNegativo,
    IdEntrada,
    sin_caracter_nulo,
)


def _texto(largo_maximo: int):
    """Texto obligatorio: sin espacios laterales, no vacío, con largo máximo y sin NUL."""
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=largo_maximo),
        AfterValidator(sin_caracter_nulo),
    ]


def _normalizar_sku(valor: object) -> object:
    # Se hace antes de medir el largo: pasar a mayúsculas puede alargar el texto ("ß" -> "SS").
    return valor.strip().upper() if isinstance(valor, str) else valor


def _vacio_a_nada(valor: str) -> str | None:
    return valor or None


NombreCategoria = _texto(80)
NombreProducto = _texto(150)
Talla = _texto(20)
Color = _texto(30)
Sku = Annotated[
    str,
    BeforeValidator(_normalizar_sku),
    StringConstraints(min_length=1, max_length=40),
    AfterValidator(sin_caracter_nulo),
]
Descripcion = (
    Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=2000),
        AfterValidator(sin_caracter_nulo),
        AfterValidator(_vacio_a_nada),
    ]
    | None
)
PrecioCosto = Annotated[DineroEntrada, Field(ge=0)]
PrecioVenta = Annotated[DineroEntrada, Field(gt=0)]


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")  # campos desconocidos (como `stock`): 422


class _Cambios(_Entrada):
    """Base de los PATCH: solo se cambia lo que se envía.

    Los campos se declaran con su tipo sin `None` y por defecto `None`: el valor por defecto
    no se valida (campo ausente), pero un `null` enviado sí, y da 422. Solo `descripcion`
    admite `null` (borra el texto). Qué campos llegaron lo dice `model_fields_set`.
    """

    @model_validator(mode="after")
    def _al_menos_un_campo(self):
        if not self.model_fields_set:
            raise ValueError("Envía al menos un campo para modificar.")
        return self


# ---------- Entrada ----------


class CategoriaCrear(_Entrada):
    nombre: NombreCategoria


class CategoriaCambios(_Cambios):
    nombre: NombreCategoria = None


class ProductoCrear(_Entrada):
    nombre: NombreProducto
    descripcion: Descripcion = None
    categoria_id: IdEntrada
    precio_costo: PrecioCosto
    precio_venta: PrecioVenta


class ProductoCambios(_Cambios):
    nombre: NombreProducto = None
    descripcion: Descripcion = None
    categoria_id: IdEntrada = None
    precio_costo: PrecioCosto = None
    precio_venta: PrecioVenta = None
    activo: Annotated[bool, Field(strict=True)] = None


class VarianteCrear(_Entrada):
    # No hay `stock`: solo cambia con movimientos. `stock_inicial` crea el primero (RN-07).
    sku: Sku
    talla: Talla
    color: Color
    stock_minimo: EnteroNoNegativo = 0
    stock_inicial: EnteroNoNegativo = 0


class VarianteCambios(_Cambios):
    sku: Sku = None
    talla: Talla = None
    color: Color = None
    stock_minimo: EnteroNoNegativo = None


# ---------- Salida ----------


class _Salida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CategoriaSalida(_Salida):
    id: int
    nombre: str


class ProductoVendedor(_Salida):
    id: int
    nombre: str
    descripcion: str | None
    categoria: CategoriaSalida
    precio_venta: DineroSalida
    activo: bool


class ProductoAdmin(ProductoVendedor):
    precio_costo: DineroSalida


class ProductoResumen(_Salida):
    id: int
    nombre: str
    activo: bool


class VarianteVendedor(_Salida):
    id: int
    sku: str
    producto: ProductoResumen
    categoria: CategoriaSalida
    talla: str
    color: str
    stock: int
    stock_minimo: int
    precio_venta: DineroSalida


class VarianteAdmin(VarianteVendedor):
    precio_costo: DineroSalida


class ProductoDetalleVendedor(ProductoVendedor):
    variantes: list[VarianteVendedor]


class ProductoDetalleAdmin(ProductoAdmin):
    variantes: list[VarianteAdmin]


def salida_producto(producto, es_admin: bool) -> BaseModel:
    return (ProductoAdmin if es_admin else ProductoVendedor).model_validate(producto)


def salida_producto_detalle(producto, es_admin: bool) -> BaseModel:
    return (ProductoDetalleAdmin if es_admin else ProductoDetalleVendedor).model_validate(producto)


def salida_variante(variante, es_admin: bool) -> BaseModel:
    return (VarianteAdmin if es_admin else VarianteVendedor).model_validate(variante)


def pagina(items: list[BaseModel], total: int, pagina: int, tamano: int) -> dict:
    return {"items": items, "total": total, "pagina": pagina, "tamano": tamano}
