"""Servidor MCP de solo lectura de Percha (RN-25).

Reutiliza `app.services.reportes`, `app.models` y `app.schemas.reportes` del backend para que los
resultados sean los mismos que los de los reportes (RN-24). El backend no es un paquete
instalable (no tiene `build-system`), así que su carpeta se agrega al final de `sys.path`; el
servidor solo importa esos tres módulos y nunca `app.database` ni `app.config`, que usan
`DATABASE_URL`.
"""

import sys
from pathlib import Path

RAIZ_BACKEND = Path(__file__).resolve().parents[2] / "backend"

if not (RAIZ_BACKEND / "app").is_dir():  # pragma: no cover
    raise ImportError(
        f"No se encontró el backend en {RAIZ_BACKEND}: el MCP reutiliza sus reportes."
    )
if str(RAIZ_BACKEND) not in sys.path:
    sys.path.append(str(RAIZ_BACKEND))
