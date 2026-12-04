import { useQuery } from "@tanstack/react-query"
import { ChevronLeft, ChevronRight } from "lucide-react"
import { Link } from "react-router-dom"

import { api } from "../../lib/api"
import type { HistoryFilters } from "../../types/report"
import { formatKg, formatDate, formatMoney } from "../../lib/utils"
import { Button, Card } from "../ui"
import { HISTORY_STATUS_LABELS, HISTORY_TYPE_LABELS } from "./config"
import { ReportFrame } from "./ReportFrame"

interface HistoryReportProps {
  filters: HistoryFilters
  page: number
  pageSize: number
  onPageChange: (page: number) => void
}

const ENTRY_LINKS: Record<string, (id: string) => string> = {
  purchase: (id) => `/compras/${id}`,
  expense: (id) => `/gastos/${id}`,
}

function entryLink(entryType: string, entityId: string) {
  const build = ENTRY_LINKS[entryType]
  return build ? build(entityId) : null
}

export function HistoryReport({ filters, page, pageSize, onPageChange }: HistoryReportProps) {
  const query = useQuery({
    queryKey: ["reports", "history", filters, page],
    queryFn: () => api.getHistoryReport({ ...filters, page, page_size: pageSize }),
  })

  const totalPages = query.data ? Math.max(1, Math.ceil(query.data.total / pageSize)) : 1

  return (
    <ReportFrame
      query={query}
      title="Historial de alimentación, compras y gastos"
      description="Movimientos del período; los anulados aparecen con su estado."
      csvPath="/reports/history"
      filters={filters}
      empty={(query.data?.items.length ?? 0) === 0}
      emptyDescription="No hay movimientos en el período con los filtros aplicados."
    >
      {(report) => (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <Card>
              <p className="text-sm text-[#66736A]">Alimentación</p>
              <p className="mt-1 text-xl font-semibold">
                {formatMoney(report.totals.feeding.amount_hnl)}
              </p>
              <p className="text-xs text-[#66736A]">{report.totals.feeding.count} registros</p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Compras</p>
              <p className="mt-1 text-xl font-semibold">
                {formatMoney(report.totals.purchase.amount_hnl)}
              </p>
              <p className="text-xs text-[#66736A]">{report.totals.purchase.count} registros</p>
            </Card>
            <Card>
              <p className="text-sm text-[#66736A]">Gastos</p>
              <p className="mt-1 text-xl font-semibold">
                {formatMoney(report.totals.expense.amount_hnl)}
              </p>
              <p className="text-xs text-[#66736A]">{report.totals.expense.count} registros</p>
            </Card>
          </div>

          <Card className="overflow-hidden p-0">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
                <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Fecha
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Tipo
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Referencia
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Detalle
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Cantidad
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Monto
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Estado
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF1EE]">
                  {report.items.map((row) => {
                    const link = entryLink(row.entry_type, row.entity_id)
                    return (
                      <tr
                        key={`${row.entry_type}-${row.entity_id}`}
                        className="transition hover:bg-[#FAFBFA]"
                      >
                        <td className="px-4 py-3 font-semibold">{formatDate(row.entry_date)}</td>
                        <td className="px-4 py-3 text-[#526157]">
                          {HISTORY_TYPE_LABELS[row.entry_type] ?? row.entry_type}
                        </td>
                        <td className="px-4 py-3">
                          {link ? (
                            <Link to={link} className="font-medium text-[#174B3A] hover:underline">
                              {row.reference ?? "Ver detalle"}
                            </Link>
                          ) : (
                            <span className="text-[#526157]">{row.reference ?? "—"}</span>
                          )}
                        </td>
                        <td
                          className="max-w-56 truncate px-4 py-3 text-[#526157]"
                          title={row.detail ?? undefined}
                        >
                          {row.detail ?? "—"}
                        </td>
                        <td className="px-4 py-3 text-[#526157]">
                          {row.quantity_kg === null ? "—" : formatKg(row.quantity_kg)}
                        </td>
                        <td className="px-4 py-3 font-medium">
                          {row.amount_hnl === null ? "—" : formatMoney(row.amount_hnl)}
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={
                              row.status === "voided"
                                ? "inline-flex items-center rounded-full border border-[#E3C8C8] bg-[#F5ECEC] px-2.5 py-0.5 text-xs font-semibold text-[#7A2020]"
                                : "inline-flex items-center rounded-full border border-[#B9DCC7] bg-[#E5F3EA] px-2.5 py-0.5 text-xs font-semibold text-[#1D633F]"
                            }
                          >
                            {HISTORY_STATUS_LABELS[row.status] ?? row.status}
                          </span>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </Card>

          <div className="flex flex-col items-center justify-between gap-3 sm:flex-row">
            <p className="text-sm text-[#66736A]">
              {report.total} movimientos · Página {report.page} de {totalPages}
            </p>
            <div className="flex gap-2">
              <Button
                variant="secondary"
                disabled={page <= 1}
                onClick={() => onPageChange(page - 1)}
              >
                <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                Anterior
              </Button>
              <Button
                variant="secondary"
                disabled={page >= totalPages}
                onClick={() => onPageChange(page + 1)}
              >
                Siguiente
                <ChevronRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
          </div>
        </>
      )}
    </ReportFrame>
  )
}
