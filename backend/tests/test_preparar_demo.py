"""Datos de demostración (issue #17): `python -m app.preparar_demo`.

La base `percha_demo` no existe en CI ni en los equipos de prueba: aquí se usa `percha_test` con
`sufijo="_test"` (la función que siembra va separada de la comprobación del nombre). Una sola
siembra se comparte entre las pruebas de solo lectura; las que vuelven a sembrar van al final y la
de la venta en vivo, que cambia datos, es la última del archivo.
"""

import os
from datetime import UTC, date, datetime, timedelta
from urllib.error import URLError

import pytest
from alembic import command
from sqlalchemy import create_engine, make_url, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import preparar_demo as demo
from app import reloj as reloj_app
from app.config import get_settings
from app.models import Usuario
from app.schemas.comun import ZONA_PANAMA
from app.schemas.ventas import VentaCrear
from app.seguridad import verificar_password
from app.services import alertas, ventas
from tests.conftest import AjustesPrueba, config_alembic, verificar_stock_igual_a_movimientos

# Capturados al importar el módulo, antes de que los fixtures automáticos los sustituyan.
PUBLICAR_REAL = alertas.publicar
CONFIGURACION_REAL = alertas.configuracion

PASS_ADMIN = "clave-admin-de-prueba-1"
PASS_VENDEDOR = "clave-vendedor-de-prueba-2"
DIA = "(fecha AT TIME ZONE 'UTC' - interval '5 hours')::date"


def _url_prueba() -> str:
    """TEST_DATABASE_URL: local se omite si falta; en CI falla. Solo bases `*_test`."""
    url = AjustesPrueba().test_database_url
    if not url:
        if os.getenv("CI"):
            pytest.fail("En CI TEST_DATABASE_URL es obligatoria y no está definida.")
        pytest.skip("TEST_DATABASE_URL no está definida: se omite la prueba con PostgreSQL real.")
    nombre = make_url(url).database or ""
    if not nombre.endswith("_test") or nombre == "percha_e2e_test":
        pytest.fail(f"TEST_DATABASE_URL debe apuntar a una base *_test propia (es '{nombre}').")
    return url


@pytest.fixture(scope="module")
def url_prueba() -> str:
    return _url_prueba()


@pytest.fixture(scope="module")
def motor_demo(url_prueba):
    """Motor de la base de pruebas con el esquema al día; al terminar deja las tablas vacías."""
    command.upgrade(config_alembic(url_prueba), "head")
    motor = create_engine(url_prueba, connect_args={"connect_timeout": 2})
    yield motor
    with motor.begin() as conexion:
        conexion.execute(text(f"TRUNCATE {', '.join(demo.TABLAS)} RESTART IDENTITY CASCADE"))
    motor.dispose()


def _no_enviar(*args, **kwargs):
    raise AssertionError("preparar la demostración no debe enviar webhooks")


@pytest.fixture(scope="module")
def sembrado(motor_demo) -> demo.Resumen:
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(alertas, "publicar", _no_enviar)  # red de seguridad extra en estas pruebas
        return demo.sembrar(motor_demo, PASS_ADMIN, PASS_VENDEDOR, sufijo="_test")


def consulta(motor, sql: str, **parametros):
    with motor.connect() as conexion:
        return conexion.execute(text(sql), parametros).all()


def escalar(motor, sql: str, **parametros):
    with motor.connect() as conexion:
        return conexion.scalar(text(sql), parametros)


def conteos(motor) -> dict[str, int]:
    return {t: escalar(motor, f"SELECT count(*) FROM {t}") for t in demo.TABLAS}


def huella(motor) -> dict:
    """Todo lo que debe ser igual entre dos corridas el mismo día (la hora de hoy puede variar)."""
    return {
        "conteos": conteos(motor),
        "stock": consulta(motor, "SELECT sku, stock, stock_minimo FROM variantes ORDER BY sku"),
        "ventas": consulta(
            motor,
            f"SELECT id, {DIA}, subtotal, descuento_total, itbms, total FROM ventas ORDER BY id",
        ),
        "devoluciones": consulta(
            motor, f"SELECT id, venta_id, {DIA}, monto_reembolso FROM devoluciones ORDER BY id"
        ),
        "movimientos": consulta(
            motor,
            "SELECT variante_id, tipo, cantidad, stock_resultante, venta_id, compra_id, "
            "devolucion_id FROM movimientos_inventario ORDER BY id",
        ),
        "promociones": consulta(
            motor,
            "SELECT nombre, descuento_pct, fecha_inicio, fecha_fin, categoria_id "
            "FROM promociones ORDER BY id",
        ),
        "alertas": consulta(
            motor,
            "SELECT variante_id, stock_al_emitir, estado_envio, repuesta_en IS NULL "
            "FROM alertas_stock ORDER BY id",
        ),
    }


