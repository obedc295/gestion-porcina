export type ReportId =
  | "consumo-diario"
  | "consumo-por-cerdo"
  | "consumo-por-etapa"
  | "consumo-grupo"
  | "fabricacion-saco"
  | "costo-ingredientes"
  | "costo-alimentacion-cerdo"
  | "costo-por-etapa"
  | "costo-acumulado"
  | "gastos-por-categoria"
  | "comparacion"
  | "historial"

export interface ReportFilterVisibility {
  animal: boolean
  stage: boolean
  category: boolean
  entryType: boolean
}

export interface ReportDef {
  id: ReportId
  label: string
  description: string
  filters: ReportFilterVisibility
  /** Ruta del endpoint sin format; null cuando no hay exportación CSV. */
  csvPath: string | null
}

const CONSUMPTION_FILTERS: ReportFilterVisibility = {
  animal: true,
  stage: true,
  category: false,
  entryType: false,
}

const PRODUCTION_FILTERS: ReportFilterVisibility = {
  animal: false,
  stage: false,
  category: false,
  entryType: false,
}

export const REPORT_DEFS: Record<ReportId, ReportDef> = {
  "consumo-diario": {
    id: "consumo-diario",
    label: "Consumo diario",
    description: "Entregado, sobrante y consumo real por día de alimentación.",
    filters: CONSUMPTION_FILTERS,
    csvPath: "/reports/consumption/daily",
  },
  "consumo-por-cerdo": {
    id: "consumo-por-cerdo",
    label: "Consumo por cerdo",
    description: "Consumo y costo de alimentación acumulados por cada cerdo.",
    filters: CONSUMPTION_FILTERS,
    csvPath: "/reports/consumption/by-animal",
  },
  "consumo-por-etapa": {
    id: "consumo-por-etapa",
    label: "Consumo por etapa",
    description: "Consumo y costo agrupados por etapa de alimentación.",
    filters: CONSUMPTION_FILTERS,
    csvPath: "/reports/consumption/by-stage",
  },
  "consumo-grupo": {
    id: "consumo-grupo",
    label: "Consumo del grupo",
    description: "Totales de entregado, sobrante, consumo y costo de todo el grupo.",
    filters: CONSUMPTION_FILTERS,
    csvPath: null,
  },
  "fabricacion-saco": {
    id: "fabricacion-saco",
    label: "Costo de fabricación por saco de 100 lb",
    description: "Costo por lote, por kilogramo y por saco de 100 lb (45.359237 kg).",
    filters: PRODUCTION_FILTERS,
    csvPath: "/reports/production/cost-per-bag",
  },
  "costo-ingredientes": {
    id: "costo-ingredientes",
    label: "Costo de ingredientes",
    description: "Ingredientes utilizados en fabricación, cantidad y costo del período.",
    filters: PRODUCTION_FILTERS,
    csvPath: "/reports/production/ingredient-costs",
  },
  "costo-alimentacion-cerdo": {
    id: "costo-alimentacion-cerdo",
    label: "Costo de alimentación por cerdo",
    description: "Solo el costo de alimentación consumida por cada cerdo.",
    filters: CONSUMPTION_FILTERS,
    csvPath: "/reports/feeding/cost-by-animal",
  },
  "costo-por-etapa": {
    id: "costo-por-etapa",
    label: "Costo por etapa",
    description: "Costo de alimentación agrupado por etapa.",
    filters: CONSUMPTION_FILTERS,
    csvPath: "/reports/feeding/cost-by-stage",
  },
  "costo-acumulado": {
    id: "costo-acumulado",
    label: "Costo acumulado por cerdo",
    description: "Alimentación + gastos directos + porción compartida por cerdo.",
    filters: CONSUMPTION_FILTERS,
    csvPath: "/reports/animal-costs",
  },
  "gastos-por-categoria": {
    id: "gastos-por-categoria",
    label: "Gastos por categoría y período",
    description: "Gastos vigentes agrupados por categoría y por mes.",
    filters: { animal: false, stage: false, category: true, entryType: false },
    csvPath: "/reports/expenses/by-category",
  },
  comparacion: {
    id: "comparacion",
    label: "Comparación cerdos vs grupo",
    description: "Costo de cada cerdo contra el promedio y el total del grupo.",
    filters: CONSUMPTION_FILTERS,
    csvPath: "/reports/comparison",
  },
  historial: {
    id: "historial",
    label: "Historial de alimentación, compras y gastos",
    description: "Movimientos vigentes y anulados del período, con sus montos.",
    filters: { animal: true, stage: false, category: true, entryType: true },
    csvPath: "/reports/history",
  },
}

export const REPORT_IDS = Object.keys(REPORT_DEFS) as ReportId[]

export function isReportId(value: string | null | undefined): value is ReportId {
  return value !== null && value !== undefined && value in REPORT_DEFS
}

export const HISTORY_TYPE_LABELS: Record<string, string> = {
  feeding: "Alimentación",
  purchase: "Compra",
  expense: "Gasto",
}

export const HISTORY_STATUS_LABELS: Record<string, string> = {
  posted: "Vigente",
  voided: "Anulado",
}
