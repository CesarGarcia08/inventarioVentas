---
name: flujo-percha
description: Flujo de trabajo por issue del proyecto Percha (rama y worktree, implementación, pruebas, revisión del advisor, PR y merge por el orquestador con condiciones definidas por César). Úsalo al empezar, avanzar o cerrar cualquier issue de CesarGarcia08/inventarioVentas.
---

# Flujo de trabajo por issue (Percha)

Fuente: `PROYECTO.md`, sección 9. Si algo no coincide, gana `PROYECTO.md`.

## Pasos

1. **Issue.** Lee objetivo, alcance, criterios de aceptación y dependencias. Lee las specs relacionadas (`specs/`).
2. **Rama y worktree.** Desde `main`: `feature/<n>-descripcion`, `fix/<n>-descripcion` o `docs/<n>-descripcion`, en su propio `git worktree`. Un PR por issue, directo a `main`.
3. **Implementar.** Actualiza la spec si cambia el comportamiento, programa, escribe pruebas y registra el trabajo en `docs/ai-log.md` con datos verdaderos. Todo queda local.
4. **Probar.** El orquestador corre él mismo la suite completa y el análisis de código (Ruff).
5. **Advisor.** Otro agente revisa en solo lectura contra el issue y las specs: MUST-FIX (bloquea), SHOULD-FIX (se corrige o se justifica), NICE-TO-HAVE.
6. **Corregir.** Si hubo MUST-FIX, se corrigen, se vuelve a probar y el advisor revisa de nuevo.
7. **Subir (solo el orquestador).** Commit, push y PR con `Closes #<n>`, el resultado real de las pruebas y el resumen del advisor. Los subagentes implementadores y el advisor nunca hacen commit, push, PR ni merge.
8. **Probar antes del merge.** CI en verde, rama al día con `main` y cambio probado en la aplicación funcionando.
9. **Merge (solo el orquestador).** César delegó el merge en el orquestador (13/12/2026), únicamente si los pasos 1 a 8 están completos: suite completa y Ruff pasan, CI en verde y el advisor sin MUST-FIX abierto. César recibe un resumen en lenguaje claro de cada PR y puede pedir cambios. Luego se vuelven a correr las pruebas en `main`.

## Commits

- Formato `tipo: descripción (#n)`; tipos `feat`, `fix`, `test`, `docs`, `chore`.
- Los commits de un agente terminan con la línea `Co-Authored-By` del modelo; los de César no.
- Nunca se suben secretos, `.env` ni bases locales.

## Terminado cuando

- Cumple los criterios de aceptación del issue y tiene pruebas; la suite completa y Ruff pasan.
- Specs y `docs/ai-log.md` están actualizados.
- El advisor no dejó ningún MUST-FIX abierto.
- La CI pasa y el cambio se probó en la aplicación.
- César recibió un resumen del cambio y puede explicarlo.

## Prohibido

- Que un subagente implementador o el advisor haga commit, push, PR o merge.
- Que el orquestador haga merge sin suite completa, CI en verde y advisor sin MUST-FIX abierto.
- Inventar aprobaciones, hechos o resultados de pruebas.
- Que un agente revise su propio código.