# ---------- Nombre de la base: la protección ----------


@pytest.mark.parametrize(
    ("nombre", "sufijo"),
    [("percha", "_demo"), ("percha_test", "_demo"), ("percha_demo_viejo", "_demo")],
)
def test_comprobar_nombre_se_niega_si_no_termina_en_el_sufijo(nombre, sufijo):
    with pytest.raises(demo.BaseNoPermitida):
        demo.comprobar_nombre(nombre, sufijo)


@pytest.mark.parametrize("nombre", ["percha", "percha_e2e_test"])
def test_nunca_se_toca_percha_ni_la_base_de_e2e(nombre):
    for sufijo in ("_demo", "_test", ""):
        with pytest.raises(demo.BaseNoPermitida):
            demo.comprobar_nombre(nombre, sufijo)


def test_comprobar_nombre_acepta_una_base_demo():
    demo.comprobar_nombre("percha_demo", "_demo")
    demo.comprobar_nombre("otra_demo", "_demo")


def test_se_niega_ante_una_base_que_no_termina_en_demo_sin_borrar_nada(
    motor_demo, sembrado, url_prueba, monkeypatch
):
    antes = huella(motor_demo)
    assert antes["conteos"]["ventas"] > 0
    migradas = []  # la base se comprueba antes de migrar: no debe llegar a llamarse
    monkeypatch.setattr(demo, "aplicar_migraciones", migradas.append)

    with pytest.raises(demo.BaseNoPermitida):
        demo.sembrar(motor_demo, PASS_ADMIN, PASS_VENDEDOR)  # sufijo por defecto: `_demo`
    with pytest.raises(demo.BaseNoPermitida):
        demo.preparar(make_url(url_prueba), PASS_ADMIN, PASS_VENDEDOR)

    assert migradas == []
    assert huella(motor_demo) == antes


def test_pide_otra_contrasena_si_es_muy_corta_o_muy_larga(monkeypatch, capsys):
    entradas = iter(["corta", "x" * 257, PASS_ADMIN, PASS_ADMIN])
    monkeypatch.setattr(demo.getpass, "getpass", lambda _: next(entradas))

    assert demo._pedir_password("administrador") == PASS_ADMIN

    errores = capsys.readouterr().err
    assert "al menos 8" in errores
    assert "No puede pasar de 256" in errores


def test_la_url_de_demostracion_solo_cambia_el_nombre_de_la_base():
    url = demo.url_de_demostracion("postgresql+psycopg://usuario:clave@localhost:5432/percha")
    assert url.database == "percha_demo"
    assert (url.username, url.password, url.host, url.port) == (
        "usuario",
        "clave",
        "localhost",
        5432,
    )
    assert url.drivername == "postgresql+psycopg"


# ---------- El plan de la historia (sin base de datos) ----------


def _ahora(hoy: date, hora: int = 14, minuto: int = 0) -> datetime:
    return datetime(hoy.year, hoy.month, hoy.day, hora, minuto, tzinfo=ZONA_PANAMA)


@pytest.mark.parametrize("dias", range(0, 70, 3))
def test_el_plan_es_valido_cualquier_dia_del_calendario(dias):
    hoy = date(2026, 12, 1) + timedelta(days=dias)
    for ahora in (_ahora(hoy), _ahora(hoy, 0, 5)):
        plan = demo.planificar(
            hoy, ahora
        )  # asserts internos: sin stock negativo, demo a 1 del mínimo
        momentos = [e.momento for e in plan.eventos]
        assert momentos == sorted(momentos)
        assert max(momentos) < ahora, "hay eventos con fecha futura"
        assert min(momentos) >= _ahora(hoy - timedelta(days=demo.DIAS_HISTORIA + 1), 0)
        por_dia = {
            (e.dia, e.tipo) for e in plan.eventos
        }  # ventas de hoy y de ayer, y devolución de la venta grande
        assert (0, "venta") in por_dia
        assert (-1, "venta") in por_dia or hoy.day == 1
        assert plan.dia_neto_negativo.month == hoy.month
        # Una devolución es siempre posterior a su venta.
        momento_venta = {e.datos["clave"]: e.momento for e in plan.eventos if e.tipo == "venta"}
        for e in plan.eventos:
            if e.tipo == "devolucion":
                assert e.momento > momento_venta[e.datos["venta"]]


