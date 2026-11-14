---
name: testing-and-code-review
description: Use when writing tests, reviewing changes, or approving any task in Gestión Porcina. Requires running relevant tests, lint, type-check, and a security and business-rule review before approving changes or creating commits.
---

# testing-and-code-review

## Nombre y descripción

Pruebas y revisión de código del sistema de gestión porcina: verificar que cada cambio cumple los requisitos, respeta las reglas de negocio, es seguro y está probado antes de aprobarse o comprometerse en Git.

Esta skill exige pruebas antes de aprobar cambios.

## Cuándo debe utilizarse

- Antes de marcar una tarea o fase como terminada.
- Antes de crear cualquier commit.
- Al revisar un diff, una migración, un endpoint o un componente.
- Al escribir pruebas unitarias, de integración o de componentes.
- Al validar cálculos, transacciones, inventario, autenticación o reportes.
- Al comprobar que no se introdujeron secretos, regresiones o dependencias innecesarias.

## Procedimiento de trabajo

1. Leer `AGENTS.md`, `docs/09-TESTING.md`, la documentación de la capa afectada y `docs/10-IMPLEMENTATION-PLAN.md`.
2. Identificar el alcance real del cambio y las pruebas que le corresponden.
3. Revisar `git status` y `git diff` antes de ejecutar pruebas o commit.
4. Ejecutar primero las pruebas específicas del cambio; después la suite relevante.
5. Ejecutar lint, formato y type-check del backend y/o frontend según corresponda.
6. Revisar el diff contra la lista de verificación de abajo.
7. Si una prueba falla, corregir y repetir. No aprobar ni hacer commit con pruebas fallidas.
8. Si no es posible ejecutar una prueba, indicarlo explícitamente y no declarar la tarea terminada.
9. Crear un commit pequeño y coherente solo cuando todo pase.

## Matriz mínima de pruebas por tipo de cambio

- Cálculos de negocio: unitarias con valores esperados calculados de forma independiente.
- Inventario y transacciones: integración que verifique stock, movimientos, atomicidad y reversas.
- Idempotencia: reintento con la misma clave no duplica registros.
- Autenticación: login, refresh, logout, rutas protegidas y ausencia de tokens en respuestas.
- Migraciones: `alembic upgrade head` desde base vacía.
- Endpoints: contratos, validaciones de servidor, códigos HTTP y formato de error.
- Frontend: formularios, validaciones, unidades, estados de carga/error/vacío y rutas protegidas.
- Reportes: filtros, totales conciliables y ausencia de doble conteo.
- Snapshots: los registros históricos no cambian al modificar precios o fórmulas.

## Lista de verificación de revisión

- El cambio cumple lo solicitado y no excede el alcance de la fase.
- Las reglas de negocio provienen de `docs/06-BUSINESS-RULES.md`; no se inventaron datos.
- Las validaciones críticas están en el backend.
- Se usa `Decimal`/`NUMERIC`; no hay `float` para dinero.
- Las operaciones de inventario son transaccionales e idempotentes.
- No se permite stock negativo silenciosamente.
- Los snapshots históricos son inmutables.
- No se borran físicamente movimientos financieros, de inventario, fabricación o consumo.
- Los endpoints privados validan autorización y no confían en roles del cliente.
- No se exponen stack traces, hashes, tokens, contraseñas ni secretos.
- Los errores visibles para el usuario están en español.
- La UI es accesible y usable en móvil.
- No se añadieron dependencias sin justificación.
- No se incluyen archivos `.env`, secretos, dependencias instaladas ni temporales.
- La documentación afectada está actualizada, cuando corresponda.

## Buenas prácticas

- Probar el comportamiento, no la implementación interna.
- Incluir casos felices, límites y errores esperados.
- Usar fixtures ficticios claramente identificados; no usar datos reales del cliente como definitivos.
- Evitar mocks que reemplacen justamente la lógica que se quiere probar.
- Mantener pruebas deterministas, sin dependencia de hora, red o datos externos no controlados.
- Preferir pruebas pequeñas y legibles sobre suites frágiles.
- Revisar el diff completo, no solo el último archivo modificado.
- Hacer commits pequeños con mensajes descriptivos y sin acumular cambios no relacionados.

## Errores que debe evitar

- Aprobar cambios sin ejecutar pruebas.
- Probar solo el camino feliz o solo la validación del frontend.
- Declarar una tarea terminada cuando las pruebas no se pudieron ejecutar.
- Hacer commit con pruebas fallidas o lint/type-check en error.
- Incluir secretos, `.env`, tokens o claves privadas.
- Incluir archivos generados, dependencias instaladas o temporales.
- Revisar solo el último archivo y pasar por alto regresiones.
- Aceptar cálculos sin verificación independiente.
- Aceptar cambios de reglas de negocio que no estén documentados.
- Ignorar accesibilidad, responsive o mensajes de error.
- Ejecutar `git push`, `reset --hard` o `clean -fd` sin autorización.

## Comprobaciones y pruebas obligatorias

- Backend: `pytest` (pruebas específicas y suite relevante) y `ruff format --check` / `ruff check`.
- Backend: type-check configurado (`mypy` u equivalente).
- Frontend: `vitest`, `eslint`, `prettier --check` y `tsc --noEmit` (o los comandos reales del proyecto).
- Migraciones: ejecución desde base vacía.
- Revisión de `git status` y `git diff` antes de commit.
- Verificación final: sin pruebas fallidas, sin secretos, sin archivos no deseados.
- Si falta un comando documentado, pedirlo y proponer registrarlo en `README.md`/`AGENTS.md`.

## Referencias

- `AGENTS.md` — criterio de terminado y flujo de trabajo.
- `docs/09-TESTING.md` — estrategia y Definition of Done.
- `docs/06-BUSINESS-RULES.md` — validación de cálculos.
- `docs/02-ARCHITECTURE.md` — capas y responsabilidades.
- `docs/04-BACKEND.md` — seguridad y observabilidad.
- `docs/05-FRONTEND.md` — accesibilidad y pruebas de UI.
- `docs/10-IMPLEMENTATION-PLAN.md` — fases y reglas para OpenCode.
