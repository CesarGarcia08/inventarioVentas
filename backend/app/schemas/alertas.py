"""Esquemas de salida de las alertas de stock (api.md, sección 10)."""

from pydantic import BaseModel, ConfigDict

from app.schemas.comun import FechaHoraSalida


class AlertaSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    variante_id: int
    sku: str
    producto: str
    talla: str
    color: str
    stock_al_emitir: int
    stock_minimo: int
    emitida_en: FechaHoraSalida
    estado_envio: str
    error_envio: str | None
    repuesta_en: FechaHoraSalida | None


def salida_alerta(alerta) -> AlertaSalida:
    variante = alerta.variante
    return AlertaSalida(
        id=alerta.id,
        variante_id=variante.id,
        sku=variante.sku,
        producto=variante.producto.nombre,
        talla=variante.talla,
        color=variante.color,
        stock_al_emitir=alerta.stock_al_emitir,
        stock_minimo=alerta.stock_minimo,
        emitida_en=alerta.emitida_en,
        estado_envio=alerta.estado_envio,
        error_envio=alerta.error_envio,
        repuesta_en=alerta.repuesta_en,
    )
