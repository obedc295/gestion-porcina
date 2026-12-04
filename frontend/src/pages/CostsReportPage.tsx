import { useQuery } from "@tanstack/react-query"
import { Calculator, Plus } from "lucide-react"
import { useState } from "react"
import { Link, useSearchParams } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatDate, formatMoney } from "../lib/utils"
import {
  ButtonLink,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Input,
  PageHeader,
  PageSpinner,
} from "../components/ui"

export function CostsReportPage() {
  const [searchParams] = useSearchParams()
  const animalIdParam = searchParams.get("animal_id") ?? ""

  const [fromDate, setFromDate] = useState("")
  const [toDate, setToDate] = useState("")
  const [animalId, setAnimalId] = useState(animalIdParam)

  const reportQuery = useQuery({
    queryKey: ["animal-costs-report", fromDate, toDate, animalId],
    queryFn: () =>
      api.getAnimalCostsReport({
        from_date: fromDate || undefined,
        to_date: toDate || undefined,
        animal_id: animalId || undefined,
      }),
  })

  const report = reportQuery.data

  return (
    <div className="space-y-6">
      <PageHeader
        title="Costos"
        subtitle="Costo de alimentación y gastos por cerdo, por etapa y total del grupo."
        actions={
          <ButtonLink to="/gastos/nueva">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Nuevo gasto
          </ButtonLink>
        }
      />

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Período</h2>
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="Desde" htmlFor="costs_from">
            <Input
              id="costs_from"
              type="date"
              value={fromDate}
              onChange={(event) => setFromDate(event.target.value)}
            />
          </Field>
          <Field label="Hasta" htmlFor="costs_to">
            <Input
              id="costs_to"
              type="date"
              value={toDate}
              onChange={(event) => setToDate(event.target.value)}
            />
          </Field>
          <Field
            label="Cerdo"
            htmlFor="costs_animal"
            hint="Opcional. Deja vacío para ver todo el grupo."
          >
            <Input
              id="costs_animal"
              autoComplete="off"
              placeholder="Código del cerdo"
              value={animalId}
              onChange={(event) => setAnimalId(event.target.value.trim())}
            />
          </Field>
        </div>
        <p className="text-xs text-[#66736A]">
          {fromDate || toDate
            ? `Período: ${fromDate ? formatDate(fromDate) : "inicio"} – ${toDate ? formatDate(toDate) : "hoy"}`
            : "Sin período: se incluyen todos los registros vigentes."}
        </p>
      </Card>

      {reportQuery.isPending ? <PageSpinner label="Calculando costos…" /> : null}
      {reportQuery.isError ? (
        <ErrorState message={apiErrorMessage(reportQuery.error)} />
      ) : null}

      {report ? (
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
            <h2 className="text-lg font-semibold">Desglose de gastos del grupo</h2>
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
                Hay gastos compartidos sin cerdo elegible al fecha del gasto; permanecen en el
                total del grupo hasta que existan animales activos.
              </p>
            ) : (
              <p className="rounded-lg border border-[#D8E0DA] bg-[#F7F9F7] p-3 text-sm text-[#526157]">
                Los gastos compartidos de granja se reparten en partes iguales entre cerdo activos
                (D-008). El residuo de redondeo va al primer cerdo por código.
              </p>
            )}
          </Card>

          <Card className="overflow-hidden p-0">
            <div className="border-b border-[#E2E8E3] px-5 py-4">
              <h2 className="text-lg font-semibold">Costo por cerdo</h2>
              <p className="text-sm text-[#66736A]">
                Alimentación + gastos directos + porción compartida.{" "}
                <Link to="/gastos" className="text-[#174B3A] hover:underline">
                  Ver gastos
                </Link>
              </p>
            </div>
            {report.by_animal.length === 0 ? (
              <div className="p-5">
                <EmptyState
                  icon={Calculator}
                  title="Sin datos en el período"
                  description="Registra alimentación o gastos para ver el costo por cerdo."
                />
              </div>
            ) : (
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
                            to={`/costos?animal_id=${row.animal_id}`}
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
            )}
          </Card>

          <Card className="overflow-hidden p-0">
            <div className="border-b border-[#E2E8E3] px-5 py-4">
              <h2 className="text-lg font-semibold">Costo de alimentación por etapa</h2>
            </div>
            {report.by_stage.length === 0 ? (
              <p className="p-5 text-sm text-[#66736A]">Sin datos de etapas en el período.</p>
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
                        <td className="px-4 py-3 font-semibold">
                          {row.stage_name ?? "Sin etapa asignada"}
                        </td>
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

          {report.notes.length > 0 ? (
            <Card className="space-y-2">
              <h2 className="text-lg font-semibold">Notas</h2>
              <ul className="space-y-1 text-sm text-[#526157]">
                {report.notes.map((note) => (
                  <li key={note}>• {note}</li>
                ))}
              </ul>
            </Card>
          ) : null}
        </>
      ) : null}
    </div>
  )
}
