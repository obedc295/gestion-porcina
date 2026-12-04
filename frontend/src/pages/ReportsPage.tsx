import { useQuery } from "@tanstack/react-query"
import { Navigate, useSearchParams } from "react-router-dom"

import { REPORT_DEFS, REPORT_IDS, isReportId, type ReportId } from "../components/reports/config"
import { ReportFilters, type ReportFilterValues } from "../components/reports/ReportFilters"
import {
  AccumulatedCostReport,
  ComparisonReport,
  CostByStageReport,
  FeedingCostByAnimalReport,
} from "../components/reports/costs"
import {
  ConsumptionByAnimalReport,
  ConsumptionByStageReport,
  ConsumptionDailyReport,
  GroupConsumptionReport,
} from "../components/reports/consumption"
import { ExpensesByCategoryReport } from "../components/reports/expenses"
import { HistoryReport } from "../components/reports/history"
import { IngredientCostsReport, ProductionCostPerBagReport } from "../components/reports/production"
import { Card, Field, PageHeader, Select } from "../components/ui"
import { api } from "../lib/api"
import type {
  HistoryEntryType,
  HistoryFilters,
  ReportFilters as ReportQueryFilters,
} from "../types/report"

const HISTORY_PAGE_SIZE = 20

export function ReportsPage() {
  const [searchParams, setSearchParams] = useSearchParams()

  const reportParam = searchParams.get("r")
  const reportId: ReportId = isReportId(reportParam) ? reportParam : "consumo-diario"
  const def = REPORT_DEFS[reportId]

  const values: ReportFilterValues = {
    from_date: searchParams.get("from_date") ?? "",
    to_date: searchParams.get("to_date") ?? "",
    animal_id: searchParams.get("animal_id") ?? "",
    stage_id: searchParams.get("stage_id") ?? "",
    category_id: searchParams.get("category_id") ?? "",
    entry_type: searchParams.get("entry_type") ?? "",
  }
  const rawPage = Number(searchParams.get("page") ?? "1")
  const page = Number.isFinite(rawPage) && rawPage >= 1 ? Math.floor(rawPage) : 1

  function updateParams(patch: Record<string, string>) {
    const next = new URLSearchParams(searchParams)
    for (const [key, value] of Object.entries(patch)) {
      if (value) next.set(key, value)
      else next.delete(key)
    }
    if (!("page" in patch)) next.delete("page")
    setSearchParams(next, { replace: true })
  }

  function clearFilters() {
    setSearchParams(new URLSearchParams({ r: reportId }), { replace: true })
  }

  const reportFilters: ReportQueryFilters = {
    from_date: values.from_date || undefined,
    to_date: values.to_date || undefined,
    animal_id: values.animal_id || undefined,
    stage_id: values.stage_id || undefined,
    category_id: values.category_id || undefined,
  }
  const historyFilters: HistoryFilters = {
    ...reportFilters,
    entry_type: (values.entry_type || undefined) as HistoryEntryType | undefined,
  }

  const animalsQuery = useQuery({
    queryKey: ["animal-options"],
    queryFn: () => api.listAnimals({ page: 1, page_size: 100 }),
    enabled: def.filters.animal,
  })
  const stagesQuery = useQuery({
    queryKey: ["stage-options"],
    queryFn: () => api.listStages(),
    enabled: def.filters.stage,
  })
  const categoriesQuery = useQuery({
    queryKey: ["expense-category-options"],
    queryFn: () => api.listExpenseCategories(),
    enabled: def.filters.category,
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reportes"
        subtitle="Consumo, fabricación, costos, gastos e historial. Todos los valores provienen de registros vigentes; nada se estima."
      />

      <Card>
        <Field label="Reporte" htmlFor="report_select" hint={def.description}>
          <Select
            id="report_select"
            value={reportId}
            onChange={(event) => updateParams({ r: event.target.value })}
          >
            {REPORT_IDS.map((id) => (
              <option key={id} value={id}>
                {REPORT_DEFS[id].label}
              </option>
            ))}
          </Select>
        </Field>
      </Card>

      <ReportFilters
        value={values}
        onChange={updateParams}
        onClear={clearFilters}
        show={def.filters}
        animals={animalsQuery.data?.items.map((animal) => ({ id: animal.id, code: animal.code }))}
        stages={stagesQuery.data?.map((stage) => ({ id: stage.id, name: stage.name }))}
        categories={categoriesQuery.data?.map((category) => ({
          id: category.id,
          name: category.name,
        }))}
      />

      {renderReport(reportId, reportFilters, historyFilters, page, updateParams)}
    </div>
  )
}

function renderReport(
  reportId: ReportId,
  filters: ReportQueryFilters,
  historyFilters: HistoryFilters,
  page: number,
  updateParams: (patch: Record<string, string>) => void,
) {
  switch (reportId) {
    case "consumo-diario":
      return <ConsumptionDailyReport filters={filters} />
    case "consumo-por-cerdo":
      return <ConsumptionByAnimalReport filters={filters} />
    case "consumo-por-etapa":
      return <ConsumptionByStageReport filters={filters} />
    case "consumo-grupo":
      return <GroupConsumptionReport filters={filters} />
    case "fabricacion-saco":
      return <ProductionCostPerBagReport filters={filters} />
    case "costo-ingredientes":
      return <IngredientCostsReport filters={filters} />
    case "costo-alimentacion-cerdo":
      return <FeedingCostByAnimalReport filters={filters} />
    case "costo-por-etapa":
      return <CostByStageReport filters={filters} />
    case "costo-acumulado":
      return <AccumulatedCostReport filters={filters} />
    case "gastos-por-categoria":
      return <ExpensesByCategoryReport filters={filters} />
    case "comparacion":
      return <ComparisonReport filters={filters} />
    case "historial":
      return (
        <HistoryReport
          filters={historyFilters}
          page={page}
          pageSize={HISTORY_PAGE_SIZE}
          onPageChange={(nextPage) => updateParams({ page: String(nextPage) })}
        />
      )
  }
}

export function CostsRedirect() {
  const [searchParams] = useSearchParams()
  const params = new URLSearchParams(searchParams)
  params.set("r", "costo-acumulado")
  return <Navigate to={`/reportes?${params.toString()}`} replace />
}
