"""Redacción de la respuesta con los datos del MCP (issue #46, CA-M8-09). Sin modelo ni base."""

import pytest

from app.agent.redaccion import MAX_LINEAS, SIN_FORMATO, redactar


def fila(sku="JEAN-32", stock=6, **cambios):
    return {"sku": sku, "producto": "Jean slim fit", "talla": "32", "color": "azul",
            "stock": stock, "stock_minimo": 4, "producto_activo": True} | cambios  # fmt: skip


def usada(nombre, resultado, **argumentos):
    return {"nombre": nombre, "argumentos": argumentos, "resultado": resultado}


def stock(total, unidades, *filas):
    return {"total": total, "unidades": unidades, "items": list(filas)}


def test_stock_dice_que_se_busco_el_total_y_cada_variante():
    texto = redactar(
        [
            usada(
                "consultar_stock",
                stock(2, 24, fila(), fila("JEAN-MOM", 18, producto_activo=False)),
                categoria="Jeans",
                talla="32",
            )
        ]
    )
    assert texto == (
        "Hay 24 unidades en stock (categoría Jeans, talla 32), en 2 variantes:\n"
        "- Jean slim fit, talla 32, azul (JEAN-32): 6 unidades\n"
        "- Jean slim fit, talla 32, azul (JEAN-MOM): 18 unidades (producto inactivo)"
    )


def test_stock_vacio_agotado_y_sin_filtros():
    assert redactar([usada("consultar_stock", stock(0, 0), talla="99")]) == (
        "No encontré ninguna prenda registrada (talla 99)."
    )
    agotado = redactar([usada("consultar_stock", stock(1, 0, fila(stock=0)), talla="32")])
    assert agotado.startswith("No queda ninguna unidad (talla 32): 1 variante sin existencias.")
    assert "en stock en toda la tienda" in redactar([usada("consultar_stock", stock(1, 6, fila()))])


def test_una_lista_larga_se_corta_y_dice_cuantas_hay():
    filas = [fila(f"S-{i}", 1) for i in range(25)]
    texto = redactar([usada("stock_bajo", stock(40, 40, *filas))])
    assert texto.startswith("Hay 40 variantes con stock bajo:")
    assert texto.count("\n- ") == MAX_LINEAS
    assert texto.endswith(f"Se muestran {MAX_LINEAS} de 40.")


def test_stock_bajo_singular_agotada_y_vacio():
    filas = (fila(stock=0), fila(stock=1), fila(stock=3))
    texto = redactar([usada("stock_bajo", stock(3, 4, *filas))])
    assert "agotada, mínimo 4" in texto and "queda 1, mínimo 4" in texto
    assert "quedan 3, mínimo 4" in texto
    assert "Ninguna variante" in redactar([usada("stock_bajo", stock(0, 0))])


def test_mas_vendidos_por_producto_un_dia_vacio_y_recortado():
    datos = {"agrupar_por": "producto", "desde": "2026-12-15", "hasta": "2026-12-15",
             "categoria": None, "items": [{"clave": "Gorra", "unidades": 1}]}  # fmt: skip
    assert redactar([usada("mas_vendidos", datos)]) == (
        "Productos más vendidos el 15/12/2026, ya restadas las devoluciones:\n- Gorra: 1 unidad"
    )
    recortado = redactar([usada("mas_vendidos", datos | {"recortado_por_tamano": True})])
    assert recortado.endswith("se recortó.")
    assert redactar([usada("mas_vendidos", datos | {"items": []})]) == (
        "No hubo unidades vendidas el 15/12/2026."
    )


def test_un_periodo_con_solo_devoluciones_no_se_da_por_vacio():
    totales = {"num_ventas": 0, "ventas_total": "0.00", "devoluciones_total": "20.00",
               "neto": "-20.00"}  # fmt: skip
    datos = {"desde": "2026-12-01", "hasta": "2026-12-31", "totales": totales}
    texto = redactar([usada("ventas_por_periodo", datos)])
    assert "Devuelto: B/. 20.00" in texto and "B/. -20.00" in texto


@pytest.mark.parametrize("resultado", [{}, "texto", None, {"total": 1, "items": [3]}])
def test_datos_con_otra_forma_dan_un_texto_fijo(resultado):
    assert redactar([usada("consultar_stock", resultado)]) == SIN_FORMATO
