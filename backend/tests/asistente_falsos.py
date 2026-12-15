"""Modelo y MCP falsos con guion para probar el agente sin Ollama (la CI no lo tiene)."""

import asyncio
from contextlib import asynccontextmanager
from typing import Any

from app.agent.mcp_cliente import ResultadoMcp


def llamar(nombre: str, **argumentos: Any) -> dict:
    """Mensaje del modelo que pide una herramienta."""
    return {"role": "assistant", "content": "", "tool_calls": [
        {"function": {"name": nombre, "arguments": argumentos}}
    ]}  # fmt: skip


def decir(texto: str) -> dict:
    return {"role": "assistant", "content": texto}


class ModeloConGuion:
    """Responde con los mensajes del guion, en orden; el último se repite (bucle infinito)."""

    def __init__(self, *guion: dict, demora: float = 0.0):
        self.guion = list(guion)
        self.demora = demora
        self.llamadas: list[dict] = []

    async def chat(self, mensajes, herramientas, timeout):
        self.llamadas.append(
            {"mensajes": [dict(m) for m in mensajes], "herramientas": herramientas}
        )
        if self.demora:
            await asyncio.sleep(self.demora)
        indice = min(len(self.llamadas) - 1, len(self.guion) - 1)
        return self.guion[indice]


class McpFalso:
    def __init__(self, resultados: dict[str, Any] | None = None, error: str | None = None):
        self.resultados = resultados or {}
        self.error = error
        self.ejecutadas: list[tuple[str, dict]] = []
        self.abierto = False
        self.cerrado = False

    async def llamar(self, nombre, argumentos, timeout):
        self.ejecutadas.append((nombre, argumentos))
        if self.error:
            return ResultadoMcp(datos=self.error, es_error=True)
        return ResultadoMcp(datos=self.resultados.get(nombre, {"items": []}), es_error=False)

    def fabrica(self):
        @asynccontextmanager
        async def abrir():
            self.abierto = True
            try:
                yield self
            finally:
                self.cerrado = True

        return abrir