def test_el_plan_es_el_mismo_con_la_misma_fecha():
    hoy = date(2026, 12, 15)
    uno = demo.planificar(hoy, _ahora(hoy))
    dos = demo.planificar(hoy, _ahora(hoy))
    assert [(e.tipo, e.dia, e.momento, e.datos) for e in uno.eventos] == [
        (e.tipo, e.dia, e.momento, e.datos) for e in dos.eventos
    ]


# ---------- Datos sembrados ----------


def test_resumen_con_los_datos_del_enunciado(sembrado):
    c = sembrado.conteos
    assert c["usuarios"] == 2
    assert c["categorias"] == 5
    assert 10 <= c["productos"] <= 14
    assert c["variantes"] > c["productos"]
    assert c["proveedores"] >= 3 and c["compras"] >= 3
    assert c["devoluciones"] >= 6
    assert c["ventas"] > 100
    assert sembrado.sku_demo == demo.SKU_DEMO == "JEAN-32"
    assert sembrado.emails == ("admin@percha.test", "vendedor@percha.test")
    assert sembrado.ventas_mes > 0
    assert sembrado.neto_mes == sembrado.total_ventas_mes - sembrado.devoluciones_mes


def test_catalogo_variado(motor_demo, sembrado):
    categorias = {f[0] for f in consulta(motor_demo, "SELECT nombre FROM categorias")}
    assert "Jeans" in categorias
    por_producto = consulta(
        motor_demo,
        "SELECT count(DISTINCT talla), count(DISTINCT color) FROM variantes GROUP BY producto_id",
    )
    assert sum(1 for tallas, _ in por_producto if tallas > 1) >= 5
    assert sum(1 for _, colores in por_producto if colores > 1) >= 5
    assert escalar(motor_demo, "SELECT count(DISTINCT color) FROM variantes") >= 8
    assert escalar(motor_demo, "SELECT count(DISTINCT talla) FROM variantes") >= 6


def test_stock_igual_a_la_suma_de_movimientos_y_sin_saldos_negativos(motor_demo, sembrado):
    verificar_stock_igual_a_movimientos(motor_demo)
    assert escalar(motor_demo, "SELECT count(*) FROM variantes WHERE stock < 0") == 0
    # Saldo corriente por variante en orden de fecha (y de id): nunca baja de cero.
    minimo = escalar(
        motor_demo,
        "SELECT min(saldo) FROM (SELECT SUM(cantidad) OVER (PARTITION BY variante_id "
        "ORDER BY fecha, id) AS saldo FROM movimientos_inventario) t",
    )
    assert minimo >= 0


