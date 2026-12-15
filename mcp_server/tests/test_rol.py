"""RN-25 y ADR-03: el rol de solo lectura lo hace cumplir la base de datos (CA-M8-01, CA-M8-02)."""

import pytest
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.exc import DBAPIError

from percha_mcp.servidor import ErrorRol, crear_motor, verificar_rol
from tests.conftest import CLAVE_PRUEBAS, ROL_PRUEBAS, SCRIPT_ROL, _sql_del_rol

LEIBLES = (
    "categorias",
    "productos",
    "variantes",
    "ventas",
    "detalle_venta",
    "devoluciones",
    "detalle_devolucion",
)
PERMISO_DENEGADO = "42501"


def sqlstate(error: DBAPIError) -> str | None:
    return getattr(error.orig, "sqlstate", None)


def test_el_script_no_trae_contrasena_ni_concede_todas_las_tablas():
    sql = SCRIPT_ROL.read_text(encoding="utf-8").upper()
    sin_comentarios = "\n".join(
        linea for linea in sql.splitlines() if not linea.strip().startswith("--")
    )
    assert "PASSWORD" not in sin_comentarios
    # Revocar "ALL TABLES" es seguro; conceder, no.
    for sentencia in sin_comentarios.split(";"):
        if "GRANT" in sentencia and "REVOKE" not in sentencia:
            assert "ALL TABLES" not in sentencia and "ALL SEQUENCES" not in sentencia
    assert "GRANT SELECT ON TABLE" in sin_comentarios
    concedidas = sin_comentarios.split("GRANT SELECT ON TABLE")[1].split(" TO ")[0]
    assert "USUARIOS" not in concedidas


@pytest.mark.parametrize(
    "sentencia",
    [
        "INSERT INTO categorias (nombre) VALUES ('Hackeada')",
        "UPDATE variantes SET stock = 999",
        "UPDATE productos SET precio_costo = 0.01",
        "DELETE FROM ventas",
        "TRUNCATE ventas CASCADE",
        "DROP TABLE variantes CASCADE",
        "DROP TABLE usuarios",
        "ALTER TABLE productos ADD COLUMN x int",
        "CREATE TABLE intruso (id int)",
        "CREATE ROLE otro",
    ],
)
def test_ca_m8_01_la_base_rechaza_cualquier_escritura(motor_lector, motor_admin, sentencia):
    # Se apaga el modo de solo lectura de la sesión (segunda capa): así lo que rechaza es la
    # base por permisos (42501), no la transacción de solo lectura (25006).
    with (
        pytest.raises(DBAPIError) as error,
        motor_lector.connect().execution_options(isolation_level="AUTOCOMMIT") as conexion,
    ):
        conexion.exec_driver_sql("SET default_transaction_read_only = off")
        conexion.execute(text(sentencia))
    assert sqlstate(error.value) == PERMISO_DENEGADO
    with motor_admin.connect() as conexion:  # nada cambió
        assert conexion.scalar(text("SELECT count(*) FROM categorias WHERE nombre='Hackeada'")) == 0


def test_ca_m8_02_no_puede_leer_usuarios(motor_lector):
    with pytest.raises(DBAPIError) as error, motor_lector.connect() as conexion:
        conexion.execute(text("SELECT * FROM usuarios"))
    assert sqlstate(error.value) == PERMISO_DENEGADO
    assert "usuarios" in str(error.value.orig)


@pytest.mark.parametrize("columna", ["email", "password_hash", "id", "rol", "count(*)"])
def test_ca_m8_02_ni_una_columna_de_usuarios(motor_lector, columna):
    with pytest.raises(DBAPIError) as error, motor_lector.connect() as conexion:
        conexion.execute(text(f"SELECT {columna} FROM usuarios"))
    assert sqlstate(error.value) == PERMISO_DENEGADO


def test_solo_puede_leer_las_siete_tablas_previstas(motor_lector, motor_admin):
    with motor_admin.connect() as conexion:
        todas = conexion.scalars(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        ).all()
    assert set(LEIBLES) <= set(todas) and "usuarios" in todas
    for tabla in todas:
        with motor_lector.connect() as conexion:
            if tabla in LEIBLES:
                conexion.execute(text(f'SELECT * FROM "{tabla}" LIMIT 1'))
            else:
                with pytest.raises(DBAPIError) as error:
                    conexion.execute(text(f'SELECT * FROM "{tabla}" LIMIT 1'))
                assert sqlstate(error.value) == PERMISO_DENEGADO, tabla


def test_el_rol_no_tiene_atributos_de_administracion(motor_admin, motor_lector):
    with motor_admin.connect() as conexion:
        fila = conexion.execute(
            text(
                "SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls, "
                "rolcanlogin FROM pg_roles WHERE rolname = :n"
            ),
            {"n": ROL_PRUEBAS},
        ).one()
    assert tuple(fila) == (False, False, False, False, False, True)


def test_el_script_es_idempotente(motor_admin, motor_lector):
    with motor_admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conexion:
        conexion.exec_driver_sql(_sql_del_rol())
        conexion.exec_driver_sql(_sql_del_rol())
    with motor_lector.connect() as conexion:  # la clave y los permisos siguen igual
        assert conexion.scalar(text("SELECT count(*) FROM categorias")) >= 0


def test_verificar_rol_acepta_el_rol_de_solo_lectura(motor_lector):
    verificar_rol(motor_lector)


def test_verificar_rol_rechaza_una_conexion_con_poder(motor_admin):
    with pytest.raises(ErrorRol, match="solo lectura"):
        verificar_rol(motor_admin)


