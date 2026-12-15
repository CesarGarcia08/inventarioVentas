"""Errores del asistente. El mensaje es para el usuario: nunca lleva detalles internos."""


class ErrorAsistente(Exception):
    """Base. `mensaje` sale tal cual en la respuesta de la API."""

    mensaje = "El asistente no está disponible."


class AsistenteNoDisponible(ErrorAsistente):
    """Ollama apagado, modelo ausente, MCP sin configurar o caído."""

    def __init__(self, mensaje: str = "El asistente de IA no está disponible en este momento."):
        super().__init__(mensaje)
        self.mensaje = mensaje


class AsistenteOcupado(AsistenteNoDisponible):
    """Ya hay una pregunta en curso (un solo uso simultáneo por la memoria del equipo)."""

    def __init__(self):
        super().__init__(
            "El asistente está atendiendo otra consulta. Intenta de nuevo en unos segundos."
        )


class AsistenteTiempoAgotado(ErrorAsistente):
    """La pregunta superó el tiempo máximo."""

    def __init__(self):
        mensaje = "El asistente tardó demasiado en responder. Intenta con una pregunta más corta."
        super().__init__(mensaje)
        self.mensaje = mensaje
