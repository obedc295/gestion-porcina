import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Ban } from "lucide-react"
import { useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatDate, formatKg, formatMoney } from "../lib/utils"
import { Button, Card, ErrorState, PageHeader, PageSpinner } from "../components/ui"

export function PurchaseDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [confirmVoid, setConfirmVoid] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  const purchaseQuery = useQuery({
    queryKey: ["purchase", id],
    queryFn: () => api.getPurchase(id as string),
    enabled: Boolean(id),
  })

  const voidMutation = useMutation({
    mutationFn: () => api.voidPurchase(id as string),
    onSuccess: (purchase) => {
      void queryClient.invalidateQueries({ queryKey: ["purchases"] })
      void queryClient.invalidateQueries({ queryKey: ["ingredients"] })
      void queryClient.invalidateQueries({ queryKey: ["ingredient-price-history"] })
      void queryClient.invalidateQueries({ queryKey: ["purchase", purchase.id] })
      setConfirmVoid(false)
    },
    onError: (error) => setActionError(apiErrorMessage(error)),
  })

  if (purchaseQuery.isPending) return <PageSpinner label="Cargando compra…" />
  if (purchaseQuery.isError || !purchaseQuery.data) {
    return <ErrorState message={apiErrorMessage(purchaseQuery.error)} />
  }

  const purchase = purchaseQuery.data

  return (
    <div className="space-y-5">
      <Link
        to="/compras"
        className="inline-flex min-h-10 items-center gap-2 text-sm font-medium text-[#174B3A] hover:underline"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Volver al listado
      </Link>

      <PageHeader
        title={purchase.reference ?? `Compra del ${formatDate(purchase.purchase_date)}`}
        subtitle={`${formatDate(purchase.purchase_date)} · ${purchase.supplier_name ?? "Sin proveedor"}`}
        actions={
          purchase.status === "posted" ? (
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
                Anular compra
              </Button>
            )
          ) : null
        }
      />

      <div className="flex flex-wrap items-center gap-2">
        <span
          className={`rounded-full px-3 py-1 text-sm font-medium ${
            purchase.status === "posted"
              ? "bg-[#E5F0E8] text-[#174B3A]"
              : "bg-[#FBEAEA] text-[#9B2C2C]"
          }`}
        >
          {purchase.status === "posted" ? "Registrada" : "Anulada"}
        </span>
        {purchase.notes ? <span className="text-sm text-[#66736A]">{purchase.notes}</span> : null}
      </div>

      {actionError ? <ErrorState message={actionError} /> : null}
      {purchase.status === "voided" ? (
        <Card className="border-[#F0D7D7] bg-[#FDF7F7]">
          <p className="text-sm text-[#9B2C2C]">
            Esta compra fue anulada. Los movimientos de inventario se revirtieron con un movimiento
            inverso; el registro original se conserva para auditoría.
          </p>
        </Card>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <p className="text-sm text-[#66736A]">Subtotal</p>
          <p className="mt-1 text-xl font-semibold">{formatMoney(purchase.subtotal)}</p>
        </Card>
        <Card>
          <p className="text-sm text-[#66736A]">Costos adicionales</p>
          <p className="mt-1 text-xl font-semibold">{formatMoney(purchase.additional_cost)}</p>
        </Card>
        <Card>
          <p className="text-sm text-[#66736A]">Total</p>
          <p className="mt-1 text-xl font-semibold">{formatMoney(purchase.total_cost)}</p>
        </Card>
      </div>

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Líneas de la compra</h2>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
            <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
              <tr>
                <th scope="col" className="px-4 py-3 font-semibold">
                  Ingrediente
                </th>
                <th scope="col" className="px-4 py-3 font-semibold">
                  Cantidad comprada
                </th>
                <th scope="col" className="px-4 py-3 font-semibold">
                  Cantidad (kg)
                </th>
                <th scope="col" className="px-4 py-3 font-semibold">
                  Precio unitario
                </th>
                <th scope="col" className="px-4 py-3 font-semibold">
                  Total línea
                </th>
                <th scope="col" className="px-4 py-3 font-semibold">
                  Costo aterrizado / kg
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EEF1EE]">
              {purchase.lines.map((line) => (
                <tr key={line.id} className="transition hover:bg-[#FAFBFA]">
                  <td className="px-4 py-3 font-semibold">{line.ingredient_name ?? "—"}</td>
                  <td className="px-4 py-3 text-[#526157]">
                    {formatKg(line.quantity_original, line.unit_original)}
                  </td>
                  <td className="px-4 py-3 text-[#526157]">{formatKg(line.quantity_kg)}</td>
                  <td className="px-4 py-3 text-[#526157]">
                    {formatMoney(line.unit_price_original)} / {line.unit_original}
                  </td>
                  <td className="px-4 py-3 text-[#526157]">{formatMoney(line.line_total)}</td>
                  <td className="px-4 py-3 font-medium">{formatMoney(line.landed_cost_per_kg)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-xs text-[#66736A]">
          El costo aterrizado por kilo incluye la parte proporcional de los costos adicionales de la
          compra.
        </p>
      </Card>

      {confirmVoid ? (
        <Card className="border-[#F0D7D7] bg-[#FDF7F7]">
          <p className="text-sm text-[#9B2C2C]">
            ¿Anular esta compra? Se crearán movimientos inversos en el inventario. Esta acción no
            borra el registro original.
          </p>
        </Card>
      ) : null}

      <div className="flex justify-start">
        <Button variant="ghost" onClick={() => navigate("/compras")} aria-label="Volver a compras">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Volver
        </Button>
      </div>
    </div>
  )
}
