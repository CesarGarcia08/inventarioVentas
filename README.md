# Percha: inventario y ventas

Sistema web de inventario y ventas para una tienda de ropa pequeña (Percha). Proyecto final de Tópicos Especiales II (UTP, FISC).

- [Plan del proyecto](PROYECTO.md)
- [Problema y outcome](specs/outcome.md)
- [Arquitectura original](docs/arquitectura-original.jpg)

## Estado

Backend con FastAPI, PostgreSQL (SQLAlchemy y Alembic), usuarios con contraseñas Argon2, sesión con JWT, roles `administrador` y `vendedor` (`POST /api/auth/login`, `GET /api/auth/yo`), catálogo de categorías, productos y variantes (`/api/categorias`, `/api/productos`, `/api/variantes`), inventario con ajustes por daño, extravío o conteo físico y la lista de movimientos (`POST /api/inventario/ajustes`, `GET /api/inventario/movimientos`, y `stock_inicial` al crear una variante), proveedores y compras que aumentan el stock de forma atómica (`/api/proveedores`, `/api/compras`), ventas con ITBMS que descuentan el stock de forma atómica y sin vender por encima del stock (`POST /api/ventas/calcular`, `/api/ventas`), promociones por temporada o por categoría que se aplican solas en la venta sin bajar del costo (`/api/promociones`, `/api/promociones/vigentes`), devoluciones totales o parciales de una venta que reingresan el stock y calculan el reembolso con los valores congelados de la venta (`/api/devoluciones`), reportes de ventas por día, más vendidos y valor del inventario solo para el administrador (`/api/reportes/ventas-por-dia`, `/mas-vendidos`, `/valor-inventario`) y `GET /api/salud`. El frontend React muestra el estado de la API y de PostgreSQL. Los demás módulos de negocio (alertas de stock, asistente de IA, etc.) llegan en los siguientes issues.

## Requisitos

- Python 3.12 o superior y [uv](https://docs.astral.sh/uv/)
- Node.js 24 y npm
- PostgreSQL 17 en `localhost:5432`

## Configuración

Todos los comandos son para Windows PowerShell, desde la raíz del repositorio.

```powershell
Copy-Item .env.example .env
```

Edita `.env` y pon tu usuario y clave de PostgreSQL en `DATABASE_URL`. Crea antes las bases `percha` y `percha_test` si quieres usarlas, con codificación UTF-8 y el idioma por defecto de la instalación (no `C`: no reconoce Ñ ni acentos al comparar mayúsculas). El archivo `.env` no se sube a Git.

`JWT_SECRET` es obligatorio (mínimo 32 caracteres, sin valor por defecto); la API no arranca sin él. Genera uno propio:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

`JWT_EXPIRA_MINUTOS` (opcional) cambia la duración de la sesión, 60 minutos por defecto. `ITBMS_PCT` (opcional) cambia la tasa de ITBMS de las ventas, 7.00 por defecto; cada venta guarda la tasa que usó.

## Backend

```powershell
cd backend
uv sync
uv run python -m alembic upgrade head
uv run python -m uvicorn app.main:app --reload
```

Se usa `python -m` porque el Control de aplicaciones de Windows puede bloquear los lanzadores `.exe` que genera `uv`. Por el mismo motivo `pyproject.toml` instala SQLAlchemy en Python puro, en todos los sistemas: puede ser algo más lenta que la compilada (no se midió) y `uv lock --upgrade` no la actualiza; hay que cambiar su URL a mano.

`alembic upgrade head` crea o actualiza las tablas en la base de `DATABASE_URL`. Repítelo después de cada cambio de modelos.

La API queda en <http://127.0.0.1:8000> (documentación en `/docs`). Comprobar la salud:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/salud
```

Con PostgreSQL disponible responde `200` y `{"estado":"ok","base_de_datos":"disponible"}`. Si PostgreSQL no responde, devuelve `503` y `{"estado":"degradado","base_de_datos":"no_disponible"}`, sin datos de la conexión; el detalle del error queda en el registro del servidor. Si falta `DATABASE_URL` o `JWT_SECRET`, la API no arranca: hay que crear el archivo `.env`.

### Primer usuario

La API de usuarios está diferida, así que el primer administrador se crea con un comando que pide la contraseña por teclado (mínimo 8 caracteres; no se muestra ni queda en el historial). No hay usuarios ni contraseñas por defecto.

```powershell
cd backend
uv run python -m app.crear_usuario --nombre "Ana Pérez" --email ana@percha.test --rol administrador
```

`--rol` es `administrador` o `vendedor`. Con ese usuario: `POST /api/auth/login` devuelve un token que se envía como `Authorization: Bearer <token>`.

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

La base de `TEST_DATABASE_URL` debe terminar en `_test`: las pruebas aplican y deshacen migraciones y borran los usuarios, y se niegan a correr contra otra base. Ahí se prueban las migraciones (subir, bajar y volver a subir, y que los modelos coincidan con ellas).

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

### Pruebas en el navegador (Playwright)

Requieren Google Chrome y el archivo `.env` (PostgreSQL en marcha). Playwright levanta el backend y Vite, o reutiliza los que ya estén corriendo.

```powershell
cd frontend
npm run e2e
npm run e2e:ver
```

`e2e` corre las pruebas en tamaño de escritorio y de celular y guarda capturas en `test-results/`; `npx playwright show-report` abre el informe. `e2e:ver` abre una ventana para verlas paso a paso. Usan la base de `DATABASE_URL`, así que por ahora solo leen datos. No corren en la integración continua.

## Integración continua

`.github/workflows/ci.yml` corre en cada pull request y en cada push a `main`: el backend con PostgreSQL 17 de servicio (Ruff, migraciones y pytest) y el frontend (ESLint, Vitest y build).
