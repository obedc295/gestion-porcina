---
name: fastapi-backend
description: Use when implementing or modifying FastAPI routers, Pydantic 2 schemas, service-layer business logic, authentication, transactional inventory operations, or backend error handling for Gestión Porcina.
---

# fastapi-backend

## Nombre y descripción

Implementación del backend FastAPI del sistema de gestión porcina: endpoints REST, contratos Pydantic 2, servicios de dominio, transacciones, autenticación y manejo uniforme de errores.

## Cuándo debe utilizarse

- Al crear o modificar endpoints bajo `/api/v1`.
- Al implementar o ajustar schemas Pydantic 2 de entrada/salida.
- Al escribir servicios de compras, fabricación, alimentación, gastos, inventario o reportes.
- Al tocar autenticación, autorización, sesiones, refresh tokens o cambio de contraseña.
- Al implementar idempotencia, transacciones, validaciones de servidor o errores uniformes.
- Al añadir health checks, logging o configuración del backend.

No usar esta skill para definir reglas de negocio; usar `farm-business-rules` y la documentación como fuente de verdad.

## Procedimiento de trabajo

1. Leer `AGENTS.md`, `docs/02-ARCHITECTURE.md`, `docs/04-BACKEND.md`, `docs/06-BUSINESS-RULES.md`, `docs/09-TESTING.md` y `docs/DECISIONS.md`.
2. Confirmar la fase activa en `docs/10-IMPLEMENTATION-PLAN.md`; implementar solo su alcance.
3. Inspeccionar routers, schemas, servicios, modelos y pruebas existentes.
4. Definir el contrato con schemas Pydantic 2 y validaciones de servidor.
5. Implementar la regla y la transacción en la capa de servicio, no en el router.
6. El router solo debe manejar HTTP, dependencias, autorización y códigos de respuesta.
7. Asegurar idempotencia en operaciones que puedan reintentarse.
8. Devolver errores con el formato `{ "error": { "code", "message", "details" } }` y sin stack traces.
9. Ejecutar pruebas, `ruff` y type-check si está configurado.
10. Informar archivos, comandos, resultados y pendientes.

## Buenas prácticas

- Validar todos los datos en el servidor; la validación del frontend es complementaria.
- Usar `Decimal` para dinero y cantidades sensibles; nunca `float` en cálculos monetarios.
- Mantener los servicios responsables de abrir y confirmar transacciones.
- Guardar snapshots de receta, precios, etapas y criterios de distribución usados.
- Proteger cada endpoint privado y no confiar en roles o permisos enviados por el cliente.
- Usar hash Argon2id o bcrypt; no devolver hashes ni tokens en las respuestas.
- Configurar CORS por lista blanca, rate limit en login y secretos por entorno.
- Escribir logs estructurados sin contraseñas, tokens ni secretos.
- Mantener paginación y filtros consistentes: `page`, `page_size`, `total`, `items`, `from_date`, `to_date`.
- Guardar timestamps en UTC y presentar fechas en `America/Tegucigalpa`.
- Preferir SQLAlchemy/consultas parametrizadas; no construir SQL con entrada del usuario.
- Mantener el backend desplegable con Docker Compose y configuración por variables de entorno.

## Errores que debe evitar

- Colocar cálculos de costos o reglas de inventario en routers.
- Usar `float` para costos, precios, cantidades o asignaciones.
- Exponer stack traces, secretos o detalles internos al cliente.
- Guardar tokens en `localStorage` o incluir credenciales iniciales fijas en el código.
- Borrar físicamente movimientos o registros históricos en lugar de anular/revertir.
- Permitir inventario negativo silenciosamente o inventario sin validación.
- Duplicar compras, gastos, fabricaciones o consumos por reintentos.
- Sumar dos veces el costo de ingredientes y el costo de concentrado consumido.
- Introducir dependencias sin explicar su propósito.
- Omitir autorización en endpoints privados.

## Comprobaciones y pruebas obligatorias

- Pruebas unitarias de cálculos y validaciones de servicios.
- Pruebas de integración de login, refresh, logout y rutas protegidas.
- Pruebas transaccionales de compra, fabricación, consumo y anulación con verificación de stock.
- Prueba de bloqueo por stock insuficiente.
- Prueba de idempotencia ante reintentos.
- Prueba de formato uniforme de errores y códigos HTTP.
- Verificación de que no se devuelven hashes, tokens ni secretos.
- `ruff format --check` y `ruff check`.
- Type-check (`mypy` u equivalente) si el proyecto lo configura.
- Verificar `/health/live` y `/health/ready` cuando se toquen.

## Referencias

- `AGENTS.md` — reglas obligatorias y seguridad.
- `docs/02-ARCHITECTURE.md` — capas y comunicación.
- `docs/04-BACKEND.md` — stack, estructura, endpoints y reglas de servicio.
- `docs/06-BUSINESS-RULES.md` — fórmulas y validaciones de negocio.
- `docs/09-TESTING.md` — pruebas requeridas.
- `docs/10-IMPLEMENTATION-PLAN.md` — fases y alcance.
- `docs/DECISIONS.md` — decisiones pendientes.
