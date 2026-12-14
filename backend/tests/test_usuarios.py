"""Tabla usuarios y alta de usuarios (CA-M1-02, CA-M1-07 y el comando)."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import crear_usuario as comando
from app.models import Usuario
from app.services.usuarios import crear_usuario


def test_ca_m1_07_la_base_rechaza_correo_repetido_con_otras_mayusculas(motor, nuevo_usuario):
    nuevo_usuario(email="ana@x.com")

    # Se inserta directo en la base, sin pasar por el servicio.
    with pytest.raises(IntegrityError), motor.begin() as conexion:
        conexion.execute(
            text(
                "INSERT INTO usuarios (nombre, email, password_hash, rol) "
                "VALUES ('Otra', 'ANA@x.com', 'h', 'vendedor')"
            )
        )


def test_la_base_rechaza_un_rol_invalido(motor):
    with pytest.raises(IntegrityError), motor.begin() as conexion:
        conexion.execute(
            text(
                "INSERT INTO usuarios (nombre, email, password_hash, rol) "
                "VALUES ('X', 'x@x.com', 'h', 'jefe')"
            )
        )


def test_valores_por_defecto(motor, nuevo_usuario):
    nuevo_usuario()
    with Session(motor) as sesion:
        usuario = sesion.query(Usuario).one()
        assert usuario.activo is True
        assert usuario.creado_en is not None


def test_el_servicio_normaliza_el_correo_y_rechaza_repetidos(motor, nuevo_usuario):
    usuario = nuevo_usuario(email="  Ana@X.com ")
    assert usuario.email == "ana@x.com"
    with Session(motor) as sesion, pytest.raises(ValueError, match="Ya existe"):
        crear_usuario(sesion, "Otra", "ANA@x.com", "vendedor", "clave-valida-1")


@pytest.mark.parametrize(
    ("nombre", "email", "rol", "password"),
    [
        ("", "a@x.com", "vendedor", "clave-valida-1"),
        ("Ana", "sin-arroba", "vendedor", "clave-valida-1"),
        ("Ana", "a@x.com", "jefe", "clave-valida-1"),
        ("Ana", "a@x.com", "vendedor", "corta"),
        ("Ana", "a@x.com", "vendedor", "x" * 257),
    ],
)
def test_el_servicio_rechaza_datos_invalidos(motor, nombre, email, rol, password):
    with Session(motor) as sesion, pytest.raises(ValueError):
        crear_usuario(sesion, nombre, email, rol, password)


def test_comando_pide_la_contrasena_con_getpass(motor, monkeypatch, capsys):
    monkeypatch.setattr(comando, "get_engine", lambda: motor)
    respuestas = iter(["clave-por-getpass-1", "clave-por-getpass-1"])
    monkeypatch.setattr(comando.getpass, "getpass", lambda _: next(respuestas))

    codigo = comando.main(["--nombre", "Luis Gómez", "--email", "Luis@X.com", "--rol", "vendedor"])

    salida = capsys.readouterr()
    assert codigo == 0
    assert "clave-por-getpass-1" not in salida.out + salida.err
    with Session(motor) as sesion:
        usuario = sesion.query(Usuario).one()
    assert usuario.email == "luis@x.com"
    assert usuario.password_hash.startswith("$argon2")


def test_comando_con_contrasenas_distintas_no_crea_nada(motor, monkeypatch, capsys):
    monkeypatch.setattr(comando, "get_engine", lambda: motor)
    respuestas = iter(["clave-uno-123", "clave-dos-456"])
    monkeypatch.setattr(comando.getpass, "getpass", lambda _: next(respuestas))

    codigo = comando.main(["--nombre", "Luis", "--email", "l@x.com", "--rol", "vendedor"])

    assert codigo == 1
    assert "no coinciden" in capsys.readouterr().err
    with Session(motor) as sesion:
        assert sesion.query(Usuario).count() == 0
