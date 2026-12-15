"""El flujo exportado de n8n (CA-M7-05): JSON válido, sin credenciales y con textos como datos.

No prueba el envío del correo: eso exige n8n encendido y una cuenta SMTP (prueba manual).
"""

import json
import re
from pathlib import Path

import pytest

RUTA = Path(__file__).resolve().parents[2] / "automations" / "n8n" / "alerta-stock-bajo.json"
# Campos de la carga del webhook (api.md, sección 10).
CAMPOS_CARGA = {
    "alerta_id",
    "variante_id",
    "sku",
    "producto",
    "talla",
    "color",
    "stock",
    "stock_minimo",
    "emitida_en",
}


@pytest.fixture(scope="module")
def flujo() -> dict:
    return json.loads(RUTA.read_text(encoding="utf-8"))


def nodos(flujo, tipo):
    return [n for n in flujo["nodes"] if n["type"] == tipo]


def textos(valor):
    """Todos los textos del JSON, claves y valores."""
    if isinstance(valor, dict):
        for clave, hijo in valor.items():
            yield clave
            yield from textos(hijo)
    elif isinstance(valor, list):
        for hijo in valor:
            yield from textos(hijo)
    elif isinstance(valor, str):
        yield valor


def test_el_flujo_es_un_json_valido_con_un_webhook_y_un_correo(flujo):
    assert flujo["name"]
    assert {n["type"] for n in flujo["nodes"]} == {
        "n8n-nodes-base.webhook",
        "n8n-nodes-base.emailSend",
    }
    webhook = nodos(flujo, "n8n-nodes-base.webhook")[0]
    assert webhook["parameters"]["httpMethod"] == "POST"
    assert webhook["parameters"]["path"] == "percha-stock-bajo"
    # El secreto compartido se exige por cabecera; la credencial se crea en n8n, no en el JSON.
    assert webhook["parameters"]["authentication"] == "headerAuth"
    destino = flujo["connections"][webhook["name"]]["main"][0][0]["node"]
    assert destino == nodos(flujo, "n8n-nodes-base.emailSend")[0]["name"]


def test_el_flujo_no_trae_credenciales_ni_secretos(flujo):
    assert not any("credentials" in nodo for nodo in flujo["nodes"])
    todo = "\n".join(textos(flujo)).lower()
    for palabra in ("password", "passwd", "apikey", "api_key", "token", "secret", "bearer"):
        assert palabra not in todo, palabra
    assert "http://" not in todo and "https://" not in todo  # ni URLs de servidores reales


def test_los_correos_son_marcadores_de_posicion_reservados(flujo):
    correo = nodos(flujo, "n8n-nodes-base.emailSend")[0]["parameters"]
    for campo in ("fromEmail", "toEmail"):
        assert re.fullmatch(r"[\w.-]+@example\.(com|org|net)", correo[campo]), campo


def test_el_texto_va_en_texto_plano_y_el_asunto_no_admite_saltos_de_linea(flujo):
    correo = nodos(flujo, "n8n-nodes-base.emailSend")[0]["parameters"]
    assert correo["emailFormat"] == "text"  # sin HTML: un nombre de producto no puede inyectarlo
    assert "html" not in correo
    # El asunto quita saltos de línea de lo que viene del producto y el SKU.
    assert correo["subject"].count(".replace(/[\\r\\n]+/g, ' ')") == 2


def test_el_flujo_solo_usa_campos_que_el_backend_envia(flujo):
    correo = nodos(flujo, "n8n-nodes-base.emailSend")[0]["parameters"]
    usados = set(re.findall(r"\$json\.body\.(\w+)", correo["subject"] + correo["text"]))
    assert usados <= CAMPOS_CARGA
    assert {"producto", "sku", "stock", "stock_minimo"} <= usados


def test_el_flujo_se_exporta_inactivo(flujo):
    assert flujo["active"] is False  # César lo activa en n8n después de elegir la credencial SMTP


def test_el_flujo_no_contiene_el_valor_de_ningun_secreto(flujo):
    # La autenticación por cabecera no guarda ni el nombre ni el valor en el JSON.
    assert "x-percha-secreto" not in json.dumps(flujo).lower()


def test_el_webhook_tiene_un_webhook_id_fijo_para_que_la_ruta_sea_la_documentada(flujo):
    # Sin `webhookId`, al importar por la CLI n8n registra otra ruta y el POST da 404.
    webhook = nodos(flujo, "n8n-nodes-base.webhook")[0]
    assert re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", webhook["webhookId"])


def test_el_correo_no_lleva_el_pie_de_n8n_y_usa_acentos(flujo):
    correo = nodos(flujo, "n8n-nodes-base.emailSend")[0]["parameters"]
    assert correo["options"] == {"appendAttribution": False}
    assert "Stock mínimo: " in correo["text"] and "Repón esta variante" in correo["text"]
