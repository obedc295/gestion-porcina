import { useQuery } from "@tanstack/react-query"
import { FlaskConical, Plus } from "lucide-react"
import { Link } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatKg } from "../lib/utils"
import { ButtonLink, EmptyState, ErrorState, PageHeader, PageSpinner } from "../components/ui"

export function RecipesListPage() {
  const recipesQuery = useQuery({
    queryKey: ["recipes"],
    queryFn: api.listRecipes,
  })

  const stagesQuery = useQuery({
    queryKey: ["stages"],
    queryFn: api.listStages,
  })

  function stageName(stageId: string | null) {
    if (!stageId) return "Sin etapa"
    return stagesQuery.data?.find((stage) => stage.id === stageId)?.name ?? "Etapa"
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Fórmulas de concentrado"
        subtitle="Recetas versionadas por etapa. Editar crea una versión nueva sin perder el historial."
        actions={
          <ButtonLink to="/formulas/nueva">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Nueva fórmula
          </ButtonLink>
        }
      />

      {recipesQuery.isPending ? <PageSpinner label="Cargando fórmulas…" /> : null}
      {recipesQuery.isError ? <ErrorState message={apiErrorMessage(recipesQuery.error)} /> : null}

      {recipesQuery.data && recipesQuery.data.length === 0 ? (
        <EmptyState
          icon={FlaskConical}
          title="No hay fórmulas registradas"
          description="Crea la primera fórmula con sus ingredientes y peso objetivo de lote."
          action={
            <ButtonLink to="/formulas/nueva">
              <Plus className="h-4 w-4" aria-hidden="true" />
              Crear fórmula
            </ButtonLink>
          }
        />
      ) : null}

      {recipesQuery.data && recipesQuery.data.length > 0 ? (
        <div className="grid gap-4 md:grid-cols-2">
          {recipesQuery.data.map((recipe) => (
            <Link
              key={recipe.id}
              to={`/formulas/${recipe.id}`}
              className="block rounded-xl border border-[#E2E8E3] bg-white p-5 shadow-sm transition hover:border-[#B9CDBF]"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-lg font-semibold">{recipe.name}</p>
                  <p className="text-sm text-[#66736A]">{stageName(recipe.stage_id)}</p>
                </div>
                <span className="rounded-full bg-[#E5F0E8] px-2 py-0.5 text-xs font-medium text-[#174B3A]">
                  v{recipe.latest_version_number || "—"}
                </span>
              </div>

              <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
                <div>
                  <dt className="text-[#66736A]">Peso objetivo</dt>
                  <dd className="font-medium">{formatKg(recipe.target_batch_weight_kg)}</dd>
                </div>
                <div>
                  <dt className="text-[#66736A]">Versión activa</dt>
                  <dd className="font-medium">
                    {recipe.active_version ? `v${recipe.active_version.version_number}` : "Ninguna"}
                  </dd>
                </div>
              </dl>

              {recipe.weight_warning ? (
                <p className="mt-3 rounded-lg bg-[#FFF6E5] px-3 py-2 text-xs text-[#8A6D1D]">
                  Advertencia: las líneas suman {formatKg(recipe.lines_total_kg)} frente al peso
                  objetivo de {formatKg(recipe.target_batch_weight_kg)}.
                </p>
              ) : null}
            </Link>
          ))}
        </div>
      ) : null}
    </div>
  )
}
