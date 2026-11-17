import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Factory, PackagePlus, Plus } from "lucide-react"
import { useState, type FormEvent } from "react"
import { Link } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatDateTime, formatKg, formatMoney } from "../lib/utils"
import {
  Button,
  ButtonLink,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Input,
  PageHeader,
  PageSpinner,
} from "../components/ui"

export function ProductionListPage() {
  const queryClient = useQueryClient()
  const [showProductForm, setShowProductForm] = useState(false)
  const [productName, setProductName] = useState("")
  const [productError, setProductError] = useState<string | null>(null)

  const batchesQuery = useQuery({
    queryKey: ["production-batches"],
    queryFn: api.listProductionBatches,
  })

  const productsQuery = useQuery({
    queryKey: ["feed-products"],
    queryFn: api.listFeedProducts,
  })

  const createProductMutation = useMutation({
    mutationFn: (name: string) => api.createFeedProduct({ name }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["feed-products"] })
      setProductName("")
      setProductError(null)
      setShowProductForm(false)
    },
    onError: (error) => setProductError(apiErrorMessage(error)),
  })

  function handleProductSubmit(event: FormEvent) {
    event.preventDefault()
    if (!productName.trim()) return
    createProductMutation.mutate(productName.trim())
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Fabricación de concentrado"
        subtitle="Registra lotes con sus ingredientes, costo total y costo por saco de 100 libras."
        actions={
          <ButtonLink to="/fabricacion/nuevo">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Nuevo lote
          </ButtonLink>
        }
      />

      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <PackagePlus className="h-5 w-5 text-[#174B3A]" aria-hidden="true" />
            <h2 className="text-lg font-semibold">Productos (concentrados)</h2>
          </div>
          {!showProductForm ? (
            <Button variant="secondary" onClick={() => setShowProductForm(true)}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Nuevo producto
            </Button>
          ) : null}
        </div>

        {showProductForm ? (
          <form
            onSubmit={handleProductSubmit}
            className="flex flex-col gap-2 sm:flex-row sm:items-end"
          >
            <Field label="Nombre del producto" htmlFor="product_name" className="flex-1">
              <Input
                id="product_name"
                autoComplete="off"
                placeholder="Ej. Concentrado Inicio"
                value={productName}
                onChange={(event) => setProductName(event.target.value)}
              />
            </Field>
            <Button type="submit" disabled={!productName.trim() || createProductMutation.isPending}>
              Guardar
            </Button>
            <Button type="button" variant="ghost" onClick={() => setShowProductForm(false)}>
              Cancelar
            </Button>
          </form>
        ) : null}
        {productError ? <ErrorState message={productError} /> : null}

        {productsQuery.data && productsQuery.data.length > 0 ? (
          <ul className="flex flex-wrap gap-2">
            {productsQuery.data.map((product) => (
              <li
                key={product.id}
                className="rounded-full bg-[#F1F5F2] px-3 py-1 text-sm text-[#34443A]"
              >
                {product.name}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-[#66736A]">
            Aún no hay productos. Crea el concentrado que fabricarás.
          </p>
        )}
      </Card>

      {batchesQuery.isPending ? <PageSpinner label="Cargando lotes…" /> : null}
      {batchesQuery.isError ? <ErrorState message={apiErrorMessage(batchesQuery.error)} /> : null}

      {batchesQuery.data && batchesQuery.data.length === 0 ? (
        <EmptyState
          icon={Factory}
          title="No hay lotes de fabricación"
          description="Registra el primer lote de concentrado a partir de una fórmula."
          action={
            <ButtonLink to="/fabricacion/nuevo">
              <Plus className="h-4 w-4" aria-hidden="true" />
              Registrar lote
            </ButtonLink>
          }
        />
      ) : null}

      {batchesQuery.data && batchesQuery.data.length > 0 ? (
        <div className="space-y-3 md:hidden">
          {batchesQuery.data.map((batch) => (
            <Link
              key={batch.id}
              to={`/fabricacion/${batch.id}`}
              className="block rounded-xl border border-[#E2E8E3] bg-white p-4 shadow-sm transition hover:border-[#B9CDBF]"
            >
              <div className="flex items-start justify-between gap-3">
                <p className="font-semibold">{batch.batch_code}</p>
                <span
                  className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                    batch.status === "posted"
                      ? "bg-[#E5F0E8] text-[#174B3A]"
                      : "bg-[#FBEAEA] text-[#9B2C2C]"
                  }`}
                >
                  {batch.status === "posted" ? "Registrado" : "Anulado"}
                </span>
              </div>
              <p className="mt-2 text-sm text-[#526157]">
                {formatDateTime(batch.produced_at)} · {batch.feed_product_name ?? "—"}
              </p>
              <p className="text-sm text-[#526157]">
                Producido: {formatKg(batch.actual_quantity_kg)}
              </p>
              <p className="text-sm font-medium">
                Costo/saco 100 lb: {formatMoney(batch.cost_per_100lb_bag)}
              </p>
            </Link>
          ))}
        </div>
      ) : null}

      {batchesQuery.data && batchesQuery.data.length > 0 ? (
        <Card className="hidden overflow-hidden p-0 md:block">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
              <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                <tr>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Lote
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Fecha
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Producto
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Producido
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Costo total
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Costo / kg
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Costo / saco 100 lb
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Estado
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF1EE]">
                {batchesQuery.data.map((batch) => (
                  <tr key={batch.id} className="transition hover:bg-[#FAFBFA]">
                    <td className="px-4 py-3 font-semibold">
                      <Link
                        className="text-[#174B3A] hover:underline"
                        to={`/fabricacion/${batch.id}`}
                      >
                        {batch.batch_code}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-[#526157]">
                      {formatDateTime(batch.produced_at)}
                    </td>
                    <td className="px-4 py-3 text-[#526157]">{batch.feed_product_name ?? "—"}</td>
                    <td className="px-4 py-3 text-[#526157]">
                      {formatKg(batch.actual_quantity_kg)}
                    </td>
                    <td className="px-4 py-3 font-medium">{formatMoney(batch.total_cost)}</td>
                    <td className="px-4 py-3 text-[#526157]">{formatMoney(batch.cost_per_kg)}</td>
                    <td className="px-4 py-3 font-medium">
                      {formatMoney(batch.cost_per_100lb_bag)}
                    </td>
                    <td className="px-4 py-3 text-[#526157]">
                      {batch.status === "posted" ? "Registrado" : "Anulado"}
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
