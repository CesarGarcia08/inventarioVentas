"""Las cinco consultas del servidor MCP. Solo lectura; reutilizan los reportes del backend.

Las consultas de ventas e inventario valorado llaman a `app.services.reportes` (la misma función
que usa la API) y se serializan con los mismos esquemas, así que los números coinciden con los
reportes (RN-24). Ninguna toca la tabla `usuarios` (RN-25). Todo texto que sale de la base
(nombres, tallas, colores) es un dato no confiable (RN-26): aquí se devuelve tal cual, como dato.
"""

import re
from datetime import date
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errores import ErrorApi
from app.models import Categoria, Producto, Variante
from app.schemas import reportes as esquemas
from app.schemas.comun import sin_caracter_nulo
from app.services import reportes
from app.services.comun import contiene

TOPE_STOCK = 100  # máximo de variantes por respuesta de consultar_stock y stock_bajo
LIMITE_DEFECTO = reportes.LIMITE_DEFECTO
LIMITE_MAXIMO = reportes.LIMITE_MAXIMO

_FECHA = re.compile(r"\d{4}-\d{2}-\d{2}")


class ErrorConsulta(Exception):
    """Un error esperado, con un mensaje claro en español para quien llama a la herramienta."""


def _texto(nombre: str, valor: str | None, maximo: int) -> str | None:
    """Texto de filtro limpio. `None` o solo espacios: sin filtro. Demasiado largo: error."""
    if valor is None:
        return None
    if not isinstance(valor, str):
        raise ErrorConsulta(f"El parámetro '{nombre}' debe ser un texto.")
    limpio = valor.strip()
    if not limpio:
        return None
    try:
        sin_caracter_nulo(limpio)
    except ValueError:
        raise ErrorConsulta(f"El parámetro '{nombre}' contiene un carácter no permitido.") from None
    if len(limpio) > maximo:
        raise ErrorConsulta(f"El parámetro '{nombre}' no puede pasar de {maximo} caracteres.")
    return limpio


def _fecha(nombre: str, valor: str) -> date:
    if not isinstance(valor, str) or not _FECHA.fullmatch(valor.strip()):
        raise ErrorConsulta(f"El parámetro '{nombre}' debe ser una fecha AAAA-MM-DD.")
    try:
        return date.fromisoformat(valor.strip())
    except ValueError:
        raise ErrorConsulta(f"El parámetro '{nombre}' no es una fecha válida.") from None


def error_de_reporte(error: ErrorApi) -> ErrorConsulta:
    """Convierte un error de los servicios (formato de la API) en un mensaje para la herramienta."""
    detalle = error.detalle
    if isinstance(detalle, list) and detalle and isinstance(detalle[0], dict):
        campo = detalle[0].get("campo")
        problema = detalle[0].get("problema")
        if campo and problema:
            return ErrorConsulta(f"Parámetro '{campo}': {problema}")
    if isinstance(detalle, dict) and detalle.get("recurso") == "categoria":
        return ErrorConsulta("No existe esa categoría.")
    return ErrorConsulta(error.mensaje)


# ---------- Stock ----------


def _fila_de_stock(variante: Variante, producto: Producto, categoria: Categoria) -> dict[str, Any]:
    return {
        "variante_id": variante.id,
        "sku": variante.sku,
        "producto_id": producto.id,
        "producto": producto.nombre,
        "categoria": categoria.nombre,
        "talla": variante.talla,
        "color": variante.color,
        "stock": variante.stock,
        "stock_minimo": variante.stock_minimo,
        "stock_bajo": variante.stock <= variante.stock_minimo,
        "producto_activo": producto.activo,
    }


