import { useQuery } from "@tanstack/react-query"
import { Boxes, Plus } from "lucide-react"
import { Link } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatKg, formatMoney } from "../lib/utils"
import { ButtonLink, Card, EmptyState, ErrorState, PageHeader, PageSpinner } from "../components/ui"

export function IngredientsListPage() {
  const ingredientsQuery = useQuery({
    queryKey: ["ingredients"],
    queryFn: api.listIngredients,
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="Ingredientes"
        subtitle="Catálogo de materias primas con inventario y costo unitario actual."
        actions={
          <ButtonLink to="/ingredientes/nuevo">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Nuevo ingrediente
          </ButtonLink>
        }
      />

      {ingredientsQuery.isPending ? <PageSpinner label="Cargando ingredientes…" /> : null}
      {ingredientsQuery.isError ? (
        <ErrorState message={apiErrorMessage(ingredientsQuery.error)} />
      ) : null}

      {ingredientsQuery.data && ingredientsQuery.data.length === 0 ? (
        <EmptyState
          icon={Boxes}
          title="No hay ingredientes registrados"
          description="Registra el primer ingrediente para poder comprarlo y usarlo en fórmulas."
          action={
            <ButtonLink to="/ingredientes/nuevo">
              <Plus className="h-4 w-4" aria-hidden="true" />
              Registrar ingrediente
            </ButtonLink>
          }
        />
      ) : null}

      {ingredientsQuery.data && ingredientsQuery.data.length > 0 ? (
        <>
          <div className="space-y-3 md:hidden">
            {ingredientsQuery.data.map((ingredient) => (
              <Link
                key={ingredient.id}
                to={`/ingredientes/${ingredient.id}`}
                className="block rounded-xl border border-[#E2E8E3] bg-white p-4 shadow-sm transition hover:border-[#B9CDBF]"
              >
                <div className="flex items-start justify-between gap-3">
                  <p className="text-lg font-semibold">{ingredient.name}</p>
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                      ingredient.is_active
                        ? "bg-[#E5F0E8] text-[#174B3A]"
                        : "bg-[#F1F1F1] text-[#66736A]"
                    }`}
                  >
                    {ingredient.is_active ? "Activo" : "Inactivo"}
                  </span>
                </div>
                <p className="mt-2 text-sm text-[#526157]">
                  Inventario: {formatKg(ingredient.current_stock_kg)}
                </p>
                <p className="text-sm text-[#526157]">
                  Costo actual: {formatMoney(ingredient.unit_cost_hnl)} / kg
                </p>
              </Link>
            ))}
          </div>

          <Card className="hidden overflow-hidden p-0 md:block">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
                <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Ingrediente
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Categoría
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Inventario
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Costo unitario
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Estado
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF1EE]">
                  {ingredientsQuery.data.map((ingredient) => (
                    <tr key={ingredient.id} className="transition hover:bg-[#FAFBFA]">
                      <td className="px-4 py-3 font-semibold">
                        <Link
                          className="text-[#174B3A] hover:underline"
                          to={`/ingredientes/${ingredient.id}`}
                        >
                          {ingredient.name}
                        </Link>
                      </td>
                      <td className="px-4 py-3 text-[#526157]">{ingredient.category ?? "—"}</td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatKg(ingredient.current_stock_kg)}
                      </td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatMoney(ingredient.unit_cost_hnl)} / kg
                      </td>
                      <td className="px-4 py-3 text-[#526157]">
                        {ingredient.is_active ? "Activo" : "Inactivo"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      ) : null}
    </div>
  )
}
