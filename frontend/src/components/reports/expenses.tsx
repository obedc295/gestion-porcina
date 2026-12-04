import { useQuery } from "@tanstack/react-query"

import { api } from "../../lib/api"
import { COST_BEHAVIOR_LABELS, type CostBehavior } from "../../types/expense"
import type { ReportFilters } from "../../types/report"
import { formatDate, formatMoney } from "../../lib/utils"
import { Card } from "../ui"
import { ReportFrame } from "./ReportFrame"

interface ReportProps {
  filters: ReportFilters
}

function behaviorLabel(value: string) {
  return COST_BEHAVIOR_LABELS[value as CostBehavior] ?? value
}

export function ExpensesByCategoryReport({ filters }: ReportProps) {
  const query = useQuery({
    queryKey: ["reports", "expenses-by-category", filters],
    queryFn: () => api.getExpensesByCategoryReport(filters),
  })

  return (
    <ReportFrame
      query={query}
      title="Gastos por categoría y período"
      description="Gastos vigentes agrupados por categoría y por mes (fecha local de la granja)."
      csvPath="/reports/expenses/by-category"
      filters={filters}
      empty={(query.data?.items.length ?? 0) === 0}
      emptyDescription="No hay gastos vigentes en el período con los filtros aplicados."
    >
      {(report) => (
        <>
          <div className="grid gap-4 sm:grid-cols-2">
            <Card>
              <p className="text-sm text-[#66736A]">Gastos del período</p>
              <p className="mt-1 text-xl font-semibold">{report.totals.expense_count}</p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Total</p>
              <p className="mt-1 text-xl font-semibold">{formatMoney(report.totals.total_hnl)}</p>
            </Card>
          </div>

          <Card className="overflow-hidden p-0">
            <div className="border-b border-[#E2E8E3] px-5 py-4">
              <h3 className="text-lg font-semibold">Por categoría</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
                <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Categoría
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Comportamiento
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Gastos
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Total
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF1EE]">
                  {report.items.map((row) => (
                    <tr key={row.category_id} className="transition hover:bg-[#FAFBFA]">
                      <td className="px-4 py-3 font-semibold">{row.category_name}</td>
                      <td className="px-4 py-3 text-[#526157]">
                        {behaviorLabel(row.cost_behavior)}
                      </td>
                      <td className="px-4 py-3 text-[#526157]">{row.expense_count}</td>
                      <td className="px-4 py-3 font-medium">{formatMoney(row.total_hnl)}</td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr className="bg-[#F1F5F2] text-[#34443A]">
                    <td className="px-4 py-3 font-semibold" colSpan={2}>
                      Total
                    </td>
                    <td className="px-4 py-3 font-medium">{report.totals.expense_count}</td>
                    <td className="px-4 py-3 font-semibold">
                      {formatMoney(report.totals.total_hnl)}
                    </td>
                  </tr>
                </tfoot>
              </table>
            </div>
          </Card>

          <Card className="overflow-hidden p-0">
            <div className="border-b border-[#E2E8E3] px-5 py-4">
              <h3 className="text-lg font-semibold">Por mes</h3>
            </div>
            {report.by_month.length === 0 ? (
              <p className="p-5 text-sm text-[#66736A]">Sin meses con gastos en el período.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
                  <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                    <tr>
                      <th scope="col" className="px-4 py-3 font-semibold">
                        Mes
                      </th>
                      <th scope="col" className="px-4 py-3 font-semibold">
                        Gastos
                      </th>
                      <th scope="col" className="px-4 py-3 font-semibold">
                        Total
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EEF1EE]">
                    {report.by_month.map((row) => (
                      <tr key={row.month} className="transition hover:bg-[#FAFBFA]">
                        <td className="px-4 py-3 font-semibold">{formatDate(`${row.month}-01`)}</td>
                        <td className="px-4 py-3 text-[#526157]">{row.expense_count}</td>
                        <td className="px-4 py-3 font-medium">{formatMoney(row.total_hnl)}</td>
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
