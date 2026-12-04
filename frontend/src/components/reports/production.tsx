import { useQuery } from "@tanstack/react-query"
import { Link } from "react-router-dom"

import { api } from "../../lib/api"
import type { ReportFilters } from "../../types/report"
import { formatDateTime, formatKg, formatMoney } from "../../lib/utils"
import { Card } from "../ui"
import { ReportFrame } from "./ReportFrame"

interface ReportProps {
  filters: ReportFilters
}

export function ProductionCostPerBagReport({ filters }: ReportProps) {
  const query = useQuery({
    queryKey: ["reports", "production-cost-per-bag", filters],
    queryFn: () => api.getProductionCostPerBagReport(filters),
  })

  return (
    <ReportFrame
      query={query}
      title="Costo de fabricación por saco de 100 lb"
      description="Costo real de cada lote: por kilogramo y por saco de 100 lb (45.359237 kg)."
      csvPath="/reports/production/cost-per-bag"
      filters={filters}
      empty={(query.data?.items.length ?? 0) === 0}
      emptyDescription="No hay lotes de fabricación vigentes en el período."
    >
      {(report) => (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Card>
              <p className="text-sm text-[#66736A]">Lotes</p>
              <p className="mt-1 text-xl font-semibold">{report.totals.batch_count}</p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Cantidad producida</p>
              <p className="mt-1 text-xl font-semibold">
                {formatKg(report.totals.actual_quantity_kg)}
              </p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Costo total</p>
              <p className="mt-1 text-xl font-semibold">
                {formatMoney(report.totals.total_cost_hnl)}
              </p>
            </Card>
          </div>

          <Card className="overflow-hidden p-0">
            <div className="border-b border-[#E2E8E3] px-5 py-4">
              <h3 className="text-lg font-semibold">Costo promedio por saco de 100 lb</h3>
              <p className="mt-1 text-sm text-[#66736A]">
                Promedio ponderado: Σ costo total ÷ Σ kg × 45.359237.{" "}
                {report.totals.weighted_avg_cost_per_100lb_bag_hnl === null
                  ? "Sin datos para calcular."
                  : formatMoney(report.totals.weighted_avg_cost_per_100lb_bag_hnl)}
              </p>
            </div>
          </Card>

          <Card className="overflow-hidden p-0">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
                <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Lote
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Fabricado
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Producto
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Cantidad
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Sacos 100 lb
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Ingredientes
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Overhead
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Total
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Costo/kg
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Costo/saco 100 lb
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF1EE]">
                  {report.items.map((row) => (
                    <tr key={row.batch_id} className="transition hover:bg-[#FAFBFA]">
                      <td className="px-4 py-3 font-semibold">
                        <Link
                          to={`/fabricacion/${row.batch_id}`}
                          className="text-[#174B3A] hover:underline"
                        >
                          {row.batch_code}
                        </Link>
                      </td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatDateTime(row.produced_at)}
                      </td>
                      <td className="px-4 py-3 text-[#526157]">{row.feed_product_name ?? "—"}</td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatKg(row.actual_quantity_kg)}
                      </td>
                      <td className="px-4 py-3 text-[#526157]">{row.bag_count}</td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatMoney(row.ingredient_cost_hnl)}
                      </td>
                      <td className="px-4 py-3 text-[#526157]">{formatMoney(row.overhead_hnl)}</td>
                      <td className="px-4 py-3 font-medium">{formatMoney(row.total_cost_hnl)}</td>
                      <td className="px-4 py-3 text-[#526157]">{formatMoney(row.cost_per_kg)}</td>
                      <td className="px-4 py-3 font-semibold">
                        {formatMoney(row.cost_per_100lb_bag)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </ReportFrame>
  )
}

export function IngredientCostsReport({ filters }: ReportProps) {
  const query = useQuery({
    queryKey: ["reports", "ingredient-costs", filters],
    queryFn: () => api.getIngredientCostsReport(filters),
  })

  return (
    <ReportFrame
      query={query}
      title="Costo de ingredientes"
      description="Ingredientes utilizados en la fabricación del período."
      csvPath="/reports/production/ingredient-costs"
      filters={filters}
      empty={(query.data?.items.length ?? 0) === 0}
      emptyDescription="No hay fabricaciones con ingredientes en el período."
    >
      {(report) => (
        <Card className="overflow-hidden p-0">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
              <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                <tr>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Ingrediente
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Cantidad
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Costo
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Promedio HNL/kg
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF1EE]">
                {report.items.map((row) => (
                  <tr key={row.ingredient_id} className="transition hover:bg-[#FAFBFA]">
                    <td className="px-4 py-3 font-semibold">{row.ingredient_name}</td>
                    <td className="px-4 py-3 text-[#526157]">{formatKg(row.quantity_kg)}</td>
                    <td className="px-4 py-3 font-medium">{formatMoney(row.cost_hnl)}</td>
                    <td className="px-4 py-3 text-[#526157]">
                      {row.avg_unit_cost_hnl_per_kg === null
                        ? "—"
                        : formatMoney(row.avg_unit_cost_hnl_per_kg)}
                    </td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr className="bg-[#F1F5F2] text-[#34443A]">
                  <td className="px-4 py-3 font-semibold">
                    Total ({report.totals.batch_count} lotes)
                  </td>
                  <td className="px-4 py-3 font-medium">{formatKg(report.totals.quantity_kg)}</td>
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
