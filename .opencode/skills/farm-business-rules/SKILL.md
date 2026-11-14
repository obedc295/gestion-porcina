---
name: farm-business-rules
description: Use when implementing or validating feeding stage calculations, lb/kg conversions, recipe weights, purchase and inventory costing, production batch costs, feed consumption, per-animal costs, or expense allocations for Gestión Porcina. Requires independent formula verification.
---

# farm-business-rules

## Nombre y descripción

Reglas de negocio y cálculos de la granja porcina: unidades, edad y etapa, raciones, fórmulas de concentrado, costo de compras, inventario, fabricación, consumo, gastos compartidos y costo por animal.

Esta skill exige validar cada fórmula y cálculo contra `docs/06-BUSINESS-RULES.md` antes de implementarlo o aprobarlo. No se deben inventar datos ni reglas.

## Cuándo debe utilizarse

- Al implementar o modificar conversiones lb/kg.
- Al calcular edad, etapa de alimentación o ración estimada.
- Al validar el peso de una fórmula o receta versionada.
- Al calcular costos de compra, costo unitario, inventario o promedio ponderado.
- Al calcular costos de fabricación, costo por kg o costo por saco de 100 lb.
- Al registrar consumo, sobrantes, reparto por animal o costo de alimentación.
- Al distribuir gastos compartidos o calcular costo acumulado por animal.
- Al revisar reportes que puedan duplicar costos.

## Procedimiento de trabajo

1. Leer `AGENTS.md`, `docs/06-BUSINESS-RULES.md`, `docs/01-PROJECT-OVERVIEW.md`, `docs/03-DATABASE.md`, `docs/04-BACKEND.md` y `docs/DECISIONS.md`.
2. Identificar la fórmula exacta y su fuente documental. Si no está definida, detenerse, documentar el supuesto en `docs/DECISIONS.md` y pedir confirmación; no inventar.
3. Revisar decisiones pendientes relacionadas (D-001 a D-013) antes de codificar.
4. Implementar con `Decimal`, normalizando a kg y HNL/kg.
5. Conservar snapshots de entradas, precios, receta, etapa y criterio de distribución usados.
6. Escribir pruebas con valores esperados calculados de forma independiente.
7. Recalcular cada fórmula por una vía alterna (aritmética manual o cálculo explícito en la prueba) y comparar con la implementación.
8. Probar casos límite: cero, negativos, faltantes, redondeos, distintas fechas de nacimiento, producción real distinta de la teórica.
9. Verificar que no exista doble conteo entre compra, fabricación y consumo.
10. Aprobar solo si las fórmulas coinciden y las pruebas pasan.

## Fórmulas y convenciones documentadas

Usar exclusivamente las definidas en `docs/06-BUSINESS-RULES.md`:

- `1 lb = 0.45359237 kg`; `1 kg = 2.2046226218 lb`; saco de 100 lb = `45.359237 kg`.
- Consumo estimado por animal y etapa: `racion_diaria_kg_por_animal * dias_en_etapa`.
- Consumo real: `cantidad_entregada - sobrante`.
- Costo unitario de compra: `costo_total_atribuido / cantidad_kg`.
- Costo de ingredientes de fabricación: `suma(cantidad_consumida_kg * costo_unitario_inventario_kg_al_momento)`.
- Costo total de fabricación: `costo_ingredientes + costos_indirectos_asignados`.
- Costo por kg: `costo_fabricacion_total / cantidad_real_producida_kg`.
- Costo por saco de 100 lb: `costo_por_kg * 45.359237`.
- Costo de alimentación por animal: `suma(consumo_asignado_kg * costo_unitario_del_producto_en_fecha_de_consumo)`.
- Distribuciones: la suma de asignaciones debe igualar el total; el residuo de redondeo se asigna de forma determinista.

Las etapas y raciones preliminares solo pueden importarse como borrador/no validadas. No tratarlas como recomendación nutricional ni activarlas sin confirmación.

## Buenas prácticas

- Diferenciar siempre valores reales, estimados y distribuidos en la UI y reportes.
- Guardar la unidad y cantidad original junto a la normalizada cuando aporte auditoría.
- No recalcular registros históricos con precios o fórmulas actuales.
- No activar etapas ni raciones sin resolver la convención de rangos y la definición de ración.
- Marcar resultados como aproximados cuando la fecha de nacimiento es estimada.
- No asumir que todos los animales nacieron el mismo día ni que reciben la misma ración.
- Mantener las etapas configurables; no codificarlas en componentes ni servicios.
- Documentar toda política de valoración o distribución que no esté confirmada.

## Errores que debe evitar

- Inventar valores nutricionales, productivos, precios, conversiones o reglas.
- Usar `float` para dinero o cantidades sensibles.
- Corregir automáticamente una receta que no suma; solo advertir.
- Reemplazar snapshots históricos con datos actuales.
- Sumar el costo de ingredientes y además el costo del concentrado consumido (doble conteo).
- Asumir sobrante cero sin confirmación del usuario.
- Asumir reparto igualitario sin confirmación.
- Convertir etapas preliminares en recomendaciones validadas.
- Calcular etapa cuando falta fecha de nacimiento.
- Redondear de forma que la suma de asignaciones no coincida con el total.
- Implementar una fórmula sin prueba de validación independiente.

## Comprobaciones y pruebas obligatorias

Toda implementación de cálculo debe incluir pruebas que cubran, según aplique:

- Conversión lb↔kg con el factor exacto.
- Costo por saco de 100 lb con decimales.
- Consumo esperado por animal y por grupo con distintas edades y etapas.
- Advertencia cuando el peso de la receta no coincide con el objetivo.
- Costo de fabricación congelado históricamente y calculado con costo vigente al momento.
- Consumo que descuenta stock y reconoce costo una sola vez.
- Anulación que revierte movimientos sin borrar el original.
- Reparto de consumo y gastos con residuo de redondeo determinista.
- Costo promedio ponderado y política de valoración usada.
- Costo por animal sin doble conteo.
- Casos límite y datos faltantes o inválidos.

Comprobaciones adicionales:

- Recalcular manualmente los valores esperados de cada prueba.
- Conciliar totales de reportes contra movimientos fuente.
- Ejecutar `pytest` con las pruebas de cálculo y ejecutar `ruff`.
- No aprobar ni hacer commit si alguna validación de fórmula falla.

## Referencias

- `AGENTS.md` — reglas obligatorias, unidades y snapshots.
- `docs/06-BUSINESS-RULES.md` — fuente de verdad de fórmulas y criterios.
- `docs/01-PROJECT-OVERVIEW.md` — alcance y entidades.
- `docs/03-DATABASE.md` — integridad de inventario y costos.
- `docs/04-BACKEND.md` — reglas de servicio de compras, fabricación y alimentación.
- `docs/09-TESTING.md` — pruebas de cálculos obligatorias.
- `docs/DECISIONS.md` — decisiones pendientes y propuestas.
