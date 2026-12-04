import { useQuery } from "@tanstack/react-query"
import { Link } from "react-router-dom"

import { api } from "../../lib/api"
import type { ReportFilters } from "../../types/report"
import { formatKg, formatDate, formatMoney } from "../../lib/utils"
import { Card } from "../ui"
import { ReportFrame } from "./ReportFrame"

interface ReportProps {
  filters: ReportFilters
}

function stageLabel(stageName: string | null) {
  return stageName ?? "Sin etapa asignada"
}

export function ConsumptionDailyReport({ filters }: ReportProps) {
  const query = useQuery({
    queryKey: ["reports", "consumption-daily", filters],
    queryFn: () => api.getConsumptionDailyReport(filters),
  })

  return (
    <ReportFrame
      query={query}
      title="Consumo diario"
      description="Entregado, sobrante y consumo real por día (solo registros vigentes)."
      csvPath="/reports/consumption/daily"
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
                    Fecha
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Entregado
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Sobrante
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
                  <tr key={row.feeding_date} className="transition hover:bg-[#FAFBFA]">
                    <td className="px-4 py-3 font-semibold">{formatDate(row.feeding_date)}</td>
                    <td className="px-4 py-3 text-[#526157]">{formatKg(row.delivered_kg)}</td>
                    <td className="px-4 py-3 text-[#526157]">{formatKg(row.leftover_kg)}</td>
                    <td className="px-4 py-3 text-[#526157]">{formatKg(row.consumed_kg)}</td>
                    <td className="px-4 py-3 font-medium">{formatMoney(row.cost_hnl)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr className="bg-[#F1F5F2] text-[#34443A]">
                  <td className="px-4 py-3 font-semibold">Total</td>
                  <td className="px-4 py-3 font-medium">{formatKg(report.totals.delivered_kg)}</td>
                  <td className="px-4 py-3 font-medium">{formatKg(report.totals.leftover_kg)}</td>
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

export function ConsumptionByAnimalReport({ filters }: ReportProps) {
  const query = useQuery({
    queryKey: ["reports", "consumption-by-animal", filters],
    queryFn: () => api.getConsumptionByAnimalReport(filters),
  })

  return (
    <ReportFrame
      query={query}
      title="Consumo por cerdo"
      description="Consumo y costo acumulados por cada cerdo en el período."
      csvPath="/reports/consumption/by-animal"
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
                    Entregado
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Consumido
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Costo
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Días alimentado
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
                    <td className="px-4 py-3 text-[#526157]">{formatKg(row.delivered_kg)}</td>
                    <td className="px-4 py-3 text-[#526157]">{formatKg(row.consumed_kg)}</td>
                    <td className="px-4 py-3 font-medium">{formatMoney(row.cost_hnl)}</td>
                    <td className="px-4 py-3 text-[#526157]">{row.feeding_days}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr className="bg-[#F1F5F2] text-[#34443A]">
                  <td className="px-4 py-3 font-semibold">
                    Total ({report.totals.animal_count} cerdos)
                  </td>
                  <td className="px-4 py-3 font-medium">{formatKg(report.totals.delivered_kg)}</td>
                  <td className="px-4 py-3 font-medium">{formatKg(report.totals.consumed_kg)}</td>
                  <td className="px-4 py-3 font-semibold">{formatMoney(report.totals.cost_hnl)}</td>
                  <td className="px-4 py-3" />
                </tr>
              </tfoot>
            </table>
          </div>
        </Card>
      )}
    </ReportFrame>
  )
}

export function ConsumptionByStageReport({ filters }: ReportProps) {
  const query = useQuery({
    queryKey: ["reports", "consumption-by-stage", filters],
    queryFn: () => api.getConsumptionByStageReport(filters),
  })

  return (
    <ReportFrame
      query={query}
      title="Consumo por etapa"
      description="Consumo y costo agrupados por la etapa congelada en cada registro."
      csvPath="/reports/consumption/by-stage"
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

export function GroupConsumptionReport({ filters }: ReportProps) {
  const query = useQuery({
    queryKey: ["reports", "consumption-group", filters],
    queryFn: () => api.getGroupConsumptionReport(filters),
  })

  return (
    <ReportFrame
      query={query}
      title="Consumo del grupo"
      description="Totales consolidados de entregado, sobrante, consumo y costo."
      csvPath={null}
      filters={filters}
      empty={(query.data?.totals.record_count ?? 0) === 0}
      emptyDescription="No hay registros de alimentación vigentes con los filtros aplicados."
    >
      {(report) => (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <p className="text-sm text-[#66736A]">Entregado</p>
              <p className="mt-1 text-xl font-semibold">{formatKg(report.totals.delivered_kg)}</p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Sobrante</p>
              <p className="mt-1 text-xl font-semibold">{formatKg(report.totals.leftover_kg)}</p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Consumido</p>
              <p className="mt-1 text-xl font-semibold">{formatKg(report.totals.consumed_kg)}</p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Costo</p>
              <p className="mt-1 text-xl font-semibold">{formatMoney(report.totals.cost_hnl)}</p>
            </Card>
          </div>
          <Card className="grid gap-3 text-sm sm:grid-cols-3">
            <div className="flex justify-between rounded-lg bg-[#F7F9F7] px-3 py-2">
              <span className="text-[#526157]">Registros</span>
              <span className="font-medium">{report.totals.record_count}</span>
            </div>
            <div className="flex justify-between rounded-lg bg-[#F7F9F7] px-3 py-2">
              <span className="text-[#526157]">Animales</span>
              <span className="font-medium">{report.totals.animal_count}</span>
            </div>
            <div className="flex justify-between rounded-lg bg-[#F7F9F7] px-3 py-2">
              <span className="text-[#526157]">Días de alimentación</span>
              <span className="font-medium">{report.totals.feeding_day_count}</span>
            </div>
          </Card>
        </>
      )}
    </ReportFrame>
  )
}
