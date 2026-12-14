# Historial de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Unreleased]

### Added

- Base del proyecto: API FastAPI con `GET /api/salud`, interfaz React y CI en GitHub Actions (issue #1).
- Specs iniciales: `architecture`, `business-rules`, `data-model`, `api` y `acceptance-criteria` en `specs/` (issue #2).
- `AGENTS.md`, roles de agentes en `.claude/agents/` y skill `flujo-percha` en `.claude/skills/` (issue #2).
- `docs/ai-log.md` y `docs/decisions.md` (issue #2).

### Changed

- Reglas decididas por César: el descuento se limita al costo (RN-19), solo se devuelven prendas en buen estado (RN-16) y el vendedor ve todas las ventas sin costos (RN-02) (issue #21).
