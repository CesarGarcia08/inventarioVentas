# Percha: inventario y ventas

Sistema web de inventario y ventas para una tienda de ropa pequeña (Percha). Proyecto final de Tópicos Especiales II (UTP, FISC).

- [Plan del proyecto](PROYECTO.md)
- [Problema y outcome](specs/outcome.md)
- [Arquitectura original](docs/arquitectura-original.jpg)

## Estado

Base ejecutable: backend con FastAPI y `GET /api/salud`, y frontend con React que muestra el estado de la API y de PostgreSQL. Aún no hay modelos, sesión ni módulos de negocio.

## Requisitos

- Python 3.12 o superior y [uv](https://docs.astral.sh/uv/)
- Node.js 24 y npm
- PostgreSQL 17 en `localhost:5432`

## Configuración

Todos los comandos son para Windows PowerShell, desde la raíz del repositorio.

```powershell
Copy-Item .env.example .env
```

Edita `.env` y pon tu usuario y clave de PostgreSQL en `DATABASE_URL`. Crea antes las bases `percha` y `percha_test` si quieres usarlas. El archivo `.env` no se sube a Git.

## Backend

```powershell
cd backend
uv sync
uv run uvicorn app.main:app --reload
```

La API queda en <http://127.0.0.1:8000> (documentación en `/docs`). Comprobar la salud:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/salud
```

Con PostgreSQL disponible responde `200` y `{"estado":"ok","base_de_datos":"disponible"}`. Si PostgreSQL no responde, devuelve `503` y `{"estado":"degradado","base_de_datos":"no_disponible"}`, sin datos de la conexión; el detalle del error queda en el registro del servidor. Si falta `DATABASE_URL`, la respuesta es `500`: hay que crear el archivo `.env`.

### Pruebas y análisis del backend

```powershell
cd backend
uv run ruff check .
uv run ruff format --check .
uv run pytest -rs
```

La prueba que necesita PostgreSQL real lee `TEST_DATABASE_URL` de la terminal o del archivo `.env`. En local, si no está definida, se omite y `-rs` lo muestra. También se puede definir solo para la terminal actual:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://usuario:clave@localhost:5432/percha_test"
uv run pytest -rs
```

En GitHub Actions (variable `CI`) esa prueba no se puede omitir: si falta la variable, falla.

## Frontend

En otra terminal, con el backend en marcha:

```powershell
cd frontend
npm install
npm run dev
```

Abre <http://localhost:5173>. Vite reenvía `/api` al backend en el puerto 8000, por eso el backend no usa CORS.

### Pruebas y análisis del frontend

```powershell
cd frontend
npm run lint
npm test
npm run build
```

## Integración continua

`.github/workflows/ci.yml` corre en cada pull request y en cada push a `main`: el backend con PostgreSQL 17 de servicio (Ruff y pytest) y el frontend (ESLint, Vitest y build).
