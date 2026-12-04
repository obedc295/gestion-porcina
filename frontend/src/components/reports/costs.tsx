import { useQuery } from "@tanstack/react-query"
import { Link } from "react-router-dom"

import { api } from "../../lib/api"
import type { ReportFilters } from "../../types/report"
import { formatKg, formatMoney, formatPercent } from "../../lib/utils"
import { Card, EmptyState } from "../ui"
import { ReportFrame } from "./ReportFrame"
import { Calculator } from "lucide-react"

interface ReportProps {
  filters: ReportFilters
}

function stageLabel(stageName: string | null) {
  return stageName ?? "Sin etapa asignada"
}

export function FeedingCostByAnimalReport({ filters }: ReportProps) {
  const query = useQuery({
    queryKey: ["reports", "feeding-cost-by-animal", filters],
    queryFn: () => api.getFeedingCostByAnimalReport(filters),
  })

  return (
    <ReportFrame
      query={query}
      title="Costo de alimentación por cerdo"
      description="Solo el costo del concentrado consumido, con el costo congelado al registrar."
      csvPath="/reports/feeding/cost-by-animal"
      filters={filters}
      empty={(query.data?.items.length ?? 0) === 0}
    >
      {(report) => (
        <Card className="overflow-hidden p-0">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
              <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                <tr>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Cerdo
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Consumido
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Costo
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF1EE]">
                {report.items.map((row) => (
                  <tr key={row.animal_id} className="transition hover:bg-[#FAFBFA]">
                    <td className="px-4 py-3 font-semibold">
                      <Link
                        to={`/animales/${row.animal_id}`}
                        className="text-[#174B3A] hover:underline"
                      >
                        {row.animal_code}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-[#526157]">{formatKg(row.consumed_kg)}</td>
                    <td className="px-4 py-3 font-medium">{formatMoney(row.cost_hnl)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr className="bg-[#F1F5F2] text-[#34443A]">
                  <td className="px-4 py-3 font-semibold">
                    Total ({report.totals.animal_count} cerdos)
                  </td>
                  <td className="px-4 py-3 font-medium">{formatKg(report.totals.consumed_kg)}</td>
                  <td className="px-4 py-3 font-semibold">{formatMoney(report.totals.cost_hnl)}</td>
                </tr>
              </tfoot>
            </table>
          </div>
        </Card>
      )}
    </ReportFrame>
  )
}

export function CostByStageReport({ filters }: ReportProps) {
  const query = useQuery({
    queryKey: ["reports", "cost-by-stage", filters],
    queryFn: () => api.getCostByStageReport(filters),
  })

  return (
    <ReportFrame
      query={query}
      title="Costo por etapa"
      description="Costo de alimentación agrupado por la etapa congelada en cada registro."
      csvPath="/reports/feeding/cost-by-stage"
      filters={filters}
      empty={(query.data?.items.length ?? 0) === 0}
    >
      {(report) => (
        <Card className="overflow-hidden p-0">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
              <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                <tr>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Etapa
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Animales
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Consumido
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Costo
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF1EE]">
                {report.items.map((row, index) => (
                  <tr
                    key={row.stage_id ?? `sin-etapa-${index}`}
                    className="transition hover:bg-[#FAFBFA]"
                  >
                    <td className="px-4 py-3 font-semibold">{stageLabel(row.stage_name)}</td>
                    <td className="px-4 py-3 text-[#526157]">{row.animal_count}</td>
                    <td className="px-4 py-3 text-[#526157]">{formatKg(row.consumed_kg)}</td>
                    <td className="px-4 py-3 font-medium">{formatMoney(row.cost_hnl)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr className="bg-[#F1F5F2] text-[#34443A]">
                  <td className="px-4 py-3 font-semibold">
                    Total ({report.totals.stage_count} etapas)
                  </td>
                  <td className="px-4 py-3" />
                  <td className="px-4 py-3 font-medium">{formatKg(report.totals.consumed_kg)}</td>
                  <td className="px-4 py-3 font-semibold">{formatMoney(report.totals.cost_hnl)}</td>
                </tr>
              </tfoot>
            </table>
          </div>
        </Card>
      )}
    </ReportFrame>
  )
}

export function AccumulatedCostReport({ filters }: ReportProps) {
  const query = useQuery({
    queryKey: ["reports", "animal-costs", filters],
    queryFn: () => api.getAnimalCostsReport(filters),
  })

  return (
    <ReportFrame
      query={query}
      title="Costo acumulado por cerdo"
      description="Alimentación + gastos directos + porción compartida por cerdo."
      csvPath="/reports/animal-costs"
      filters={filters}
      empty={(query.data?.by_animal.length ?? 0) === 0}
      emptyDescription="Registra alimentación o gastos para ver el costo por cerdo."
    >
      {(report) => (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <p className="text-sm text-[#66736A]">Total del grupo</p>
              <p className="mt-1 text-xl font-semibold">{formatMoney(report.group.total_hnl)}</p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Alimentación</p>
              <p className="mt-1 text-xl font-semibold">
                {formatMoney(report.group.feeding_cost_hnl)}
              </p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Gastos</p>
              <p className="mt-1 text-xl font-semibold">
                {formatMoney(report.group.expenses_total_hnl)}
              </p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Asignado a cerdos</p>
              <p className="mt-1 text-xl font-semibold">
                {formatMoney(report.group.animal_assigned_total_hnl)}
              </p>
            </Card>
          </div>

          <Card className="space-y-3">
            <h3 className="text-lg font-semibold">Desglose de gastos del grupo</h3>
            <div className="grid gap-3 text-sm sm:grid-cols-2">
              <div className="flex justify-between rounded-lg bg-[#F7F9F7] px-3 py-2">
                <span className="text-[#526157]">Directo al animal</span>
                <span className="font-medium">
                  {formatMoney(report.group.expenses_direct_animal_hnl)}
                </span>
              </div>
              <div className="flex justify-between rounded-lg bg-[#F7F9F7] px-3 py-2">
                <span className="text-[#526157]">Compartido de granja</span>
                <span className="font-medium">
                  {formatMoney(report.group.expenses_shared_farm_hnl)}
                </span>
              </div>
              <div className="flex justify-between rounded-lg bg-[#F7F9F7] px-3 py-2">
                <span className="text-[#526157]">Relacionado con inventario</span>
                <span className="font-medium">
                  {formatMoney(report.group.expenses_inventory_related_hnl)}
                </span>
              </div>
              <div className="flex justify-between rounded-lg bg-[#F7F9F7] px-3 py-2">
                <span className="text-[#526157]">Indirecto de producción</span>
                <span className="font-medium">
                  {formatMoney(report.group.expenses_production_overhead_hnl)}
                </span>
              </div>
              <div className="flex justify-between rounded-lg bg-[#F1F5F2] px-3 py-2 sm:col-span-2">
                <span className="font-medium text-[#34443A]">Sin distribuir entre cerdos</span>
                <span className="font-semibold">
                  {formatMoney(report.group.undistributed_total_hnl)}
                </span>
              </div>
            </div>
            {report.group.shared_pending_distribution ? (
              <p className="rounded-lg border border-[#EAD4A8] bg-[#FFF9EC] p-3 text-sm text-[#7A5212]">
                Hay gastos compartidos sin cerdo elegible al fecha del gasto; permanecen en el total
                del grupo hasta que existan animales activos.
              </p>
            ) : (
              <p className="rounded-lg border border-[#D8E0DA] bg-[#F7F9F7] p-3 text-sm text-[#526157]">
                Los gastos compartidos de granja se reparten en partes iguales entre cerdos activos
                (D-008). El residuo de redondeo va al primer cerdo por código.
              </p>
            )}
          </Card>

          <Card className="overflow-hidden p-0">
            <div className="border-b border-[#E2E8E3] px-5 py-4">
              <h3 className="text-lg font-semibold">Costo por cerdo</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
                <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Cerdo
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Alimentación
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Gastos directos
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Compartidos
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Total
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF1EE]">
                  {report.by_animal.map((row) => (
                    <tr key={row.animal_id} className="transition hover:bg-[#FAFBFA]">
                      <td className="px-4 py-3 font-semibold">
                        <Link
                          to={`/reportes?r=costo-acumulado&animal_id=${row.animal_id}`}
                          className="text-[#174B3A] hover:underline"
                        >
                          {row.animal_code}
                        </Link>
                      </td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatMoney(row.feeding_cost_hnl)}
                      </td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatMoney(row.direct_expense_hnl)}
                      </td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatMoney(row.shared_expense_hnl)}
                      </td>
                      <td className="px-4 py-3 font-medium">{formatMoney(row.total_hnl)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card className="overflow-hidden p-0">
            <div className="border-b border-[#E2E8E3] px-5 py-4">
              <h3 className="text-lg font-semibold">Costo de alimentación por etapa</h3>
            </div>
            {report.by_stage.length === 0 ? (
              <div className="p-5">
                <EmptyState
                  icon={Calculator}
                  title="Sin datos de etapas"
                  description="No hay asignaciones de alimentación con etapa en el período."
                />
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
                  <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                    <tr>
                      <th scope="col" className="px-4 py-3 font-semibold">
                        Etapa
                      </th>
                      <th scope="col" className="px-4 py-3 font-semibold">
                        Costo de alimentación
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EEF1EE]">
                    {report.by_stage.map((row, index) => (
                      <tr
                        key={row.stage_id ?? `sin-etapa-${index}`}
                        className="transition hover:bg-[#FAFBFA]"
                      >
                        <td className="px-4 py-3 font-semibold">{stageLabel(row.stage_name)}</td>
                        <td className="px-4 py-3 font-medium">
                          {formatMoney(row.feeding_cost_hnl)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}
    </ReportFrame>
  )
}

export function ComparisonReport({ filters }: ReportProps) {
  const query = useQuery({
    queryKey: ["reports", "comparison", filters],
    queryFn: () => api.getComparisonReport(filters),
  })

  return (
    <ReportFrame
      query={query}
      title="Comparación cerdos vs grupo"
      description="Costo total de cada cerdo contra el promedio y el total del grupo."
      csvPath="/reports/comparison"
      filters={filters}
      empty={(query.data?.rows.length ?? 0) === 0}
      emptyDescription="No hay cerdos con costos en el período."
    >
      {(report) => (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <p className="text-sm text-[#66736A]">Total del grupo</p>
              <p className="mt-1 text-xl font-semibold">{formatMoney(report.group.total_hnl)}</p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Promedio por cerdo</p>
              <p className="mt-1 text-xl font-semibold">
                {formatMoney(report.group.average_per_animal_hnl)}
              </p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Cerdos con datos</p>
              <p className="mt-1 text-xl font-semibold">{report.group.animal_count}</p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Sin distribuir entre cerdos</p>
              <p className="mt-1 text-xl font-semibold">
                {formatMoney(report.group.undistributed_hnl)}
              </p>
            </Card>
          </div>

          <Card className="overflow-hidden p-0">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
                <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Cerdo
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Consumido
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Alimentación
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Directos
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Compartidos
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Total
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Δ vs promedio
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      % del grupo
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF1EE]">
                  {report.rows.map((row) => (
                    <tr key={row.animal_id} className="transition hover:bg-[#FAFBFA]">
                      <td className="px-4 py-3 font-semibold">
                        <Link
                          to={`/animales/${row.animal_id}`}
                          className="text-[#174B3A] hover:underline"
                        >
                          {row.animal_code}
                        </Link>
                      </td>
                      <td className="px-4 py-3 text-[#526157]">{formatKg(row.consumed_kg)}</td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatMoney(row.feeding_cost_hnl)}
                      </td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatMoney(row.direct_expense_hnl)}
                      </td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatMoney(row.shared_expense_hnl)}
                      </td>
                      <td className="px-4 py-3 font-medium">{formatMoney(row.total_cost_hnl)}</td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatMoney(row.diff_vs_average_hnl)}
                      </td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatPercent(row.percent_of_group_total)}
                      </td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr className="bg-[#F1F5F2] text-[#34443A]">
                    <td className="px-4 py-3 font-semibold" colSpan={5}>
                      Promedio del grupo
                    </td>
                    <td className="px-4 py-3 font-semibold">
                      {formatMoney(report.group.average_per_animal_hnl)}
                    </td>
                    <td className="px-4 py-3" colSpan={2} />
                  </tr>
                  <tr className="bg-[#E9EFEA] text-[#17211B]">
                    <td className="px-4 py-3 font-semibold" colSpan={5}>
                      Total del grupo
                    </td>
                    <td className="px-4 py-3 font-semibold">
                      {formatMoney(report.group.total_hnl)}
                    </td>
                    <td className="px-4 py-3" colSpan={2} />
                  </tr>
                </tfoot>
              </table>
            </div>
          </Card>
        </>
      )}
    </ReportFrame>
  )
}
