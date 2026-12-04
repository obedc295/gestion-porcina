import type { UseQueryResult } from "@tanstack/react-query"
import { BarChart3, Download } from "lucide-react"
import { useState, type ReactNode } from "react"

import { apiErrorMessage, downloadReportCsv } from "../../lib/api"
import type { HistoryFilters, ReportDataFlags, ReportFilters } from "../../types/report"
import { Button, Card, EmptyState, ErrorState, PageSpinner } from "../ui"
import { ReportNotes } from "./ReportNotes"

interface ReportFrameProps<T> {
  query: UseQueryResult<T>
  title: string
  description?: string
  /** Ruta del endpoint para CSV; omite el botón cuando es null. */
  csvPath: string | null
  filters: ReportFilters & HistoryFilters
  empty: boolean
  emptyTitle?: string
  emptyDescription?: string
  children: (data: T) => ReactNode
}

function extractNotes(data: unknown): string[] {
  const notes = (data as { notes?: unknown }).notes
  return Array.isArray(notes) ? (notes as string[]) : []
}

function extractFlags(data: unknown): ReportDataFlags | undefined {
  const flags = (data as { data_flags?: ReportDataFlags }).data_flags
  return flags ?? undefined
}

export function ReportFrame<T>({
  query,
  title,
  description,
  csvPath,
  filters,
  empty,
  emptyTitle = "Sin datos en el período",
  emptyDescription = "No hay registros vigentes con los filtros aplicados.",
  children,
}: ReportFrameProps<T>) {
  const [csvBusy, setCsvBusy] = useState(false)
  const [csvError, setCsvError] = useState<string | null>(null)

  async function handleCsv() {
    if (!csvPath) return
    setCsvBusy(true)
    setCsvError(null)
    try {
      await downloadReportCsv(csvPath, filters)
    } catch (error) {
      setCsvError(apiErrorMessage(error))
    } finally {
      setCsvBusy(false)
    }
  }

  if (query.isPending) {
    return <PageSpinner label="Generando reporte…" />
  }
  if (query.isError) {
    return <ErrorState message={apiErrorMessage(query.error)} />
  }

  const data = query.data

  return (
    <div className="space-y-4">
      <Card className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <h2 className="text-lg font-semibold">{title}</h2>
          {description ? <p className="mt-1 text-sm text-[#66736A]">{description}</p> : null}
        </div>
        {csvPath ? (
          <div className="flex shrink-0 flex-col items-start gap-1 sm:items-end">
            <Button variant="secondary" onClick={() => void handleCsv()} disabled={csvBusy}>
              <Download className="h-4 w-4" aria-hidden="true" />
              {csvBusy ? "Preparando…" : "Descargar CSV"}
            </Button>
            {csvError ? (
              <p role="alert" className="text-xs font-medium text-[#9B2C2C]">
                {csvError}
              </p>
            ) : null}
          </div>
        ) : null}
      </Card>

      {empty ? (
        <EmptyState icon={BarChart3} title={emptyTitle} description={emptyDescription} />
      ) : (
        children(data)
      )}

      <ReportNotes notes={extractNotes(data)} dataFlags={extractFlags(data)} />
    </div>
  )
}
