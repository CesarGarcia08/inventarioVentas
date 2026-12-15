"""Cliente mínimo de Ollama (`POST /api/chat`, sin streaming). Sin herramientas propias de red."""

import logging
from typing import Any, Protocol

import httpx2

from app.agent.errores import AsistenteNoDisponible, AsistenteTiempoAgotado

logger = logging.getLogger(__name__)

# Contexto pequeño y modelo descargado pronto: el equipo de la demo tiene poca memoria.
NUM_CTX = 4096
_OPCIONES = {"temperature": 0, "num_ctx": NUM_CTX}
_KEEP_ALIVE = "2m"


class ModeloChat(Protocol):
    """Lo único que el ciclo necesita del modelo. Las pruebas lo reemplazan por uno con guion."""

    async def chat(
        self, mensajes: list[dict[str, Any]], herramientas: list[dict] | None, timeout: float
    ) -> dict[str, Any]:
        """Devuelve el `message` de la respuesta: `{"role", "content", "tool_calls"?}`."""
        ...


class ClienteOllama:
    def __init__(self, url: str, modelo: str):
        self._url = url.rstrip("/")
        self._modelo = modelo

    async def chat(
        self, mensajes: list[dict[str, Any]], herramientas: list[dict] | None, timeout: float
    ) -> dict[str, Any]:
        cuerpo: dict[str, Any] = {
            "model": self._modelo,
            "messages": mensajes,
            "stream": False,
            "think": False,  # modelos con razonamiento (qwen3); igual se elimina cualquier <think>
            "options": _OPCIONES,
            "keep_alive": _KEEP_ALIVE,
        }
        if herramientas:
            cuerpo["tools"] = herramientas
        try:
            async with httpx2.AsyncClient(timeout=timeout) as cliente:
                respuesta = await cliente.post(f"{self._url}/api/chat", json=cuerpo)
        except httpx2.TimeoutException:
            raise AsistenteTiempoAgotado() from None
        except (httpx2.HTTPError, OSError, ValueError) as error:
            # ValueError: URL mal escrita en OLLAMA_URL. Sin detalles hacia el usuario.
            logger.warning("No se pudo contactar a Ollama (%s)", type(error).__name__)
            raise AsistenteNoDisponible() from None
        if respuesta.status_code != 200:
            logger.warning("Ollama respondió con el estado %s", respuesta.status_code)
            if respuesta.status_code == 404:  # modelo no descargado
                raise AsistenteNoDisponible(
                    "El modelo de IA no está instalado en este equipo. "
                    "Pide ayuda a quien administra el sistema."
                )
            raise AsistenteNoDisponible()
        try:
            datos = respuesta.json()
            mensaje = datos["message"]
        except (ValueError, KeyError, TypeError):
            logger.warning("Ollama devolvió una respuesta que no se entiende")
            raise AsistenteNoDisponible() from None
        if not isinstance(mensaje, dict):
            raise AsistenteNoDisponible()
        mensaje = dict(mensaje)
        tokens = datos.get("prompt_eval_count")
        if isinstance(tokens, int) and not isinstance(tokens, bool):
            mensaje["prompt_eval_count"] = tokens  # para vigilar qué tan lleno va el contexto
        return mensaje
