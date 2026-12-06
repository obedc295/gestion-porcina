import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Plus, Save, Trash2 } from "lucide-react"
import { useState, type FormEvent } from "react"
import { Link, useNavigate } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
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
import { useToast } from "../components/Toast"
import { formatKg } from "../lib/utils"

interface LineDraft {
  key: number
  ingredient_id: string
  quantity_kg: string
}

function emptyLine(key: number): LineDraft {
  return { key, ingredient_id: "", quantity_kg: "" }
}

export function RecipeFormPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const toast = useToast()

  const [name, setName] = useState("")
  const [stageId, setStageId] = useState("")
  const [description, setDescription] = useState("")
  const [batchBasisKg, setBatchBasisKg] = useState("100")
  const [targetWeight, setTargetWeight] = useState("100")
  const [lines, setLines] = useState<LineDraft[]>([emptyLine(1), emptyLine(2)])
  const [nextKey, setNextKey] = useState(3)
  const [error, setError] = useState<string | null>(null)

  const ingredientsQuery = useQuery({
    queryKey: ["ingredients"],
    queryFn: api.listIngredients,
  })
  const stagesQuery = useQuery({
    queryKey: ["stages"],
    queryFn: api.listStages,
  })

  const createMutation = useMutation({
    mutationFn: () =>
      api.createRecipe({
        name: name.trim(),
        stage_id: stageId || null,
        description: description.trim() || null,
        batch_basis_kg: batchBasisKg,
        target_batch_weight_kg: targetWeight,
        is_active: true,
        initial_lines: lines.map((line) => ({
          ingredient_id: line.ingredient_id,
          quantity_kg: line.quantity_kg,
        })),
      }),
    onSuccess: (recipe) => {
      void queryClient.invalidateQueries({ queryKey: ["recipes"] })
      toast.success(`Fórmula “${recipe.name}” creada correctamente.`)
      navigate(`/formulas/${recipe.id}`, { replace: true })
    },
    onError: (err) => setError(apiErrorMessage(err)),
  })

  function updateLine(key: number, patch: Partial<LineDraft>) {
    setLines((current) => current.map((line) => (line.key === key ? { ...line, ...patch } : line)))
  }

  const linesTotal = lines.reduce((sum, line) => sum + (Number(line.quantity_kg) || 0), 0)
  const target = Number(targetWeight) || 0
  const difference = linesTotal - target
  const weightWarning = Math.abs(difference) > 0.0001

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    if (!name.trim()) {
      setError("Escribe el nombre de la fórmula.")
      return
    }
    if (lines.some((line) => !line.ingredient_id || !(Number(line.quantity_kg) > 0))) {
      setError("Completa el ingrediente y la cantidad de cada línea.")
      return
    }
    createMutation.mutate()
  }

  if (ingredientsQuery.isPending || stagesQuery.isPending) {
    return <PageSpinner label="Cargando formulario…" />
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <BackLink />
      <PageHeader
        title="Nueva fórmula"
        subtitle="Define el peso objetivo del lote y las cantidades de cada ingrediente en kg."
      />

      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        {error ? <ErrorState message={error} /> : null}

        <Card className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Nombre" htmlFor="name" required>
              <Input
                id="name"
                autoComplete="off"
                placeholder="Ej. Fórmula Inicio"
                value={name}
                onChange={(event) => setName(event.target.value)}
              />
            </Field>

            <Field label="Etapa" htmlFor="stage" hint="Opcional. Vincula la fórmula a una etapa.">
              <Select
                id="stage"
                value={stageId}
                onChange={(event) => setStageId(event.target.value)}
              >
                <option value="">Sin etapa</option>
                {stagesQuery.data?.map((stage) => (
                  <option key={stage.id} value={stage.id}>
                    {stage.name}
                  </option>
                ))}
              </Select>
            </Field>

            <Field
              label="Peso base (kg)"
              htmlFor="batch_basis"
              required
              hint="Base de referencia de la receta."
            >
              <Input
                id="batch_basis"
                type="number"
                min="0"
                step="0.0001"
                value={batchBasisKg}
                onChange={(event) => setBatchBasisKg(event.target.value)}
              />
            </Field>

            <Field
              label="Peso objetivo del lote (kg)"
              htmlFor="target_weight"
              required
              hint="La suma de las líneas debe coincidir con este peso."
            >
              <Input
                id="target_weight"
                type="number"
                min="0"
                step="0.0001"
                value={targetWeight}
                onChange={(event) => setTargetWeight(event.target.value)}
              />
            </Field>
          </div>

          <Field label="Descripción" htmlFor="description">
            <Textarea
              id="description"
              placeholder="Observaciones opcionales"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
            />
          </Field>
        </Card>

        <Card className="space-y-4">
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-lg font-semibold">Ingredientes</h2>
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setLines((current) => [...current, emptyLine(nextKey)])
                setNextKey((key) => key + 1)
              }}
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              Agregar ingrediente
            </Button>
          </div>

          <div className="space-y-3">
            {lines.map((line, index) => (
              <div
                key={line.key}
                className="grid gap-3 rounded-xl border border-[#E2E8E3] bg-[#FBFCFB] p-4 sm:grid-cols-[1fr_10rem_auto]"
              >
                <Field label={`Ingrediente ${index + 1}`} htmlFor={`ingredient-${line.key}`}>
                  <Select
                    id={`ingredient-${line.key}`}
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

                <Field label="Cantidad (kg)" htmlFor={`quantity-${line.key}`}>
                  <Input
                    id={`quantity-${line.key}`}
                    type="number"
                    min="0"
                    step="0.0001"
                    value={line.quantity_kg}
                    onChange={(event) => updateLine(line.key, { quantity_kg: event.target.value })}
                  />
                </Field>

                <div className="flex items-end">
                  {lines.length > 2 ? (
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
          </div>

          <div
            className={`rounded-xl p-4 text-sm ${
              weightWarning ? "bg-[#FFF6E5] text-[#8A6D1D]" : "bg-[#E5F0E8] text-[#174B3A]"
            }`}
          >
            <p>
              Suma de líneas: <strong>{formatKg(linesTotal)}</strong> · Peso objetivo:{" "}
              <strong>{formatKg(targetWeight)}</strong>
            </p>
            {weightWarning ? (
              <p className="mt-1">
                Advertencia: la diferencia es de {formatKg(difference)}. El sistema guardará la
                fórmula y mostrará la alerta; no modificará tus cantidades.
              </p>
            ) : (
              <p className="mt-1">La suma coincide con el peso objetivo.</p>
            )}
          </div>
        </Card>

        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <ButtonLink to="/formulas" variant="secondary" className="w-full sm:w-auto">
            Cancelar
          </ButtonLink>
          <Button type="submit" disabled={createMutation.isPending} className="w-full sm:w-auto">
            <Save className="h-4 w-4" aria-hidden="true" />
            {createMutation.isPending ? "Guardando…" : "Crear fórmula"}
          </Button>
        </div>
      </form>
    </div>
  )
}

function BackLink() {
  return (
    <Link
      to="/formulas"
      className="inline-flex min-h-10 items-center gap-2 text-sm font-medium text-[#174B3A] hover:underline"
    >
      <ArrowLeft className="h-4 w-4" aria-hidden="true" />
      Volver al listado
    </Link>
  )
}
