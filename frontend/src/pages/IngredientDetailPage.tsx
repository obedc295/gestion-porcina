import { useQuery } from "@tanstack/react-query"
import { ArrowLeft, History, Pencil } from "lucide-react"
import { Link, useParams } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatDate, formatKg, formatMoney } from "../lib/utils"
import { ButtonLink, Card, EmptyState, ErrorState, PageHeader, PageSpinner } from "../components/ui"

export function IngredientDetailPage() {
  const { id } = useParams<{ id: string }>()

  const ingredientQuery = useQuery({
    queryKey: ["ingredient", id],
    queryFn: () => api.getIngredient(id as string),
    enabled: Boolean(id),
  })

  const historyQuery = useQuery({
    queryKey: ["ingredient-price-history", id],
    queryFn: () => api.getIngredientPriceHistory(id as string),
    enabled: Boolean(id),
  })

  if (ingredientQuery.isPending) return <PageSpinner label="Cargando ingrediente…" />
  if (ingredientQuery.isError || !ingredientQuery.data) {
    return <ErrorState message={apiErrorMessage(ingredientQuery.error)} />
  }

  const ingredient = ingredientQuery.data

  return (
    <div className="space-y-5">
      <Link
        to="/ingredientes"
        className="inline-flex min-h-10 items-center gap-2 text-sm font-medium text-[#174B3A] hover:underline"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Volver al listado
      </Link>

      <PageHeader
        title={ingredient.name}
        subtitle={ingredient.category ? `Categoría: ${ingredient.category}` : "Sin categoría"}
        actions={
          <ButtonLink to={`/ingredientes/${ingredient.id}/editar`} variant="secondary">
            <Pencil className="h-4 w-4" aria-hidden="true" />
            Editar
          </ButtonLink>
        }
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <p className="text-sm text-[#66736A]">Inventario actual</p>
          <p className="mt-1 text-2xl font-semibold">{formatKg(ingredient.current_stock_kg)}</p>
        </Card>
        <Card>
          <p className="text-sm text-[#66736A]">Costo unitario (PPM)</p>
          <p className="mt-1 text-2xl font-semibold">
            {formatMoney(ingredient.unit_cost_hnl)} <span className="text-sm">/ kg</span>
          </p>
        </Card>
        <Card>
          <p className="text-sm text-[#66736A]">Estado</p>
          <p className="mt-1 text-2xl font-semibold">
            {ingredient.is_active ? "Activo" : "Inactivo"}
          </p>
        </Card>
      </div>

      {ingredient.notes ? (
        <Card>
          <p className="text-sm text-[#66736A]">Notas</p>
          <p className="mt-1 text-sm text-[#34443A]">{ingredient.notes}</p>
        </Card>
      ) : null}

      <Card className="space-y-4">
        <div className="flex items-center gap-2">
          <History className="h-5 w-5 text-[#174B3A]" aria-hidden="true" />
          <h2 className="text-lg font-semibold">Historial de compras y precios</h2>
        </div>

        {historyQuery.isPending ? <PageSpinner label="Cargando historial…" /> : null}
        {historyQuery.isError ? <ErrorState message={apiErrorMessage(historyQuery.error)} /> : null}

        {historyQuery.data && historyQuery.data.length === 0 ? (
          <EmptyState
            icon={History}
            title="Sin compras registradas"
            description="Cuando compres este ingrediente aparecerán aquí sus cantidades y precios."
          />
        ) : null}

        {historyQuery.data && historyQuery.data.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
              <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                <tr>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Fecha
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Proveedor
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Cantidad
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Precio unitario
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Costo aterrizado / kg
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Estado
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF1EE]">
                {historyQuery.data.map((entry, index) => (
                  <tr
                    key={`${entry.purchase_id}-${index}`}
                    className="transition hover:bg-[#FAFBFA]"
                  >
                    <td className="px-4 py-3">{formatDate(entry.purchase_date)}</td>
                    <td className="px-4 py-3 text-[#526157]">{entry.supplier_name ?? "—"}</td>
                    <td className="px-4 py-3 text-[#526157]">
                      {formatKg(entry.quantity_original, entry.unit_original)}
                    </td>
                    <td className="px-4 py-3 text-[#526157]">
                      {formatMoney(entry.unit_price_original)} / {entry.unit_original}
                    </td>
                    <td className="px-4 py-3 text-[#526157]">
                      {formatMoney(entry.landed_cost_per_kg)} / kg
                    </td>
                    <td className="px-4 py-3 text-[#526157]">
                      {entry.status === "voided" ? "Anulada" : "Registrada"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </Card>
    </div>
  )
}
