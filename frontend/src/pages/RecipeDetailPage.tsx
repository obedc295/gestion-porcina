import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, History, Plus, Save, Trash2 } from "lucide-react"
import { useState, type FormEvent } from "react"
import { Link, useParams } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatDate, formatKg, formatMoney, formatPercent, todayInputValue } from "../lib/utils"
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Input,
  PageHeader,
  PageSpinner,
  Select,
} from "../components/ui"

interface LineDraft {
  key: number
  ingredient_id: string
  quantity_kg: string
}

export function RecipeDetailPage() {
  const { id } = useParams<{ id: string }>()
  const queryClient = useQueryClient()

  const [showVersionForm, setShowVersionForm] = useState(false)
  const [validFrom, setValidFrom] = useState(todayInputValue())
  const [versionNotes, setVersionNotes] = useState("")
  const [lines, setLines] = useState<LineDraft[]>([])
  const [nextKey, setNextKey] = useState(1)
  const [formError, setFormError] = useState<string | null>(null)

  const recipeQuery = useQuery({
    queryKey: ["recipe", id],
    queryFn: () => api.getRecipe(id as string),
    enabled: Boolean(id),
  })

  const versionsQuery = useQuery({
    queryKey: ["recipe-versions", id],
    queryFn: () => api.listRecipeVersions(id as string),
    enabled: Boolean(id),
  })

  const ingredientsQuery = useQuery({
    queryKey: ["ingredients"],
    queryFn: api.listIngredients,
  })

  const activeVersion = recipeQuery.data?.active_version

  const estimateQuery = useQuery({
    queryKey: ["recipe-cost-estimate", id, activeVersion?.id],
    queryFn: () => api.getRecipeCostEstimate(id as string, activeVersion?.id as string),
    enabled: Boolean(id && activeVersion),
  })

  const createVersionMutation = useMutation({
    mutationFn: () =>
      api.createRecipeVersion(id as string, {
        valid_from: validFrom,
        notes: versionNotes.trim() || null,
        activate: true,
        lines: lines.map((line) => ({
          ingredient_id: line.ingredient_id,
          quantity_kg: line.quantity_kg,
        })),
      }),
    onSuccess: (version) => {
      void queryClient.invalidateQueries({ queryKey: ["recipe", id] })
      void queryClient.invalidateQueries({ queryKey: ["recipe-versions", id] })
      void queryClient.invalidateQueries({ queryKey: ["recipe-cost-estimate"] })
      void queryClient.invalidateQueries({ queryKey: ["recipes"] })
      setShowVersionForm(false)
      setVersionNotes("")
      setLines([])
      setFormError(null)
      void version
    },
    onError: (error) => setFormError(apiErrorMessage(error)),
  })

  function startNewVersion() {
    const current = recipeQuery.data?.active_version
    const seed: LineDraft[] = (current?.lines ?? []).map((line, index) => ({
      key: index + 1,
      ingredient_id: line.ingredient_id,
      quantity_kg: line.quantity_kg,
    }))
    setLines(seed.length > 0 ? seed : [{ key: 1, ingredient_id: "", quantity_kg: "" }])
    setNextKey(seed.length + 1)
    setValidFrom(todayInputValue())
    setVersionNotes("")
    setFormError(null)
    setShowVersionForm(true)
  }

  function updateLine(key: number, patch: Partial<LineDraft>) {
    setLines((current) => current.map((line) => (line.key === key ? { ...line, ...patch } : line)))
  }

  const linesTotal = lines.reduce((sum, line) => sum + (Number(line.quantity_kg) || 0), 0)
  const target = Number(recipeQuery.data?.target_batch_weight_kg ?? 0)
  const weightWarning = Math.abs(linesTotal - target) > 0.0001

  function handleVersionSubmit(event: FormEvent) {
    event.preventDefault()
    setFormError(null)
    if (lines.some((line) => !line.ingredient_id || !(Number(line.quantity_kg) > 0))) {
      setFormError("Completa el ingrediente y la cantidad de cada línea.")
      return
    }
    createVersionMutation.mutate()
  }

  if (recipeQuery.isPending) return <PageSpinner label="Cargando fórmula…" />
  if (recipeQuery.isError || !recipeQuery.data) {
    return <ErrorState message={apiErrorMessage(recipeQuery.error)} />
  }

  const recipe = recipeQuery.data

  return (
    <div className="space-y-5">
      <Link
        to="/formulas"
        className="inline-flex min-h-10 items-center gap-2 text-sm font-medium text-[#174B3A] hover:underline"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Volver al listado
      </Link>

      <PageHeader
        title={recipe.name}
        subtitle={`Peso objetivo: ${formatKg(recipe.target_batch_weight_kg)} · Versión activa: ${
          recipe.active_version ? `v${recipe.active_version.version_number}` : "ninguna"
        }`}
        actions={
          !showVersionForm ? (
            <Button onClick={startNewVersion}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Nueva versión
            </Button>
          ) : null
        }
      />

      {recipe.weight_warning ? (
        <Card className="border-[#F0E2C0] bg-[#FFF6E5]">
          <p className="text-sm text-[#8A6D1D]">
            Advertencia: las líneas de la versión activa suman {formatKg(recipe.lines_total_kg)}{" "}
            frente al peso objetivo de {formatKg(recipe.target_batch_weight_kg)}. Revisa la fórmula
            antes de fabricar.
          </p>
        </Card>
      ) : null}

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Costo actual de la fórmula</h2>
        <p className="text-sm text-[#66736A]">
          Estimado con el costo de inventario vigente (promedio ponderado móvil). Al fabricar, el
          costo se congela en el lote.
        </p>

        {estimateQuery.isPending ? <PageSpinner label="Calculando costo…" /> : null}
        {estimateQuery.isError ? (
          <ErrorState message={apiErrorMessage(estimateQuery.error)} />
        ) : null}

        {estimateQuery.data ? (
          <>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
                <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Ingrediente
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Cantidad
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Costo / kg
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
                  {estimateQuery.data.lines.map((line) => (
                    <tr key={line.ingredient_id} className="transition hover:bg-[#FAFBFA]">
                      <td className="px-4 py-3 font-semibold">{line.ingredient_name}</td>
                      <td className="px-4 py-3 text-[#526157]">{formatKg(line.quantity_kg)}</td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatMoney(line.unit_cost_per_kg)}
                      </td>
                      <td className="px-4 py-3 font-medium">{formatMoney(line.line_cost)}</td>
                      <td className="px-4 py-3 text-[#526157]">
                        {formatPercent(line.share_percent)}
                      </td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr className="bg-[#F1F5F2]">
                    <td colSpan={3} className="px-4 py-3 font-semibold">
                      Costo total de ingredientes
                    </td>
                    <td className="px-4 py-3 font-semibold">
                      {formatMoney(estimateQuery.data.ingredient_cost_total)}
                    </td>
                    <td />
                  </tr>
                </tfoot>
              </table>
            </div>
            <p className="text-xs text-[#66736A]">
              Calculado el {formatDate(String(estimateQuery.data.computed_at).slice(0, 10))}.
            </p>
          </>
        ) : null}
      </Card>

      {showVersionForm ? (
        <form onSubmit={handleVersionSubmit} className="space-y-5" noValidate>
          <Card className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">Nueva versión de la fórmula</h2>
              <Button type="button" variant="ghost" onClick={() => setShowVersionForm(false)}>
                Cancelar
              </Button>
            </div>
            <p className="text-sm text-[#66736A]">
              La versión actual se conservará en el historial como archivada.
            </p>

            {formError ? <ErrorState message={formError} /> : null}

            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Vigente desde" htmlFor="valid_from" required>
                <Input
                  id="valid_from"
                  type="date"
                  value={validFrom}
                  onChange={(event) => setValidFrom(event.target.value)}
                />
              </Field>
              <Field label="Notas del cambio" htmlFor="version_notes">
                <Input
                  id="version_notes"
                  placeholder="Ej. Ajuste de proteína"
                  value={versionNotes}
                  onChange={(event) => setVersionNotes(event.target.value)}
                />
              </Field>
            </div>

            <div className="space-y-3">
              {lines.map((line, index) => (
                <div
                  key={line.key}
                  className="grid gap-3 rounded-xl border border-[#E2E8E3] bg-[#FBFCFB] p-4 sm:grid-cols-[1fr_10rem_auto]"
                >
                  <Field label={`Ingrediente ${index + 1}`} htmlFor={`v-ing-${line.key}`}>
                    <Select
                      id={`v-ing-${line.key}`}
                      value={line.ingredient_id}
                      onChange={(event) =>
                        updateLine(line.key, { ingredient_id: event.target.value })
                      }
                    >
                      <option value="">Selecciona…</option>
                      {ingredientsQuery.data
                        ?.filter((ingredient) => ingredient.is_active)
                        .map((ingredient) => (
                          <option key={ingredient.id} value={ingredient.id}>
                            {ingredient.name}
                          </option>
                        ))}
                    </Select>
                  </Field>
                  <Field label="Cantidad (kg)" htmlFor={`v-qty-${line.key}`}>
                    <Input
                      id={`v-qty-${line.key}`}
                      type="number"
                      min="0"
                      step="0.0001"
                      value={line.quantity_kg}
                      onChange={(event) =>
                        updateLine(line.key, { quantity_kg: event.target.value })
                      }
                    />
                  </Field>
                  <div className="flex items-end">
                    {lines.length > 1 ? (
                      <Button
                        type="button"
                        variant="ghost"
                        onClick={() =>
                          setLines((current) => current.filter((l) => l.key !== line.key))
                        }
                        aria-label={`Quitar ingrediente ${index + 1}`}
                      >
                        <Trash2 className="h-4 w-4" aria-hidden="true" />
                      </Button>
                    ) : null}
                  </div>
                </div>
              ))}
              <Button
                type="button"
                variant="secondary"
                onClick={() => {
                  setLines((current) => [
                    ...current,
                    { key: nextKey, ingredient_id: "", quantity_kg: "" },
                  ])
                  setNextKey((key) => key + 1)
                }}
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                Agregar ingrediente
              </Button>
            </div>

            <div
              className={`rounded-xl p-4 text-sm ${
                weightWarning ? "bg-[#FFF6E5] text-[#8A6D1D]" : "bg-[#E5F0E8] text-[#174B3A]"
              }`}
            >
              Suma: <strong>{formatKg(linesTotal)}</strong> · Objetivo:{" "}
              <strong>{formatKg(recipe.target_batch_weight_kg)}</strong>
              {weightWarning ? " — no coincide; se guardará con advertencia." : ""}
            </div>

            <div className="flex justify-end">
              <Button type="submit" disabled={createVersionMutation.isPending}>
                <Save className="h-4 w-4" aria-hidden="true" />
                {createVersionMutation.isPending ? "Guardando…" : "Guardar versión"}
              </Button>
            </div>
          </Card>
        </form>
      ) : null}

      <Card className="space-y-4">
        <div className="flex items-center gap-2">
          <History className="h-5 w-5 text-[#174B3A]" aria-hidden="true" />
          <h2 className="text-lg font-semibold">Historial de versiones</h2>
        </div>

        {versionsQuery.isPending ? <PageSpinner label="Cargando historial…" /> : null}
        {versionsQuery.isError ? (
          <ErrorState message={apiErrorMessage(versionsQuery.error)} />
        ) : null}

        {versionsQuery.data && versionsQuery.data.length === 0 ? (
          <EmptyState
            icon={History}
            title="Sin versiones"
            description="Crea la primera versión de la fórmula."
          />
        ) : null}

        {versionsQuery.data && versionsQuery.data.length > 0 ? (
          <ul className="divide-y divide-[#EEF1EE]">
            {versionsQuery.data.map((version) => (
              <li
                key={version.id}
                className="flex flex-col gap-2 py-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div>
                  <p className="font-semibold">
                    Versión {version.version_number} ·{" "}
                    <span
                      className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                        version.status === "active"
                          ? "bg-[#E5F0E8] text-[#174B3A]"
                          : version.status === "archived"
                            ? "bg-[#F1F1F1] text-[#66736A]"
                            : "bg-[#FFF6E5] text-[#8A6D1D]"
                      }`}
                    >
                      {version.status === "active"
                        ? "Activa"
                        : version.status === "archived"
                          ? "Archivada"
                          : "Borrador"}
                    </span>
                  </p>
                  <p className="text-sm text-[#66736A]">
                    Desde {formatDate(version.valid_from)}
                    {version.valid_to ? ` hasta ${formatDate(version.valid_to)}` : ""}
                    {version.notes ? ` · ${version.notes}` : ""}
                  </p>
                  <p className="mt-1 text-sm text-[#526157]">
                    {version.lines.length} ingredientes · suma {formatKg(version.lines_total_kg)}
                    {version.weight_warning ? " (con advertencia de peso)" : ""}
                  </p>
                </div>
                <ul className="flex flex-wrap gap-2">
                  {version.lines.map((line) => (
                    <li
                      key={line.ingredient_id}
                      className="rounded-full bg-[#F1F5F2] px-2 py-1 text-xs text-[#34443A]"
                    >
                      {line.ingredient_name ?? "Ingrediente"}: {formatKg(line.quantity_kg)}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        ) : null}
      </Card>
    </div>
  )
}