def test_verificar_rol_con_la_base_apagada_no_muestra_credenciales():
    motor = create_engine(
        "postgresql+psycopg://mcp_lector:CLAVE-SECRETA@127.0.0.1:1/percha",
        connect_args={"connect_timeout": 1},
    )
    with pytest.raises(ErrorRol) as error:
        verificar_rol(motor)
    assert "CLAVE-SECRETA" not in str(error.value)


# ---------- Segunda capa: sesión de solo lectura ----------


def test_el_motor_del_mcp_abre_sesiones_de_solo_lectura(url_base_real):
    """Segunda capa (la sesión puede cambiarla): la escritura falla con 25006, no con permisos."""
    motor = crear_motor(url_base_real)
    try:
        with motor.connect() as conexion:
            assert conexion.scalar(text("SHOW default_transaction_read_only")) == "on"
            with pytest.raises(DBAPIError) as error:
                conexion.execute(text("INSERT INTO categorias (nombre) VALUES ('Segunda capa')"))
            assert sqlstate(error.value) == "25006"
    finally:
        motor.dispose()


def test_el_rol_tiene_solo_lectura_por_defecto_aunque_no_se_pida(url_lector):
    motor = create_engine(url_lector)  # sin el `options` de crear_motor
    try:
        with motor.connect() as conexion:
            assert conexion.scalar(text("SHOW default_transaction_read_only")) == "on"
    finally:
        motor.dispose()


# ---------- verificar_rol: falsos negativos (rol con un permiso de más) ----------

ROL_VERIFICACION = "mcp_verif_test"
BASE_MINIMA = (
    "GRANT USAGE ON SCHEMA public TO {rol}",
    "GRANT SELECT ON categorias TO {rol}",
)
EXTRAS = {
    "select_de_una_columna_de_usuarios": "GRANT SELECT (email) ON usuarios TO {rol}",
    "select_de_toda_la_tabla_usuarios": "GRANT SELECT ON usuarios TO {rol}",
    "insert_por_columna": "GRANT INSERT (nombre) ON categorias TO {rol}",
    "update_por_columna": "GRANT UPDATE (nombre) ON categorias TO {rol}",
    "update_de_tabla": "GRANT UPDATE ON categorias TO {rol}",
    "create_en_public": "GRANT CREATE ON SCHEMA public TO {rol}",
    "usage_de_secuencias": "GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {rol}",
    "update_de_secuencias": "GRANT UPDATE ON ALL SEQUENCES IN SCHEMA public TO {rol}",
    "pg_read_all_data": "GRANT pg_read_all_data TO {rol}",
    "pg_write_all_data": "GRANT pg_write_all_data TO {rol}",
    "createrole": "ALTER ROLE {rol} CREATEROLE",
}


@pytest.fixture
def rol_de_verificacion(motor_admin, url_lector):
    """Crea un rol con solo lo mínimo y devuelve funciones para darle más y conectarse."""

    def admin(*sentencias):
        with motor_admin.connect().execution_options(isolation_level="AUTOCOMMIT") as c:
            for sentencia in sentencias:
                c.exec_driver_sql(sentencia.format(rol=ROL_VERIFICACION))

    admin(f"DROP ROLE IF EXISTS {ROL_VERIFICACION}")  # por si una corrida anterior se interrumpió
    admin(f"CREATE ROLE {{rol}} LOGIN PASSWORD '{CLAVE_PRUEBAS}'")
    admin(f"GRANT CONNECT ON DATABASE {motor_admin.url.database} TO {{rol}}")
    admin(*BASE_MINIMA)
    url = make_url(url_lector).set(username=ROL_VERIFICACION)
    motor = create_engine(url.render_as_string(hide_password=False))
    yield admin, motor
    motor.dispose()
    admin("DROP OWNED BY {rol}", "DROP ROLE {rol}")


def test_verificar_rol_acepta_el_minimo(rol_de_verificacion):
    _, motor = rol_de_verificacion
    verificar_rol(motor)


@pytest.mark.parametrize("extra", list(EXTRAS))
def test_verificar_rol_rechaza_cualquier_permiso_de_mas(rol_de_verificacion, extra):
    admin, motor = rol_de_verificacion
    admin(EXTRAS[extra])
    with pytest.raises(ErrorRol, match="solo lectura"):
        verificar_rol(motor)


# ---------- El script limpia lo que un rol existente ya tenía ----------


def test_el_script_quita_membresias_y_privilegios_previos(motor_admin, motor_lector):
    sucios = (
        f"GRANT pg_read_all_data TO {ROL_PRUEBAS}",
        f"GRANT INSERT, UPDATE ON categorias TO {ROL_PRUEBAS}",
        f"GRANT SELECT ON usuarios TO {ROL_PRUEBAS}",
        f"GRANT SELECT (email) ON usuarios TO {ROL_PRUEBAS}",
        f"GRANT CREATE ON SCHEMA public TO {ROL_PRUEBAS}",
        f"GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {ROL_PRUEBAS}",
    )
    with motor_admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conexion:
        for sentencia in sucios:
            conexion.exec_driver_sql(sentencia)
        conexion.exec_driver_sql(_sql_del_rol())
        membresias = conexion.scalar(
            text(
                "SELECT count(*) FROM pg_auth_members m JOIN pg_roles h ON h.oid = m.member "
                "WHERE h.rolname = :n"
            ),
            {"n": ROL_PRUEBAS},
        )
    assert membresias == 0
    verificar_rol(motor_lector)
    with pytest.raises(DBAPIError) as error, motor_lector.connect() as conexion:
        conexion.execute(text("SELECT email FROM usuarios"))
    assert sqlstate(error.value) == PERMISO_DENEGADO
