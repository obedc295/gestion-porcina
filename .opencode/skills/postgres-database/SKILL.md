---
name: postgres-database
description: Use when designing or changing PostgreSQL schema, SQLAlchemy 2 models, Alembic migrations, indexes, constraints, or inventory and cost persistence for Gestión Porcina. Covers NUMERIC precision, UUID keys, snapshots, transactions, and non-destructive history.
---

# postgres-database

## Nombre y descripción

Diseño y evolución de la base de datos PostgreSQL del sistema de gestión porcina: modelos SQLAlchemy 2, migraciones Alembic, restricciones, índices, integridad de inventario y persistencia de costos.

## Cuándo debe utilizarse

- Al crear o modificar tablas, columnas, relaciones, índices o restricciones.
- Al escribir o revisar modelos SQLAlchemy 2 y migraciones Alembic.
- Al persistir movimientos de inventario, costos, snapshots de recetas o historial de animales.
- Al optimizar consultas, paginación o filtros por fecha, animal, etapa, estado o inventario.
- Al revisar que no se alteren registros históricos ni se dupliquen movimientos.

No usar esta skill para decidir reglas de negocio nuevas; para eso usar `farm-business-rules` y consultar `docs/06-BUSINESS-RULES.md`.

## Procedimiento de trabajo

1. Leer `AGENTS.md`, `docs/03-DATABASE.md`, `docs/06-BUSINESS-RULES.md`, `docs/04-BACKEND.md` y `docs/DECISIONS.md`.
2. Identificar decisiones pendientes que afecten el esquema (por ejemplo D-001, D-006, D-007). No inventar convenciones ni resolverlas en silencio.
3. Revisar los modelos y migraciones existentes antes de editar; conservar cambios previos.
4. Modelar con SQLAlchemy 2 tipado: PK `UUID`, `NUMERIC` para cantidades/dinero, `DATE` para fechas de negocio y `TIMESTAMPTZ` para timestamps técnicos.
5. Crear una migración Alembic explícita por cambio de esquema. No usar `create_all()` como mecanismo de producción.
6. Añadir FK, `CHECK`, índices y restricciones únicas necesarias, incluidas las de idempotencia cuando exista `idempotency_key`.
7. Asegurar que las escrituras de inventario y su documento origen ocurran en una sola transacción a nivel de servicio.
8. Ejecutar la migración desde una base vacía y las pruebas de persistencia/integración.
9. Informar archivos, migraciones, comandos y resultados.

## Buenas prácticas

- Normalizar cantidades a kg y costos a HNL por kg; guardar cantidad/unidad original para auditoría cuando aporte valor.
- Usar `Decimal`/`NUMERIC`; definir precisión uniforme y evitar `FLOAT`/`REAL` para dinero.
- Guardar snapshots inmutables en fabricaciones, consumos y asignaciones de gastos.
- Usar soft delete solo para catálogos; movimientos históricos se anulan o revierten, nunca se borran físicamente.
- Registrar `created_by`, `created_at` y `updated_at` donde corresponda.
- Indexar claves foráneas, fechas de negocio, estados y campos de búsqueda frecuentes.
- Preferir consultas ORM/parametrizadas; nunca concatenar SQL con entrada del usuario.
- Mantener PostgreSQL en red privada; no publicar el puerto fuera de localhost en desarrollo ni en producción.
- Documentar en `docs/DECISIONS.md` cualquier política nueva que afecte costos, inventario o historial.

## Errores que debe evitar

- Usar `float` para dinero o cantidades donde la precisión importa.
- Usar `create_all()` en producción o saltarse Alembic.
- Borrar físicamente movimientos financieros, de inventario, fabricación o consumo.
- Recalcular o sobrescribir snapshots históricos con precios o fórmulas actuales.
- Permitir stock negativo o cantidades negativas sin validación explícita.
- Inventar factores de conversión, políticas de valoración o convenciones de etapas.
- Permitir doble registro por reintentos del navegador (falta de idempotencia).
- Crear columnas sin índices en FK o en campos de filtrado frecuente.
- Exponer PostgreSQL directamente a internet.
- Cambiar el esquema sin migración reproducible y sin probarla desde cero.

## Comprobaciones y pruebas obligatorias

- `alembic upgrade head` desde una base de datos vacía.
- Pruebas de integración de compras, fabricación, consumo y anulación que verifiquen movimientos y stock.
- Prueba explícita de que el stock negativo es rechazado.
- Prueba de que un reintento con la misma clave de idempotencia no duplica movimientos.
- Prueba de que los snapshots no cambian al modificar precios o recetas.
- Verificación de restricciones `CHECK`, FK y `UNIQUE` en la migración.
- Revisión de índices para FK, fechas y búsquedas frecuentes.
- `ruff check` y la suite de pruebas backend relevante.

## Referencias

- `AGENTS.md` — reglas obligatorias y calidad.
- `docs/03-DATABASE.md` — tablas, convenciones e integridad.
- `docs/06-BUSINESS-RULES.md` — fórmulas, unidades y costos.
- `docs/04-BACKEND.md` — capas, transacciones y reglas de servicio.
- `docs/09-TESTING.md` — pruebas de migración e integración.
- `docs/DECISIONS.md` — decisiones pendientes y propuestas.
