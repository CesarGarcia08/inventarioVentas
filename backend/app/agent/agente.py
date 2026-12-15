"""Punto de entrada del agente: un solo uso a la vez, con su propio hilo y bucle de eventos.

El ciclo corre en un hilo aparte con su propio bucle de asyncio por dos razones: no bloquea el
bucle de la API mientras espera a Ollama, y en Windows los subprocesos (el MCP) solo funcionan con
el bucle Proactor, que uvicorn no usa si arranca con `--reload`.
"""

import asyncio
import logging
import sys
import threading
import time
from datetime import date
from functools import lru_cache

from app.agent.bucle import PRESUPUESTO_DEFECTO, Resultado, ejecutar_ciclo
from app.agent.errores import AsistenteOcupado, AsistenteTiempoAgotado
from app.agent.mcp_cliente import FabricaMcp, fabrica_real
from app.agent.ollama import ClienteOllama, ModeloChat
from app.config import get_settings

logger = logging.getLogger(__name__)

# Un solo uso simultáneo: el equipo tiene poca memoria (modelo de 4B + PostgreSQL + MCP).
_en_uso = threading.Lock()


def _bucle_nuevo() -> asyncio.AbstractEventLoop:
    if sys.platform == "win32":
        return asyncio.ProactorEventLoop()
    return asyncio.new_event_loop()


class Agente:
    def __init__(
        self,
        modelo: ModeloChat,
        fabrica_mcp: FabricaMcp,
        *,
        max_vueltas: int = 5,
        tiempo_total: float = 180,
        max_resultado: int = 2500,
        presupuesto_resultados: int = PRESUPUESTO_DEFECTO,
    ):
        self._modelo = modelo
        self._fabrica_mcp = fabrica_mcp
        self._max_vueltas = max_vueltas
        self._tiempo_total = tiempo_total
        self._max_resultado = max_resultado
        self._presupuesto = presupuesto_resultados

    async def _consultar(self, pregunta: str, hoy: date) -> Resultado:
        plazo = time.monotonic() + self._tiempo_total
        try:
            async with asyncio.timeout(self._tiempo_total):
                async with self._fabrica_mcp() as mcp:
                    return await ejecutar_ciclo(
                        pregunta,
                        hoy=hoy,
                        modelo=self._modelo,
                        mcp=mcp,
                        max_vueltas=self._max_vueltas,
                        max_resultado=self._max_resultado,
                        presupuesto_resultados=self._presupuesto,
                        plazo=plazo,
                    )
        except TimeoutError:
            raise AsistenteTiempoAgotado() from None

    def _correr(self, pregunta: str, hoy: date) -> Resultado:
        with asyncio.Runner(loop_factory=_bucle_nuevo) as ejecutor:
            return ejecutor.run(self._consultar(pregunta, hoy))

    async def consultar(self, pregunta: str, hoy: date) -> Resultado:
        """Responde una pregunta. Lanza ErrorAsistente (503/504) si no puede.

        Corre en un hilo propio y de tipo daemon (no el pool de `asyncio.to_thread`): así el
        candado se libera exactamente una vez en todos los caminos y el apagado de la API no
        espera a una pregunta en curso. Si el cliente se desconecta, el asistente sigue ocupado
        hasta que el hilo termine o se agote el tiempo máximo.
        """
        if not _en_uso.acquire(blocking=False):
            raise AsistenteOcupado()
        bucle = asyncio.get_running_loop()
        futuro: asyncio.Future[Resultado] = bucle.create_future()

        def entregar(poner) -> None:
            try:
                bucle.call_soon_threadsafe(lambda: futuro.done() or poner())
            except RuntimeError:  # el bucle ya se cerró (apagado o solicitud cancelada)
                pass

        def trabajo() -> None:
            resultado = error = None
            try:
                resultado = self._correr(pregunta, hoy)
            except BaseException as fallo:
                error = fallo
            finally:
                _en_uso.release()  # única liberación: el hilo arrancó, así que le toca a él
            if error is not None:
                entregar(lambda: futuro.set_exception(error))
            else:
                entregar(lambda: futuro.set_result(resultado))

        try:
            threading.Thread(target=trabajo, name="asistente", daemon=True).start()
        except BaseException:
            _en_uso.release()  # el hilo nunca arrancó: lo libera quien lo tomó
            raise
        return await futuro


@lru_cache
def _agente_real() -> Agente:  # pragma: no cover - cableado
    ajustes = get_settings()
    return Agente(
        ClienteOllama(ajustes.ollama_url, ajustes.ollama_modelo),
        fabrica_real(ajustes),
        max_vueltas=ajustes.asistente_max_vueltas,
        tiempo_total=ajustes.asistente_tiempo_total_s,
        max_resultado=ajustes.asistente_max_resultado,
        presupuesto_resultados=ajustes.asistente_presupuesto_resultados,
    )


def get_agente() -> Agente:
    """Dependencia de FastAPI. Las pruebas la reemplazan con `dependency_overrides`."""
    return _agente_real()