def test_las_fechas_son_coherentes_y_relativas_a_hoy(motor_demo, sembrado):
    hoy = sembrado.hoy
    for tabla, columna in (
        ("ventas", "fecha"),
        ("compras", "fecha"),
        ("devoluciones", "fecha"),
        ("movimientos_inventario", "fecha"),
        ("alertas_stock", "emitida_en"),
        ("promociones", "creado_en"),
    ):
        assert escalar(motor_demo, f"SELECT count(*) FROM {tabla} WHERE {columna} > now()") == 0
        assert escalar(motor_demo, f"SELECT count(*) FROM {tabla} WHERE {columna} = now()") == 0

    dias_ventas = {f[0] for f in consulta(motor_demo, f"SELECT DISTINCT {DIA} FROM ventas")}
    assert hoy in dias_ventas and hoy - timedelta(days=1) in dias_ventas
    assert min(dias_ventas) >= hoy - timedelta(days=demo.DIAS_HISTORIA)
    assert min(dias_ventas) <= hoy - timedelta(days=40)  # la historia llega hasta hace ~45 días
    mes_actual = [d for d in dias_ventas if (d.year, d.month) == (hoy.year, hoy.month)]
    anterior = [d for d in dias_ventas if (d.year, d.month) < (hoy.year, hoy.month)]
    assert mes_actual and anterior

    # Cada devolución es posterior a su venta; cada movimiento lleva la fecha de su documento.
    assert (
        escalar(
            motor_demo,
            "SELECT count(*) FROM devoluciones d JOIN ventas v ON v.id = d.venta_id "
            "WHERE d.fecha <= v.fecha",
        )
        == 0
    )
    for documento, columna in (("ventas", "venta_id"), ("compras", "compra_id"),
                               ("devoluciones", "devolucion_id")):  # fmt: skip
        assert (
            escalar(
                motor_demo,
                f"SELECT count(*) FROM movimientos_inventario m JOIN {documento} d "
                f"ON m.{columna} = d.id WHERE m.fecha <> d.fecha",
            )
            == 0
        )
    # Las compras anteceden a las ventas de lo que compran: la primera entrada de cada variante
    # vendida es anterior a su primera venta.
    assert (
        escalar(
            motor_demo,
            "SELECT count(*) FROM (SELECT variante_id, "
            "min(fecha) FILTER (WHERE cantidad > 0) AS entrada, "
            "min(fecha) FILTER (WHERE tipo = 'venta') AS venta FROM movimientos_inventario "
            "GROUP BY variante_id) t "
            "WHERE venta IS NOT NULL AND (entrada IS NULL OR entrada > venta)",
        )
        == 0
    )
    # Orden de movimientos = orden cronológico por variante.
    assert (
        escalar(
            motor_demo,
            "SELECT count(*) FROM (SELECT fecha, lag(fecha) OVER (PARTITION BY variante_id "
            "ORDER BY id) AS anterior FROM movimientos_inventario) t WHERE anterior > fecha",
        )
        == 0
    )


def test_el_mes_tiene_un_dia_con_neto_negativo(motor_demo, sembrado):
    hoy = sembrado.hoy
    assert sembrado.dias_neto_negativo
    assert all((d.year, d.month) == (hoy.year, hoy.month) for d in sembrado.dias_neto_negativo)
    negativos = consulta(
        motor_demo,
        f"""
        SELECT d.dia FROM (
            SELECT {DIA} AS dia, sum(total) AS vendido, 0::numeric AS devuelto
            FROM ventas GROUP BY 1
            UNION ALL
            SELECT {DIA}, 0, sum(monto_reembolso) FROM devoluciones GROUP BY 1
        ) d GROUP BY d.dia HAVING sum(d.vendido) - sum(d.devuelto) < 0
        """,
    )
    dias = {f[0] for f in negativos if (f[0].year, f[0].month) == (hoy.year, hoy.month)}
    assert dias == set(sembrado.dias_neto_negativo)


def test_promociones_vigentes_una_vencida_y_descuento_limitado(motor_demo, sembrado):
    hoy = sembrado.hoy
    vigentes = consulta(
        motor_demo,
        "SELECT categoria_id FROM promociones WHERE activa AND fecha_inicio <= :hoy "
        "AND fecha_fin >= :hoy",
        hoy=hoy,
    )
    por_categoria = [f[0] for f in vigentes if f[0] is not None]
    assert len(por_categoria) == len(set(por_categoria)) == 5  # una por categoría
    assert sum(1 for f in vigentes if f[0] is None) == 1  # una de toda la tienda
    vencidas = escalar(
        motor_demo, "SELECT count(*) FROM promociones WHERE fecha_fin < :hoy", hoy=hoy
    )
    assert vencidas >= 1
    # Cada venta con promoción la tenía vigente ese día (RN-17), y alguna quedó limitada (RN-19).
    assert (
        escalar(
            motor_demo,
            "SELECT count(*) FROM detalle_venta dv JOIN ventas v ON v.id = dv.venta_id "
            "JOIN promociones p ON p.id = dv.promocion_id WHERE NOT p.activa OR "
            "(v.fecha AT TIME ZONE 'UTC' - interval '5 hours')::date "
            "NOT BETWEEN p.fecha_inicio AND p.fecha_fin",
        )
        == 0
    )
    assert escalar(motor_demo, "SELECT count(*) FROM detalle_venta WHERE promocion_id IS NULL") > 0
    assert escalar(motor_demo, "SELECT count(*) FROM detalle_venta WHERE descuento_limitado") >= 1
    # Alguna venta usó la promoción vencida, cuando estaba vigente.
    assert (
        escalar(
            motor_demo,
            "SELECT count(*) FROM detalle_venta dv JOIN promociones p ON p.id = dv.promocion_id "
            "WHERE p.fecha_fin < :hoy",
            hoy=hoy,
        )
        > 0
    )


