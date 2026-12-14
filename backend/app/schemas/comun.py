"""Piezas compartidas por los esquemas de entrada."""


def sin_caracter_nulo(valor: str) -> str:
    """PostgreSQL no acepta el carácter nulo en textos: se rechaza con 422 en vez de fallar."""
    if "\x00" in valor:
        raise ValueError("El texto contiene un carácter no permitido.")
    return valor
