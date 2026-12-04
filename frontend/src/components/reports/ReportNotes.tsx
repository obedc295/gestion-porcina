import type { ReportDataFlags } from "../../types/report"
import { Card } from "../ui"

interface ReportNotesProps {
  notes: string[]
  dataFlags?: ReportDataFlags
}

export function ReportNotes({ notes, dataFlags }: ReportNotesProps) {
  const withoutStage = dataFlags?.rows_without_stage ?? 0
  const withoutCost = dataFlags?.rows_without_cost ?? 0
  const incomplete = withoutStage + withoutCost

  const parts: string[] = []
  if (withoutStage > 0) parts.push(`${withoutStage} sin etapa congelada`)
  if (withoutCost > 0) parts.push(`${withoutCost} sin costo congelado`)

  return (
    <>
      {incomplete > 0 ? (
        <div
          role="status"
          className="rounded-xl border border-[#EAD4A8] bg-[#FFF9EC] p-4 text-sm text-[#7A5212]"
        >
          <p className="font-semibold">Datos incompletos en este resultado</p>
          <p className="mt-1">
            {parts.join(" y ")} {incomplete === 1 ? "asignación" : "asignaciones"}. Se contabilizan
            en las banderas de datos; no se estiman ni se completan con valores actuales.
          </p>
        </div>
      ) : null}

      {notes.length > 0 ? (
        <Card className="space-y-2">
          <h2 className="text-lg font-semibold">Notas del reporte</h2>
          <ul className="space-y-1 text-sm text-[#526157]">
            {notes.map((note) => (
              <li key={note}>• {note}</li>
            ))}
          </ul>
        </Card>
      ) : null}
    </>
  )
}