def test_la_prenda_de_la_demostracion_queda_a_una_unidad_del_minimo(motor_demo, sembrado):
    fila = consulta(
        motor_demo,
        "SELECT v.id, v.stock, v.stock_minimo, p.nombre FROM variantes v "
        "JOIN productos p ON p.id = v.producto_id WHERE v.sku = :sku",
        sku=demo.SKU_DEMO,
    )
    assert len(fila) == 1
    variante_id, stock, minimo, _ = fila[0]
    assert stock == minimo + 1 and minimo > 0
    abiertas = escalar(
        motor_demo,
        "SELECT count(*) FROM alertas_stock WHERE variante_id = :v AND repuesta_en IS NULL",
        v=variante_id,
    )
    assert abiertas == 0
    assert len(demo.SKU_DEMO) <= 10


def test_hay_variantes_con_stock_bajo_y_agotadas(motor_demo, sembrado):
    bajas = escalar(
        motor_demo, "SELECT count(*) FROM variantes WHERE stock > 0 AND stock <= stock_minimo"
    )
    agotadas = escalar(motor_demo, "SELECT count(*) FROM variantes WHERE stock = 0")
    assert bajas >= 3 and agotadas >= 1


def test_las_alertas_quedan_en_un_estado_verdadero(motor_demo, sembrado):
    estados = consulta(
        motor_demo, "SELECT estado_envio, error_envio, enviada_en FROM alertas_stock"
    )
    assert estados, "debe haber alertas abiertas por las variantes con stock bajo"
    for estado, error, enviada_en in estados:
        assert estado == "fallida"  # nada se envió: no puede decir 'enviada' ni 'pendiente'
        assert error and "No enviada" in error
        assert enviada_en is None
    # Una alerta abierta por cada variante que está en o bajo su mínimo, y ninguna más.
    con_alerta = {
        f[0]
        for f in consulta(
            motor_demo, "SELECT variante_id FROM alertas_stock WHERE repuesta_en IS NULL"
        )
    }
    bajas = {
        f[0] for f in consulta(motor_demo, "SELECT id FROM variantes WHERE stock <= stock_minimo")
    }
    assert con_alerta == bajas


def test_usuarios_fijos_y_contrasenas_con_hash(motor_demo, sembrado):
    filas = consulta(motor_demo, "SELECT email, rol, activo, password_hash FROM usuarios")
    por_correo = {f[0]: f for f in filas}
    assert set(por_correo) == {"admin@percha.test", "vendedor@percha.test"}
    assert por_correo["admin@percha.test"][1] == "administrador"
    assert por_correo["vendedor@percha.test"][1] == "vendedor"
    assert all(f[2] for f in filas)
    assert verificar_password(PASS_ADMIN, por_correo["admin@percha.test"][3])
    assert verificar_password(PASS_VENDEDOR, por_correo["vendedor@percha.test"][3])
    assert not verificar_password(PASS_VENDEDOR, por_correo["admin@percha.test"][3])
    for _, _, _, hash_ in filas:
        assert PASS_ADMIN not in hash_ and PASS_VENDEDOR not in hash_


def test_la_verificacion_final_no_encuentra_problemas(motor_demo, sembrado):
    with motor_demo.connect() as conexion:
        assert demo.verificar_datos(conexion) == []


# ---------- Permisos del rol de la IA ----------


def _rol_para_probar(motor, monkeypatch):
    """`mcp_lector` si existe; si no, un rol temporal (solo si el usuario puede crear roles)."""
    if escalar(motor, "SELECT 1 FROM pg_roles WHERE rolname = 'mcp_lector'"):
        return "mcp_lector", False
    try:
        with motor.begin() as conexion:
            conexion.execute(text("CREATE ROLE rol_demo_prueba_test"))
    except SQLAlchemyError:
        pytest.skip("No existe mcp_lector y este usuario no puede crear roles de prueba.")
    monkeypatch.setattr(demo, "ROL_MCP", "rol_demo_prueba_test")
    return "rol_demo_prueba_test", True


