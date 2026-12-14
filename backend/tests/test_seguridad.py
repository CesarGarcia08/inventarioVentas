from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.config import get_settings
from app.seguridad import (
    TokenInvalido,
    TokenVencido,
    crear_token,
    hashear_password,
    leer_token,
    verificar_password,
)


def firmar(datos: dict, clave: str | None = None, algoritmo: str = "HS256") -> str:
    return jwt.encode(datos, clave or get_settings().jwt_secret, algorithm=algoritmo)


def datos_validos(**cambios) -> dict:
    datos = {"sub": "1", "exp": datetime.now(UTC) + timedelta(minutes=5)}
    return {**datos, **cambios}


def test_hash_argon2_y_verificacion():
    hash_ = hashear_password("clave-123")
    assert hash_.startswith("$argon2id$")
    assert "clave-123" not in hash_
    assert verificar_password("clave-123", hash_)
    assert not verificar_password("otra", hash_)


@pytest.mark.parametrize(
    "password",
    ["x" * 256, "contraseña-ñandú-€-日本語-🔑", " con espacios ", "a" * 1000],
)
def test_contrasenas_largas_y_unicode(password):
    hash_ = hashear_password(password)
    assert verificar_password(password, hash_)
    assert not verificar_password(password + "x", hash_)


def test_token_valido_devuelve_el_id():
    assert leer_token(crear_token(42)) == 42


def test_token_usa_hs256_y_vence_en_60_minutos():
    token = crear_token(1)
    assert jwt.get_unverified_header(token)["alg"] == "HS256"
    datos = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
    assert datos["exp"] - datos["iat"] == 60 * 60


def test_token_vencido():
    with pytest.raises(TokenVencido):
        leer_token(firmar(datos_validos(exp=datetime.now(UTC) - timedelta(seconds=1))))


def test_token_con_otro_secreto():
    with pytest.raises(TokenInvalido):
        leer_token(firmar(datos_validos(), clave="otro-secreto-distinto-de-32-caracteres-o-mas"))


def test_token_con_algoritmo_none():
    token = jwt.encode(datos_validos(), key=None, algorithm="none")
    with pytest.raises(TokenInvalido):
        leer_token(token)


@pytest.mark.filterwarnings("ignore:The HMAC key")
def test_token_con_otro_algoritmo_hmac():
    with pytest.raises(TokenInvalido):
        leer_token(firmar(datos_validos(), algoritmo="HS512"))


def test_token_sin_vencimiento_o_sin_sub():
    sin_exp = firmar({"sub": "1"})
    sin_sub = firmar({"exp": datetime.now(UTC) + timedelta(minutes=5)})
    for token in (sin_exp, sin_sub):
        with pytest.raises(TokenInvalido):
            leer_token(token)


def test_token_con_sub_que_no_es_numero_o_basura():
    for token in (firmar(datos_validos(sub="abc")), "esto.no.es-un-jwt", ""):
        with pytest.raises(TokenInvalido):
            leer_token(token)
