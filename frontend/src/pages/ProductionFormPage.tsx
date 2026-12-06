import { useMutation, useQuery } from "@tanstack/react-query"
import { ArrowLeft, Factory, Save } from "lucide-react"
import { useMemo, useState, type FormEvent } from "react"
import { Link, useNavigate } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatKg, formatMoney, newIdempotencyKey, todayInputValue } from "../lib/utils"
import { useToast } from "../components/Toast"
import {
  Button,
  ButtonLink,
  Card,
  ErrorState,
  Field,
  Input,
  PageHeader,
  PageSpinner,
  Select,
  Textarea,
} from "../components/ui"

export function ProductionFormPage() {
  const navigate = useNavigate()
  const toast = useToast()

  const [recipeId, setRecipeId] = useState("")
  const [feedProductId, setFeedProductId] = useState("")
  const [producedDate, setProducedDate] = useState(todayInputValue())
  const [targetQuantity, setTargetQuantity] = useState("")
  const [actualQuantity, setActualQuantity] = useState("")
  const [overhead, setOverhead] = useState("0")
  const [notes, setNotes] = useState("")
  const [idempotencyKey] = useState(() => newIdempotencyKey())
  const [error, setError] = useState<string | null>(null)

  const recipesQuery = useQuery({ queryKey: ["recipes"], queryFn: api.listRecipes })
  const productsQuery = useQuery({
    queryKey: ["feed-products"],
    queryFn: api.listFeedProducts,
  })

  const selectedRecipe = recipesQuery.data?.find((recipe) => recipe.id === recipeId)
  const activeVersion = selectedRecipe?.active_version ?? null

  const estimateQuery = useQuery({
    queryKey: ["recipe-cost-estimate", recipeId, activeVersion?.id],
    queryFn: () => api.getRecipeCostEstimate(recipeId, activeVersion?.id as string),
    enabled: Boolean(recipeId && activeVersion),
  })

  const recipeTarget = Number(selectedRecipe?.target_batch_weight_kg ?? 0)
  const target = Number(targetQuantity) || recipeTarget
  const scale = recipeTarget > 0 ? target / recipeTarget : 1

  const preview = useMemo(() => {
    const data = estimateQuery.data
    if (!data) return { lines: [] as Array<Record<string, string>>, total: 0 }
    return {
      lines: data.lines.map((line) => ({
        id: line.ingredient_id,
        name: line.ingredient_name,
        quantity: formatKg(String(Number(line.quantity_kg) * scale)),
        unitCost: formatMoney(line.unit_cost_per_kg),
        lineCost: formatMoney(String(Number(line.line_cost) * scale)),
      })),
      total: Number(data.ingredient_cost_total) * scale,
    }
  }, [estimateQuery.data, scale])

  function handleRecipeChange(value: string) {
    setRecipeId(value)
    const recipe = recipesQuery.data?.find((item) => item.id === value)
    if (recipe) {
      setTargetQuantity(recipe.target_batch_weight_kg)
      setError(null)
    }
  }

  const createMutation = useMutation({
    mutationFn: () =>
      api.createProductionBatch({
        produced_at: new Date(`${producedDate}T12:00:00-06:00`).toISOString(),
        feed_product_id: feedProductId,
        recipe_version_id: activeVersion?.id as string,
        actual_quantity_kg: actualQuantity,
        target_quantity_kg: targetQuantity || null,
        manufacturing_overhead_total: overhead.trim() || "0",
        notes: notes.trim() || null,
        idempotency_key: idempotencyKey,
      }),
    onSuccess: (batch) => {
      toast.success(`Lote ${batch.batch_code} fabricado correctamente.`)
      void navigate(`/fabricacion/${batch.id}`, { replace: true })
    },
    onError: (err) => setError(apiErrorMessage(err)),
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    if (!recipeId) return setError("Selecciona la fórmula del lote.")
    if (!activeVersion) return setError("La fórmula seleccionada no tiene versión activa.")
    if (!feedProductId) return setError("Selecciona el producto de concentrado a fabricar.")
    if (!(Number(actualQuantity) > 0)) {
      return setError("La cantidad real producida debe ser mayor que cero.")
    }
    createMutation.mutate()
  }

  if (recipesQuery.isPending || productsQuery.isPending) {
    return <PageSpinner label="Cargando formulario…" />
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <BackLink />
      <PageHeader
        title="Registrar lote de fabricación"
        subtitle="El costo se calcula con el inventario vigente al fabricar y queda congelado en el lote."
      />

      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        {error ? <ErrorState message={error} /> : null}
        {productsQuery.data && productsQuery.data.length === 0 ? (
          <ErrorState message="Primero crea un producto de concentrado en el listado de fabricación." />
        ) : null}

        <Card className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Fórmula" htmlFor="recipe" required>
              <Select
                id="recipe"
                value={recipeId}
                onChange={(event) => handleRecipeChange(event.target.value)}
              >
                <option value="">Selecciona…</option>
                {recipesQuery.data?.map((recipe) => (
                  <option key={recipe.id} value={recipe.id}>
                    {recipe.name}
                    {recipe.active_version ? ` (v${recipe.active_version.version_number})` : ""}
                  </option>
                ))}
              </Select>
            </Field>

            <Field label="Producto" htmlFor="feed_product" required>
              <Select
                id="feed_product"
                value={feedProductId}
                onChange={(event) => setFeedProductId(event.target.value)}
              >
                <option value="">Selecciona…</option>
                {productsQuery.data?.map((product) => (
                  <option key={product.id} value={product.id}>
                    {product.name}
                  </option>
                ))}
              </Select>
            </Field>

            <Field label="Fecha de fabricación" htmlFor="produced_date" required>
              <Input
                id="produced_date"
                type="date"
                value={producedDate}
                onChange={(event) => setProducedDate(event.target.value)}
              />
            </Field>

            <Field
              label="Cantidad real producida (kg)"
              htmlFor="actual_quantity"
              required
              hint="Si difiere del objetivo (merma), el costo se calcula sobre esta cantidad."
            >
              <Input
                id="actual_quantity"
                type="number"
                min="0"
                step="0.0001"
                value={actualQuantity}
                onChange={(event) => setActualQuantity(event.target.value)}
              />
            </Field>

            <Field
              label="Cantidad objetivo (kg)"
              htmlFor="target_quantity"
              hint={
                selectedRecipe
                  ? `Predeterminado: ${selectedRecipe.target_batch_weight_kg} kg (peso de la fórmula).`
                  : "Se llena al elegir la fórmula."
              }
            >
              <Input
                id="target_quantity"
                type="number"
                min="0"
                step="0.0001"
                value={targetQuantity}
                onChange={(event) => setTargetQuantity(event.target.value)}
                disabled={!recipeId}
              />
            </Field>

            <Field
              label="Costos indirectos del lote (HNL)"
              htmlFor="overhead"
              hint="Solo si se registran explícitamente para este lote."
            >
              <Input
                id="overhead"
                type="number"
                min="0"
                step="0.01"
                value={overhead}
                onChange={(event) => setOverhead(event.target.value)}
              />
            </Field>
          </div>

          <Field label="Notas" htmlFor="notes">
            <Textarea
              id="notes"
              placeholder="Observaciones opcionales"
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
            />
          </Field>
        </Card>

        {activeVersion ? (
          <Card className="space-y-4">
            <div className="flex items-center gap-2">
              <Factory className="h-5 w-5 text-[#174B3A]" aria-hidden="true" />
              <h2 className="text-lg font-semibold">
                Ingredientes del lote (v{activeVersion.version_number})
              </h2>
            </div>

            {estimateQuery.isPending ? (
              <p className="text-sm text-[#66736A]">Calculando costo estimado…</p>
            ) : null}

            {preview.lines.length > 0 ? (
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
                          Costo estimado
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#EEF1EE]">
                      {preview.lines.map((line) => (
                        <tr key={line.id}>
                          <td className="px-4 py-3 font-medium">{line.name}</td>
                          <td className="px-4 py-3 text-[#526157]">{line.quantity}</td>
                          <td className="px-4 py-3 text-[#526157]">{line.unitCost}</td>
                          <td className="px-4 py-3 font-medium">{line.lineCost}</td>
                        </tr>
                      ))}
                    </tbody>
                    <tfoot>
                      <tr className="bg-[#F1F5F2]">
                        <td colSpan={3} className="px-4 py-3 font-semibold">
                          Costo de ingredientes estimado
                        </td>
                        <td className="px-4 py-3 font-semibold">{formatMoney(preview.total)}</td>
                      </tr>
                    </tfoot>
                  </table>
                </div>
                <p className="text-xs text-[#66736A]">
                  Vista previa con precios de inventario de hoy. El lote guardará los precios
                  vigentes al momento de confirmar.
                </p>
              </>
            ) : null}
          </Card>
        ) : null}

        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <ButtonLink to="/fabricacion" variant="secondary" className="w-full sm:w-auto">
            Cancelar
          </ButtonLink>
          <Button
            type="submit"
            disabled={createMutation.isPending || productsQuery.data?.length === 0}
            className="w-full sm:w-auto"
          >
            <Save className="h-4 w-4" aria-hidden="true" />
            {createMutation.isPending ? "Fabricando…" : "Registrar lote"}
          </Button>
        </div>
      </form>
    </div>
  )
}

function BackLink() {
  return (
    <Link
      to="/fabricacion"
      className="inline-flex min-h-10 items-center gap-2 text-sm font-medium text-[#174B3A] hover:underline"
    >
      <ArrowLeft className="h-4 w-4" aria-hidden="true" />
      Volver al listado
    </Link>
  )
}