def test_el_rol_de_la_ia_solo_lee_y_nunca_usuarios(motor_demo, url_prueba, monkeypatch):
    rol, temporal = _rol_para_probar(motor_demo, monkeypatch)
    try:
        resumen = demo.sembrar(motor_demo, PASS_ADMIN, PASS_VENDEDOR, sufijo="_test")
        if resumen.mcp == "sin_permiso":
            pytest.skip("Este usuario no es dueño de la base y no puede conceder permisos.")
        assert resumen.mcp == "concedido"

        def tiene(tabla: str, privilegio: str) -> bool:
            return escalar(
                motor_demo, "SELECT has_table_privilege(:rol, :tabla, :p)",
                rol=rol, tabla=tabla, p=privilegio,
            )  # fmt: skip

        for tabla in demo._tablas_mcp():
            assert tiene(tabla, "SELECT"), tabla
            for escritura in ("INSERT", "UPDATE", "DELETE", "TRUNCATE"):
                assert not tiene(tabla, escritura), (tabla, escritura)
        assert "usuarios" not in demo._tablas_mcp()
        assert not tiene("usuarios", "SELECT")
        assert not escalar(
            motor_demo, "SELECT has_any_column_privilege(:rol, 'usuarios', 'SELECT')", rol=rol
        )
        assert not tiene("alertas_stock", "SELECT")  # el MCP no la usa y no se le concede
    finally:
        if temporal:
            with motor_demo.begin() as conexion:
                conexion.execute(text(f"DROP OWNED BY {rol}"))
                conexion.execute(text(f"DROP ROLE {rol}"))


def test_sin_el_rol_de_la_ia_avisa_y_sigue(motor_demo, monkeypatch):
    monkeypatch.setattr(demo, "ROL_MCP", "rol_que_no_existe_nunca_xyz")
    with motor_demo.connect() as conexion:
        assert demo._conceder_lectura_mcp(conexion) == "rol_no_existe"


def test_la_lista_de_tablas_del_rol_sale_del_script_sql():
    tablas = demo._tablas_mcp()
    assert {"variantes", "ventas", "detalle_venta", "devoluciones"} <= set(tablas)
    assert "usuarios" not in tablas


# ---------- El comando (`main`) ----------


class _Contrasenas:
    """Sustituye a getpass: entrega las contraseñas en orden y cuenta las veces que se pidió."""

    def __init__(self, *valores: str) -> None:
        self.valores = list(valores)
        self.pedidas = 0

    def __call__(self, prompt: str = "") -> str:
        self.pedidas += 1
        return self.valores.pop(0)


def _preparar_main(monkeypatch, url_prueba, nombre, sufijo, contrasenas):
    url = make_url(url_prueba).set(database=nombre)
    monkeypatch.setattr(demo, "_url_de_configuracion", lambda: url.render_as_string(False))
    monkeypatch.setattr(demo, "NOMBRE_BASE_DEMO", nombre)
    monkeypatch.setattr(demo, "SUFIJO_DEMO", sufijo)
    monkeypatch.setattr(demo.getpass, "getpass", contrasenas)
    return url


def test_main_no_imprime_contrasenas_ni_la_url(
    motor_demo, sembrado, url_prueba, monkeypatch, capsys
):
    secreto_admin, secreto_vendedor = "Zq-admin-secreta-91", "Zq-vendedor-secreta-92"
    contrasenas = _Contrasenas(secreto_admin, secreto_admin, secreto_vendedor, secreto_vendedor)
    nombre = make_url(url_prueba).database
    url = _preparar_main(monkeypatch, url_prueba, nombre, "_test", contrasenas)

    codigo = demo.main([])
    salida = capsys.readouterr()
    todo = salida.out + salida.err

    assert codigo == 0, todo
    assert contrasenas.pedidas == 4
    for secreto in (secreto_admin, secreto_vendedor):
        assert secreto not in todo
    if url.password:
        assert url.password not in todo
    assert "postgresql" not in todo and "@localhost" not in todo
    for esperado in ("admin@percha.test", "vendedor@percha.test", demo.SKU_DEMO, "ventas",
                     "DATABASE_URL", "MCP_DATABASE_URL", "percha_demo"):  # fmt: skip
        assert esperado in todo
    # Quedó sembrado con la contraseña pedida.
    correo = escalar(motor_demo, "SELECT password_hash FROM usuarios WHERE rol = 'administrador'")
    assert verificar_password(secreto_admin, correo)


