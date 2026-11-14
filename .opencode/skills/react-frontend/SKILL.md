---
name: react-frontend
description: Use when building or changing React + TypeScript + Vite UI, shadcn/ui components, TanStack Query data flows, React Hook Form + Zod forms, or responsive Spanish-language screens for Gestión Porcina.
---

# react-frontend

## Nombre y descripción

Desarrollo del frontend React/TypeScript del sistema de gestión porcina: interfaz en español, componentes accesibles con shadcn/ui, consultas con TanStack Query, formularios con React Hook Form + Zod y diseño responsive priorizando móvil.

## Cuándo debe utilizarse

- Al crear o modificar páginas, rutas, layouts o navegación.
- Al implementar formularios, tablas, tarjetas, filtros o diálogos con shadcn/ui.
- Al integrar datos con TanStack Query y la capa HTTP centralizada.
- Al mostrar cálculos, unidades, costos, estados estimados o prorrateos.
- Al ajustar accesibilidad, responsive, estados de carga/vacío/error o mensajes en español.
- Al escribir o actualizar pruebas de componentes y formularios.

No usar esta skill para redefinir reglas de negocio ni cálculos; el backend es la fuente de verdad y las reglas están en `docs/06-BUSINESS-RULES.md`.

## Procedimiento de trabajo

1. Leer `AGENTS.md`, `docs/05-FRONTEND.md`, `docs/07-DESIGN-SYSTEM.md`, `docs/06-BUSINESS-RULES.md`, `docs/09-TESTING.md`.
2. Confirmar la fase activa en `docs/10-IMPLEMENTATION-PLAN.md`.
3. Inspeccionar componentes, hooks, servicios y estilos existentes; reutilizar antes de crear.
4. Ubicar el trabajo dentro de la feature correspondiente (`animals`, `feeding`, `ingredients`, `recipes`, `production`, `expenses`, `reports`).
5. Definir schemas Zod y tipos del formulario; mantener la validación del servidor como autoridad final.
6. Implementar la UI con componentes compartidos y shadcn/ui, en español y accesible.
7. Gestionar carga, error, vacío y éxito; confirmar acciones irreversibles.
8. Deshabilitar doble envío y cancelar consultas obsoletas.
9. Ejecutar pruebas, lint, formato y type-check del frontend.
10. Verificar manualmente en móvil y escritorio antes de cerrar.

## Buenas prácticas

- Toda la interfaz visible debe estar en español, con formato `es-HN` y moneda HNL.
- No duplicar lógica de negocio en el frontend; mostrar resultados del backend.
- Usar una única capa API centralizada y TanStack Query para cache e invalidación.
- No guardar tokens sensibles en `localStorage`.
- Etiquetas visibles en todos los inputs, navegación por teclado, contraste suficiente y targets táctiles cómodos.
- En móvil, convertir tablas a tarjetas o permitir scroll horizontal con encabezados visibles.
- Mostrar la unidad seleccionada junto al valor y la conversión secundaria cuando aplique.
- Etiquetar datos como “Estimado” o “Distribuido” según corresponda.
- Mostrar desglose o fórmula al expandir costos.
- Confirmar fabricación, consumo, ajustes y anulaciones mostrando impacto en inventario/costo.
- No mostrar números ficticios ni gráficos decorativos sin utilidad operacional.
- Reutilizar `AppShell`, `PageHeader`, `DataTable`, `EmptyState`, `ErrorState`, `LoadingState`, `ConfirmDialog`, `Money`, `QuantityInput`, `UnitSelector`, `DateRangeFilter`, `StatusBadge` y `FormField` cuando existan.

## Errores que debe evitar

- Escribir interfaz o mensajes en inglés.
- Reimplementar cálculos de costos, conversiones o reglas de etapa en el cliente como fuente de verdad.
- Asumir que todos los animales tienen la misma etapa, fecha de nacimiento o ración.
- Inferir reparto igualitario sin confirmación del usuario.
- Guardar tokens en `localStorage`.
- Ocultar errores o dejar formularios sin estado de carga/éxito.
- Permitir doble envío de operaciones de inventario.
- Usar `any` injustificado o APIs obsoletas.
- Añadir dependencias sin explicar su propósito.
- Ignorar accesibilidad o el uso en móvil.
- Inventar colores, estilos o componentes fuera del sistema de diseño.

## Comprobaciones y pruebas obligatorias

- `vitest` + React Testing Library para formularios, validaciones y flujos tocados.
- Prueba de selección de unidad lb/kg y conversión mostrada.
- Prueba de registro grupal, previsualización de reparto y sobrantes cuando aplique.
- Prueba de estados de carga, error y vacío.
- Prueba de rutas protegidas cuando se toque autenticación o navegación.
- `eslint`, `prettier --check` y `tsc --noEmit` (o los comandos reales del proyecto).
- Verificación manual responsive en móvil y escritorio.
- Verificación de etiquetas, foco de teclado y contraste básico.

## Referencias

- `AGENTS.md` — idioma, seguridad y calidad.
- `docs/05-FRONTEND.md` — stack, rutas, UX y componentes.
- `docs/07-DESIGN-SYSTEM.md` — paleta, layout y patrones de interacción.
- `docs/06-BUSINESS-RULES.md` — significado de cálculos y etiquetas.
- `docs/02-ARCHITECTURE.md` — capas y comunicación con `/api/v1`.
- `docs/09-TESTING.md` — pruebas frontend requeridas.
- `docs/10-IMPLEMENTATION-PLAN.md` — alcance por fase.
