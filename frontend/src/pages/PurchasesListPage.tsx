import { useQuery } from "@tanstack/react-query"
import { Receipt, Plus } from "lucide-react"
import { Link } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatDate, formatMoney } from "../lib/utils"
import { ButtonLink, Card, EmptyState, ErrorState, PageHeader, PageSpinner } from "../components/ui"

export function PurchasesListPage() {
  const purchasesQuery = useQuery({
    queryKey: ["purchases"],
    queryFn: api.listPurchases,
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="Compras de ingredientes"
        subtitle="Historial de compras con cantidades, precios y costos aterrizados."
        actions={
          <ButtonLink to="/compras/nueva">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Nueva compra
          </ButtonLink>
        }
      />

      {purchasesQuery.isPending ? <PageSpinner label="Cargando compras…" /> : null}
      {purchasesQuery.isError ? (
        <ErrorState message={apiErrorMessage(purchasesQuery.error)} />
      ) : null}

      {purchasesQuery.data && purchasesQuery.data.length === 0 ? (
        <EmptyState
          icon={Receipt}
          title="No hay compras registradas"
          description="Registra la primera compra para empezar el inventario de ingredientes."
          action={
            <ButtonLink to="/compras/nueva">
              <Plus className="h-4 w-4" aria-hidden="true" />
              Registrar compra
            </ButtonLink>
          }
        />
      ) : null}

      {purchasesQuery.data && purchasesQuery.data.length > 0 ? (
        <div className="space-y-3 md:hidden">
          {purchasesQuery.data.map((purchase) => (
            <Link
              key={purchase.id}
              to={`/compras/${purchase.id}`}
              className="block rounded-xl border border-[#E2E8E3] bg-white p-4 shadow-sm transition hover:border-[#B9CDBF]"
            >
              <div className="flex items-start justify-between gap-3">
                <p className="font-semibold">{purchase.reference ?? "Compra"}</p>
                <span
                  className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                    purchase.status === "posted"
                      ? "bg-[#E5F0E8] text-[#174B3A]"
                      : "bg-[#FBEAEA] text-[#9B2C2C]"
                  }`}
                >
                  {purchase.status === "posted" ? "Registrada" : "Anulada"}
                </span>
              </div>
              <p className="mt-2 text-sm text-[#526157]">
                {formatDate(purchase.purchase_date)} · {purchase.supplier_name ?? "Sin proveedor"}
              </p>
              <p className="text-sm font-medium">{formatMoney(purchase.total_cost)}</p>
            </Link>
          ))}
        </div>
      ) : null}

      {purchasesQuery.data && purchasesQuery.data.length > 0 ? (
        <Card className="hidden overflow-hidden p-0 md:block">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
              <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                <tr>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Fecha
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Referencia
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Proveedor
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Líneas
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Total
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Estado
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF1EE]">
                {purchasesQuery.data.map((purchase) => (
                  <tr key={purchase.id} className="transition hover:bg-[#FAFBFA]">
                    <td className="px-4 py-3">{formatDate(purchase.purchase_date)}</td>
                    <td className="px-4 py-3 font-semibold">
                      <Link
                        className="text-[#174B3A] hover:underline"
                        to={`/compras/${purchase.id}`}
                      >
                        {purchase.reference ?? "Sin referencia"}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-[#526157]">{purchase.supplier_name ?? "—"}</td>
                    <td className="px-4 py-3 text-[#526157]">{purchase.lines.length}</td>
                    <td className="px-4 py-3 font-medium">{formatMoney(purchase.total_cost)}</td>
                    <td className="px-4 py-3 text-[#526157]">
                      {purchase.status === "posted" ? "Registrada" : "Anulada"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : null}
    </div>
  )
}
