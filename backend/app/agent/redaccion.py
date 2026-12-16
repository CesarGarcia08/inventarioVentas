"""Escribe la respuesta del asistente con los datos que devolvió el MCP (issue #46, RN-26).

El modelo solo elige las consultas. Aquí no se usa ningún texto suyo: un modelo pequeño se
equivoca al sumar, contar o copiar, y así las cifras de la respuesta son siempre las de la base.
Los textos que vienen de la base (nombres, tallas, colores) son datos: se copian en una sola línea.
"""

from collections.abc import Callable
from datetime import date
from typing import Any

MAX_LINEAS = 10  # la lista completa va en la tabla de la pantalla
SIN_FORMATO = "Hice la consulta, pero no pude escribir el resultado. Revisa los datos de la tabla."


def _texto(valor: Any) -> str:
    return " ".join(str(valor).split())


def _fecha(valor: Any) -> str:
    try:
        return f"{date.fromisoformat(str(valor)):%d/%m/%Y}"
    except ValueError:
        return _texto(valor)


def _cuantos(numero: int, singular: str, plural: str) -> str:
    return f"{numero} {singular if numero == 1 else plural}"


def _periodo(datos: dict[str, Any]) -> str:
    desde, hasta = _fecha(datos["desde"]), _fecha(datos["hasta"])
    return f"el {desde}" if desde == hasta else f"del {desde} al {hasta}"


def _con_lista(titulo: str, lineas: list[str], total: int) -> str:
    """Título y hasta MAX_LINEAS filas; si hay más, dice cuántas faltan."""
    visibles = lineas[:MAX_LINEAS]
    texto = "\n".join([titulo, *(f"- {linea}" for linea in visibles)])
    if total > len(visibles):
        texto += f"\nSe muestran {len(visibles)} de {total}."
    return texto


def _quedan(stock: int) -> str:
    if stock == 0:
        return "agotada"
    return "queda 1" if stock == 1 else f"quedan {stock}"


def _prenda(fila: dict[str, Any]) -> str:
    return (
        f"{_texto(fila['producto'])}, talla {_texto(fila['talla'])}, "
        f"{_texto(fila['color'])} ({_texto(fila['sku'])})"
    )


def _inactivo(fila: dict[str, Any]) -> str:
    return " (producto inactivo)" if fila.get("producto_activo") is False else ""


def _consultar_stock(argumentos: dict[str, Any], datos: dict[str, Any]) -> str:
    nombres = (
        ("producto", "producto"),
        ("categoria", "categoría"),
        ("talla", "talla"),
        ("color", "color"),
        ("sku", "SKU"),
    )
    filtros = ", ".join(f"{n} {_texto(argumentos[k])}" for k, n in nombres if argumentos.get(k))
    busqueda = f" ({filtros})" if filtros else " en toda la tienda"
    total, unidades = int(datos["total"]), int(datos["unidades"])
    if total == 0:
        return f"No encontré ninguna prenda registrada{busqueda}."
    variantes = _cuantos(total, "variante", "variantes")
    if unidades == 0:
        titulo = f"No queda ninguna unidad{busqueda}: {variantes} sin existencias."
    else:
        hay = _cuantos(unidades, "unidad", "unidades")
        titulo = f"Hay {hay} en stock{busqueda}, en {variantes}:"
    lineas = [
        f"{_prenda(f)}: {_cuantos(f['stock'], 'unidad', 'unidades')}" + _inactivo(f)
        for f in datos["items"]
    ]
    return _con_lista(titulo, lineas, total)


def _stock_bajo(argumentos: dict[str, Any], datos: dict[str, Any]) -> str:
    total = int(datos["total"])
    if total == 0:
        return "Ninguna variante está en su stock mínimo o por debajo."
    cuantas = _cuantos(total, "variante", "variantes")
    lineas = [
        f"{_prenda(f)}: {_quedan(f['stock'])}, mínimo {f['stock_minimo']}{_inactivo(f)}"
        for f in datos["items"]
    ]
    return _con_lista(f"Hay {cuantas} con stock bajo:", lineas, total)


def _ventas_por_periodo(argumentos: dict[str, Any], datos: dict[str, Any]) -> str:
    t = datos["totales"]
    periodo = _periodo(datos)
    if t["num_ventas"] == 0 and float(t["devoluciones_total"]) == 0:
        return f"No hubo ventas ni devoluciones {periodo}."
    return (
        f"Ventas {periodo}:\n"
        f"- Vendido: B/. {t['ventas_total']} en {_cuantos(t['num_ventas'], 'venta', 'ventas')}\n"
        f"- Devuelto: B/. {t['devoluciones_total']}\n"
        f"- Neto, ya restadas las devoluciones: B/. {t['neto']}"
    )


def _mas_vendidos(argumentos: dict[str, Any], datos: dict[str, Any]) -> str:
    por_talla = datos["agrupar_por"] == "talla"
    categoria = datos.get("categoria")
    de = f" de {_texto(categoria['nombre'])}" if categoria else ""
    periodo = _periodo(datos)
    if not datos["items"]:
        return f"No hubo unidades vendidas{de} {periodo}."
    titulo = f"{'Tallas' if por_talla else 'Productos'} más vendidos{de} {periodo}"
    if por_talla:
        titulo = titulo.replace("vendidos", "vendidas", 1)
    lineas = [
        f"{'Talla ' if por_talla else ''}{_texto(f['clave'])}: "
        f"{_cuantos(f['unidades'], 'unidad', 'unidades')}"
        for f in datos["items"]
    ]
    texto = _con_lista(f"{titulo}, ya restadas las devoluciones:", lineas, len(lineas))
    if datos.get("recortado_por_tamano"):
        texto += "\nLa lista era muy larga y se recortó."
    return texto


def _valor_inventario(argumentos: dict[str, Any], datos: dict[str, Any]) -> str:
    return (
        "Inventario actual:\n"
        f"- A precio de venta: B/. {datos['valor_venta']}\n"
        f"- A precio de costo: B/. {datos['valor_costo']}\n"
        f"- {_cuantos(datos['unidades'], 'unidad', 'unidades')} en "
        f"{_cuantos(datos['variantes'], 'variante', 'variantes')}"
    )


_PLANTILLAS: dict[str, Callable[[dict[str, Any], dict[str, Any]], str]] = {
    "consultar_stock": _consultar_stock,
    "stock_bajo": _stock_bajo,
    "ventas_por_periodo": _ventas_por_periodo,
    "mas_vendidos": _mas_vendidos,
    "valor_inventario": _valor_inventario,
}


def redactar(usadas: list[dict[str, Any]]) -> str:
    """Un párrafo por consulta, en orden y sin repetir. Datos con otra forma: texto fijo."""
    parrafos: list[str] = []
    for usada in usadas:
        try:
            parrafo = _PLANTILLAS[usada["nombre"]](usada["argumentos"], usada["resultado"])
        except (KeyError, TypeError, ValueError, AttributeError):
            parrafo = SIN_FORMATO
        if parrafo not in parrafos:
            parrafos.append(parrafo)
    return "\n\n".join(parrafos)
