"""Categorías: alta, edición, unicidad y validación (api.md sección 5, RN-02)."""

import pytest


def test_crear_y_listar_categorias_ordenadas_por_nombre(api, admin, crear_categoria):
    crear_categoria("Pantalones")
    crear_categoria("camisas")
    crear_categoria("Abrigos")

    respuesta = api.get("/api/categorias", headers=admin)

    assert respuesta.status_code == 200
    assert [c["nombre"] for c in respuesta.json()] == ["Abrigos", "camisas", "Pantalones"]
    assert set(respuesta.json()[0]) == {"id", "nombre"}


def test_el_vendedor_puede_listar_pero_no_crear_ni_editar(api, vendedor, crear_categoria):
    categoria = crear_categoria("Jeans")

    assert api.get("/api/categorias", headers=vendedor).status_code == 200
    assert api.post("/api/categorias", json={"nombre": "X"}, headers=vendedor).status_code == 403
    assert (
        api.patch(f"/api/categorias/{categoria['id']}", json={"nombre": "X"}, headers=vendedor)
    ).status_code == 403


def test_las_categorias_exigen_sesion(api):
    assert api.get("/api/categorias").status_code == 401
    assert api.post("/api/categorias", json={"nombre": "X"}).status_code == 401


def test_el_nombre_se_guarda_sin_espacios_laterales(api, admin):
    respuesta = api.post("/api/categorias", json={"nombre": "  Jeans  "}, headers=admin)
    assert respuesta.status_code == 201
    assert respuesta.json()["nombre"] == "Jeans"


@pytest.mark.parametrize("repetido", ["Jeans", "jeans", "JEANS", "  jEaNs "])
def test_nombre_duplicado_sin_distinguir_mayusculas(api, admin, crear_categoria, repetido):
    crear_categoria("Jeans")

    respuesta = api.post("/api/categorias", json={"nombre": repetido}, headers=admin)

    assert respuesta.status_code == 409
    assert respuesta.json()["error"]["codigo"] == "NOMBRE_DUPLICADO"


def test_las_mayusculas_con_acento_o_enie_tampoco_permiten_duplicados(api, admin, crear_categoria):
    """Falla si la base se creó con el idioma `C`, que no reconoce Ñ ni acentos (ver README)."""
    crear_categoria("ÑANDÚ")

    respuesta = api.post("/api/categorias", json={"nombre": "ñandú"}, headers=admin)

    assert respuesta.status_code == 409


@pytest.mark.parametrize(
    "cuerpo",
    [
        {},
        {"nombre": None},
        {"nombre": ""},
        {"nombre": "   "},
        {"nombre": "x" * 81},
        {"nombre": "a\x00b"},
        {"nombre": 5},
        {"nombre": "Jeans", "extra": 1},
    ],
)
def test_nombre_invalido_da_422(api, admin, cuerpo):
    respuesta = api.post("/api/categorias", json=cuerpo, headers=admin)
    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["codigo"] == "VALIDACION_FALLIDA"


def test_nombre_de_80_caracteres_es_valido(api, admin):
    assert api.post("/api/categorias", json={"nombre": "x" * 80}, headers=admin).status_code == 201


def test_editar_el_nombre(api, admin, crear_categoria):
    categoria = crear_categoria("Jeans")

    respuesta = api.patch(
        f"/api/categorias/{categoria['id']}", json={"nombre": " Pantalones "}, headers=admin
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == {"id": categoria["id"], "nombre": "Pantalones"}


def test_cambiar_solo_las_mayusculas_de_la_propia_categoria_esta_permitido(
    api, admin, crear_categoria
):
    categoria = crear_categoria("jeans")
    respuesta = api.patch(
        f"/api/categorias/{categoria['id']}", json={"nombre": "Jeans"}, headers=admin
    )
    assert respuesta.status_code == 200


def test_editar_con_el_nombre_de_otra_da_409(api, admin, crear_categoria):
    crear_categoria("Jeans")
    otra = crear_categoria("Camisas")

    respuesta = api.patch(f"/api/categorias/{otra['id']}", json={"nombre": "JEANS"}, headers=admin)

    assert respuesta.status_code == 409
    assert respuesta.json()["error"]["codigo"] == "NOMBRE_DUPLICADO"


@pytest.mark.parametrize("cuerpo", [{}, {"nombre": None}, {"nombre": " "}, {"id": 5}])
def test_editar_con_cuerpo_invalido_da_422(api, admin, crear_categoria, cuerpo):
    categoria = crear_categoria("Jeans")
    respuesta = api.patch(f"/api/categorias/{categoria['id']}", json=cuerpo, headers=admin)
    assert respuesta.status_code == 422


@pytest.mark.parametrize("id_", [999, 0, -1, 2**31, 10**30])
def test_editar_una_categoria_que_no_existe_da_404_con_detalle(api, admin, id_):
    respuesta = api.patch(f"/api/categorias/{id_}", json={"nombre": "X"}, headers=admin)

    assert respuesta.status_code == 404
    error = respuesta.json()["error"]
    assert error["codigo"] == "NO_ENCONTRADO"
    assert error["detalle"] == {"recurso": "categoria", "id": id_}


def test_id_que_no_es_numero_da_422(api, admin):
    respuesta = api.patch("/api/categorias/abc", json={"nombre": "X"}, headers=admin)
    assert respuesta.status_code == 422
