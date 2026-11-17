import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Ban } from "lucide-react"
import { useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatDateTime, formatKg, formatMoney, formatPercent } from "../lib/utils"
import { Button, Card, ErrorState, PageHeader, PageSpinner } from "../components/ui"

export function ProductionDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [confirmVoid, setConfirmVoid] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  const batchQuery = useQuery({
    queryKey: ["production-batch", id],
    queryFn: () => api.getProductionBatch(id as string),
    enabled: Boolean(id),
  })

  const voidMutation = useMutation({
    mutationFn: () => api.voidProductionBatch(id as string),
    onSuccess: (batch) => {
      void queryClient.invalidateQueries({ queryKey: ["production-batches"] })
      void queryClient.invalidateQueries({ queryKey: ["production-batch", batch.id] })
      void queryClient.invalidateQueries({ queryKey: ["ingredients"] })
      setConfirmVoid(false)
    },
    onError: (error) => setActionError(apiErrorMessage(error)),
  })

  if (batchQuery.isPending) return <PageSpinner label="Cargando lote…" />
  if (batchQuery.isError || !batchQuery.data) {
    return <ErrorState message={apiErrorMessage(batchQuery.error)} />
  }

  const batch = batchQuery.data

  return (
    <div className="space-y-5">
      <Link
        to="/fabricacion"
        className="inline-flex min-h-10 items-center gap-2 text-sm font-medium text-[#174B3A] hover:underline"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Volver al listado
      </Link>

      <PageHeader
        title={batch.batch_code}
        subtitle={`${formatDateTime(batch.produced_at)} · ${batch.feed_product_name ?? "—"}${
          batch.recipe_name ? ` · ${batch.recipe_name} v${batch.version_number}` : ""
        }`}
        actions={
          batch.status === "posted" ? (
            confirmVoid ? (
              <div className="flex flex-wrap gap-2">
                <Button variant="ghost" onClick={() => setConfirmVoid(false)}>
                  Cancelar
                </Button>
                <Button
                  variant="secondary"
                  disabled={voidMutation.isPending}
                  onClick={() => voidMutation.mutate()}
                >
                  {voidMutation.isPending ? "Anulando…" : "Confirmar anulación"}
                </Button>
              </div>
            ) : (
              <Button variant="secondary" onClick={() => setConfirmVoid(true)}>
                <Ban className="h-4 w-4" aria-hidden="true" />
                Anular lote
              </Button>
            )
          ) : null
        }
      />

      <div className="flex flex-wrap items-center gap-2">
        <span
          className={`rounded-full px-3 py-1 text-sm font-medium ${
            batch.status === "posted"
              ? "bg-[#E5F0E8] text-[#174B3A]"
              : "bg-[#FBEAEA] text-[#9B2C2C]"
          }`}
        >
          {batch.status === "posted" ? "Registrado" : "Anulado"}
        </span>
        {batch.notes ? <span className="text-sm text-[#66736A]">{batch.notes}</span> : null}
      </div>

      {actionError ? <ErrorState message={actionError} /> : null}
      {batch.status === "voided" ? (
        <Card className="border-[#F0D7D7] bg-[#FDF7F7]">
          <p className="text-sm text-[#9B2C2C]">
            Este lote fue anulado. Los movimientos de ingredientes y de concentrado se revirtieron;
            el registro original se conserva para auditoría.
          </p>
        </Card>
      ) : null}
      {confirmVoid ? (
        <Card className="border-[#F0D7D7] bg-[#FDF7F7]">
          <p className="text-sm text-[#9B2C2C]">
            ¿Anular este lote? Se crearán movimientos inversos. Esta acción no borra el registro
            original.
          </p>
        </Card>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <p className="text-sm text-[#66736A]">Cantidad producida</p>
          <p className="mt-1 text-xl font-semibold">{formatKg(batch.actual_quantity_kg)}</p>
          <p className="text-xs text-[#66736A]">Objetivo: {formatKg(batch.target_quantity_kg)}</p>
        </Card>
        <Card>
          <p className="text-sm text-[#66736A]">Costo total del lote</p>
          <p className="mt-1 text-xl font-semibold">{formatMoney(batch.total_cost)}</p>
          <p className="text-xs text-[#66736A]">
            Ingredientes: {formatMoney(batch.ingredient_cost_total)} · Indirectos:{" "}
            {formatMoney(batch.manufacturing_overhead_total)}
          </p>
        </Card>
        <Card>
          <p className="text-sm text-[#66736A]">Costo por kilogramo</p>
          <p className="mt-1 text-xl font-semibold">{formatMoney(batch.cost_per_kg)}</p>
          <p className="text-xs text-[#66736A]">Calculado sobre la cantidad real</p>
        </Card>
        <Card>
          <p className="text-sm text-[#66736A]">Costo por saco de 100 libras</p>
          <p className="mt-1 text-xl font-semibold">{formatMoney(batch.cost_per_100lb_bag)}</p>
          <p className="text-xs text-[#66736A]">
            Saco = {formatKg(batch.bag_size_kg)} · {batch.bag_count} sacos
          </p>
        </Card>
      </div>

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Costo de cada ingrediente en el lote</h2>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
            <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
              <tr>
                <th scope="col" className="px-4 py-3 font-semibold">
                  Ingrediente
                </th>
                <th scope="col" className="px-4 py-3 font-semibold">
                  Cantidad usada
                </th>
                <th scope="col" className="px-4 py-3 font-semibold">
                  Costo unitario (snapshot)
                </th>
                <th scope="col" className="px-4 py-3 font-semibold">
                  Costo de la línea
                </th>
                <th scope="col" className="px-4 py-3 font-semibold">
                  Participación
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EEF1EE]">
              {batch.lines.map((line) => (
                <tr key={line.id} className="transition hover:bg-[#FAFBFA]">
                  <td className="px-4 py-3 font-semibold">{line.ingredient_name_snapshot}</td>
                  <td className="px-4 py-3 text-[#526157]">{formatKg(line.quantity_kg)}</td>
                  <td className="px-4 py-3 text-[#526157]">
                    {formatMoney(line.unit_cost_per_kg_snapshot)} / kg
                  </td>
                  <td className="px-4 py-3 font-medium">{formatMoney(line.line_cost)}</td>
                  <td className="px-4 py-3 text-[#526157]">{formatPercent(line.share_percent)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="bg-[#F1F5F2]">
                <td colSpan={3} className="px-4 py-3 font-semibold">
                  Total de ingredientes
                </td>
                <td className="px-4 py-3 font-semibold">
                  {formatMoney(batch.ingredient_cost_total)}
                </td>
                <td />
              </tr>
            </tfoot>
          </table>
        </div>
        <p className="text-xs text-[#66736A]">
          Los precios de este lote son un snapshot congelado: cambios posteriores de inventario no
          lo modifican.
        </p>
      </Card>

      <div className="flex justify-start">
        <Button variant="ghost" onClick={() => navigate("/fabricacion")}>
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Volver
        </Button>
      </div>
    </div>
  )
}
