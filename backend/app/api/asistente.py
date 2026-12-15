"""Ruta del asistente de IA (api.md, sección 11). Solo el administrador (RN-02, RN-26)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app import reloj
from app.agent.agente import Agente, get_agente
from app.agent.errores import AsistenteTiempoAgotado, ErrorAsistente
from app.dependencias import requiere_rol_sin_sesion
from app.errores import ErrorApi
from app.models import Rol, Usuario
from app.schemas.asistente import ConsultaEntrada, ConsultaSalida

router = APIRouter(prefix="/asistente", tags=["asistente"])

# Esta ruta espera al modelo hasta varios minutos: el rol se comprueba con una sesión de base de
# datos corta que se cierra antes de llamar al agente (no se retiene una conexión mientras tanto).
Administrador = Annotated[Usuario, Depends(requiere_rol_sin_sesion(Rol.ADMINISTRADOR))]


@router.post("/consultas", response_model=ConsultaSalida)
async def consultar(
    cuerpo: ConsultaEntrada, _: Administrador, agente: Annotated[Agente, Depends(get_agente)]
) -> ConsultaSalida:
    try:
        resultado = await agente.consultar(cuerpo.pregunta, reloj.hoy())
    except AsistenteTiempoAgotado as error:
        raise ErrorApi(504, "ASISTENTE_TIEMPO_AGOTADO", error.mensaje) from None
    except ErrorAsistente as error:
        raise ErrorApi(503, "ASISTENTE_NO_DISPONIBLE", error.mensaje) from None
    return ConsultaSalida(
        respuesta=resultado.respuesta, herramientas_usadas=resultado.herramientas_usadas
    )