def test_main_se_niega_si_la_base_no_termina_en_demo(
    motor_demo, sembrado, url_prueba, monkeypatch, capsys
):
    antes = conteos(motor_demo)
    contrasenas = _Contrasenas()
    nombre = make_url(url_prueba).database
    _preparar_main(monkeypatch, url_prueba, nombre, "_demo", contrasenas)  # `percha_test` != _demo

    assert demo.main([]) == demo.CODIGO_BASE_NO_PERMITIDA
    salida = capsys.readouterr()
    assert "Me niego" in salida.err
    assert "postgresql" not in salida.out + salida.err
    assert contrasenas.pedidas == 0  # ni siquiera pide contraseñas
    assert conteos(motor_demo) == antes


def test_main_explica_como_crear_la_base_si_no_existe(url_prueba, monkeypatch, capsys):
    contrasenas = _Contrasenas()
    _preparar_main(
        monkeypatch, url_prueba, "percha_demo_que_no_existe_prueba", "_demo", contrasenas
    )

    codigo = demo.main([])
    salida = capsys.readouterr()

    assert codigo == demo.CODIGO_BASE_NO_EXISTE != 0
    assert "pgAdmin" in salida.err and "CREATEDB" in salida.err and "Owner" in salida.err
    assert "postgresql" not in salida.out + salida.err
    assert contrasenas.pedidas == 0


def test_main_repite_la_contrasena_si_no_coincide(
    motor_demo, sembrado, url_prueba, monkeypatch, capsys
):
    contrasenas = _Contrasenas("corta", "una-contrasena-valida", "otra-distinta-123",
                               "contrasena-correcta-1", "contrasena-correcta-1",
                               "vendedor-correcta-2", "vendedor-correcta-2")  # fmt: skip
    nombre = make_url(url_prueba).database
    _preparar_main(monkeypatch, url_prueba, nombre, "_test", contrasenas)

    assert demo.main([]) == 0
    salida = capsys.readouterr()
    assert "al menos" in salida.err and "no coinciden" in salida.err
    for secreto in ("corta", "una-contrasena-valida", "otra-distinta-123", "contrasena-correcta-1"):
        assert secreto not in salida.out + salida.err


# ---------- Repetible y casos de calendario (vuelven a sembrar) ----------


def test_es_repetible_con_el_mismo_resultado(motor_demo, sembrado):
    antes = huella(motor_demo)
    demo.sembrar(motor_demo, PASS_ADMIN, PASS_VENDEDOR, sufijo="_test")
    despues = huella(motor_demo)
    assert despues == antes
    assert escalar(motor_demo, "SELECT min(id) FROM ventas") == 1  # los ids vuelven a empezar


def test_si_falla_a_medias_no_queda_nada_a_medias(motor_demo, sembrado, monkeypatch):
    antes = huella(motor_demo)
    reloj_antes = reloj_app.ahora

    def falla(*args, **kwargs):
        raise RuntimeError("falla simulada")

    monkeypatch.setattr(demo.devoluciones, "registrar_devolucion", falla)
    with pytest.raises(RuntimeError, match="falla simulada"):
        demo.sembrar(motor_demo, "otra-clave-de-prueba-3", "otra-clave-de-prueba-4", sufijo="_test")
    assert huella(motor_demo) == antes  # todo se deshizo: ni vaciado ni datos nuevos
    assert reloj_app.ahora is reloj_antes  # el reloj de la aplicación se restituyó