def _listar_stock(sesion: Session, condiciones: list) -> dict[str, Any]:
    """Una sola sentencia: filas (con tope), total y unidades salen de la misma vista de los datos.

    `unidades` suma el stock de todas las variantes que cumplen, también las que no se muestran.
    """
    filas = sesion.execute(
        select(
            Variante,
            Producto,
            Categoria,
            func.count().over().label("total"),
            func.sum(Variante.stock).over().label("unidades"),
        )
        .join(Producto, Producto.id == Variante.producto_id)
        .join(Categoria, Categoria.id == Producto.categoria_id)
        .where(*condiciones)
        .order_by(Variante.sku, Variante.id)  # mismo orden que GET /api/variantes
        .limit(TOPE_STOCK)
    ).all()
    total = filas[0].total if filas else 0
    return {
        "total": total,
        "unidades": int(filas[0].unidades) if filas else 0,
        "mostrados": len(filas),
        "truncado": total > len(filas),
        "items": [_fila_de_stock(v, p, c) for v, p, c, *_ in filas],
    }


def consultar_stock(
    sesion: Session,
    sku: str | None = None,
    producto: str | None = None,
    categoria: str | None = None,
    talla: str | None = None,
    color: str | None = None,
) -> dict[str, Any]:
    """Variantes con su stock y stock mínimo. Los filtros se combinan (todos deben cumplirse).

    `sku`: igual, sin distinguir mayúsculas. `producto`: el nombre contiene el texto.
    `categoria`, `talla` y `color`: iguales, sin distinguir mayúsculas.
    """
    sku = _texto("sku", sku, 40)
    producto = _texto("producto", producto, 150)
    categoria = _texto("categoria", categoria, 80)
    talla = _texto("talla", talla, 20)
    color = _texto("color", color, 30)
    condiciones = []
    if sku:
        condiciones.append(Variante.sku == sku.upper())  # los SKU se guardan en mayúsculas
    if producto:
        condiciones.append(contiene(Producto.nombre, producto))
    if categoria:
        condiciones.append(func.lower(Categoria.nombre) == func.lower(categoria))
    if talla:
        condiciones.append(func.lower(Variante.talla) == func.lower(talla))
    if color:
        condiciones.append(func.lower(Variante.color) == func.lower(color))
    return _listar_stock(sesion, condiciones)


def stock_bajo(sesion: Session) -> dict[str, Any]:
    """Variantes con `stock <= stock_minimo`, como `GET /api/variantes?stock_bajo=true`."""
    return _listar_stock(sesion, [Variante.stock <= Variante.stock_minimo])


# ---------- Reportes ----------


def ventas_por_periodo(sesion: Session, desde: str, hasta: str) -> dict[str, Any]:
    inicio, fin = _fecha("desde", desde), _fecha("hasta", hasta)
    try:
        datos = reportes.ventas_por_dia(sesion, inicio, fin)
    except ErrorApi as error:
        raise error_de_reporte(error) from None
    return esquemas.VentasPorDia.model_validate(datos).model_dump(mode="json")


def mas_vendidos(
    sesion: Session,
    desde: str,
    hasta: str,
    agrupar_por: Literal["producto", "talla"] = "producto",
    categoria: str | None = None,
    limite: int = LIMITE_DEFECTO,
) -> dict[str, Any]:
    inicio, fin = _fecha("desde", desde), _fecha("hasta", hasta)
    if agrupar_por not in ("producto", "talla"):
        raise ErrorConsulta("El parámetro 'agrupar_por' debe ser 'producto' o 'talla'.")
    categoria = _texto("categoria", categoria, 80)
    categoria_id = None
    if categoria:
        categoria_id = sesion.scalar(
            select(Categoria.id).where(func.lower(Categoria.nombre) == func.lower(categoria))
        )
        if categoria_id is None:
            raise ErrorConsulta(f"No existe la categoría '{categoria}'.")
    try:
        datos = reportes.mas_vendidos(sesion, inicio, fin, agrupar_por, categoria_id, limite)
    except ErrorApi as error:
        raise error_de_reporte(error) from None
    return esquemas.salida_mas_vendidos(datos).model_dump(mode="json")


def valor_inventario(sesion: Session) -> dict[str, Any]:
    return esquemas.ValorInventario.model_validate(reportes.valor_inventario(sesion)).model_dump(
        mode="json"
    )
