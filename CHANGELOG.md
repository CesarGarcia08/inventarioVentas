# Historial de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Unreleased]

### Added

- Inventario: tabla `movimientos_inventario` (migración `0003`) con CHECK de signo, origen y motivo, servicio de inventario que es el único que cambia el stock (bloqueo `FOR UPDATE` en orden de id, varios artículos por llamada), `POST /api/inventario/ajustes`, `GET /api/inventario/movimientos` y `stock_inicial` al crear una variante (issue #5).
- Catálogo: categorías, productos y variantes con migración `0002`, rutas de `api.md` sección 5, SKU normalizado, unicidad por índices, costo oculto al vendedor, filtros y paginación (issue #4).
- Usuarios, sesión y roles: tabla `usuarios` con migración Alembic, contraseñas Argon2, JWT HS256, `POST /api/auth/login`, `GET /api/auth/yo`, dependencia de rol, formato de error global y comando `python -m app.crear_usuario` (issue #3).
- Variables `JWT_SECRET` (obligatoria, mínimo 32 caracteres) y `JWT_EXPIRA_MINUTOS` (issue #3).
- Base del proyecto: API FastAPI con `GET /api/salud`, interfaz React y CI en GitHub Actions (issue #1).
- Specs iniciales: `architecture`, `business-rules`, `data-model`, `api` y `acceptance-criteria` en `specs/` (issue #2).
- `AGENTS.md`, roles de agentes en `.claude/agents/` y skill `flujo-percha` en `.claude/skills/` (issue #2).
- `docs/ai-log.md` y `docs/decisions.md` (issue #2).

### Changed

- `specs/api.md`: se agrega el código `METODO_NO_PERMITIDO` (405) y se aclaran las reglas de login, 422 y recarga del usuario; `specs/business-rules.md` (RN-01, RN-03) menciona el comando de alta (issue #3).
- Reglas decididas por César: el descuento se limita al costo (RN-19), solo se devuelven prendas en buen estado (RN-16) y el vendedor ve todas las ventas sin costos (RN-02) (issue #21).