def test_el_dia_uno_del_mes_el_neto_negativo_es_hoy(motor_demo):
    ahora_real = datetime.now(ZONA_PANAMA)
    ahora = datetime(ahora_real.year, ahora_real.month, 1, 0, 0, 30, tzinfo=ZONA_PANAMA)
    if ahora > ahora_real:
        pytest.skip("Es el primer segundo del mes: no hay un instante pasado para simular.")
    resumen = demo.sembrar(motor_demo, PASS_ADMIN, PASS_VENDEDOR, sufijo="_test", ahora=ahora)
    assert resumen.hoy.day == 1
    assert resumen.dias_neto_negativo == [resumen.hoy]
    with motor_demo.connect() as conexion:
        assert demo.verificar_datos(conexion) == []
    verificar_stock_igual_a_movimientos(motor_demo)
    assert (
        escalar(
            motor_demo,
            "SELECT count(*) FROM ventas WHERE fecha > :a",
            a=ahora + timedelta(minutes=1),
        )
        == 0
    )


def test_ahora_no_puede_ser_futuro(motor_demo):
    futuro = datetime.now(UTC) + timedelta(days=1)
    with pytest.raises(ValueError, match="posterior"):
        demo.sembrar(motor_demo, PASS_ADMIN, PASS_VENDEDOR, sufijo="_test", ahora=futuro)


# ---------- Sin webhook (CRÍTICO) y venta en vivo: siempre al final ----------


class _AbridorFalso:
    """Sustituye al abridor HTTP de `alertas`: anota cada intento de envío y lo hace fallar."""

    def __init__(self) -> None:
        self.llamadas: list[str] = []

    def open(self, solicitud, timeout=None):
        self.llamadas.append(solicitud.full_url)
        raise URLError("sin red en las pruebas")


def test_preparar_la_demostracion_no_manda_webhook_y_una_venta_en_vivo_si(motor_demo, monkeypatch):
    """Con `N8N_WEBHOOK_URL` configurada y el envío REAL activo, sembrar no hace ninguna llamada.

    Luego, como control, la venta de 1 unidad de la prenda de la demostración dispara la alerta y
    el intento de envío: así se sabe que la trampa funciona y que la demostración en vivo sirve.
    """
    abridor = _AbridorFalso()
    monkeypatch.setenv("N8N_WEBHOOK_URL", "http://n8n.prueba.invalid/webhook/percha-stock-bajo")
    monkeypatch.setenv("N8N_WEBHOOK_SECRETO", "secreto-de-prueba")
    get_settings.cache_clear()
    monkeypatch.setattr(alertas, "publicar", PUBLICAR_REAL)
    monkeypatch.setattr(alertas, "configuracion", CONFIGURACION_REAL)
    monkeypatch.setattr(alertas, "_ABRIDOR", abridor)
    try:
        assert alertas.configuracion().url, "la prueba debe tener un webhook configurado"
        antes = len(alertas._futuros)

        resumen = demo.sembrar(motor_demo, PASS_ADMIN, PASS_VENDEDOR, sufijo="_test")
        alertas.esperar_envios()

        assert resumen.conteos["alertas_stock"] >= 3  # hubo alertas que habrían salido
        assert abridor.llamadas == [], "preparar la demostración mandó un webhook"
        assert len(alertas._futuros) == antes, "se encoló un envío"
        assert alertas.publicar is PUBLICAR_REAL and callable(alertas._encolar)  # se restituyó
        estados = {f[0] for f in consulta(motor_demo, "SELECT estado_envio FROM alertas_stock")}
        assert estados == {"fallida"}

        # Control: una venta en vivo de 1 unidad de la prenda de la demostración SÍ intenta enviar.
        with Session(motor_demo, expire_on_commit=False) as sesion:
            vendedor = sesion.scalars(
                select(Usuario).where(Usuario.email == demo.EMAIL_VENDEDOR)
            ).one()
            variante_id = escalar(
                motor_demo, "SELECT id FROM variantes WHERE sku = :s", s=demo.SKU_DEMO
            )
            venta = ventas.registrar_venta(
                sesion,
                vendedor,
                VentaCrear.model_validate(
                    {"articulos": [{"variante_id": variante_id, "cantidad": 1}]}
                ),
            )
        alertas.esperar_envios()

        assert venta.id
        assert len(abridor.llamadas) == 1
        alerta = consulta(
            motor_demo,
            "SELECT estado_envio, stock_al_emitir, stock_minimo FROM alertas_stock "
            "WHERE variante_id = :v AND repuesta_en IS NULL",
            v=variante_id,
        )
        assert alerta == [("fallida", 5, 5)]  # el envío falló (sin red): se dice la verdad
    finally:
        get_settings.cache_clear()
