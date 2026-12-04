import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Check, Pencil, Plus, X } from "lucide-react"
import { useState } from "react"

import { api, apiErrorMessage } from "../lib/api"
import { COST_BEHAVIOR_LABELS } from "../types/expense"
import type { CostBehavior, ExpenseCategory } from "../types/expense"
import { Button, Card, ErrorState, Field, Input, Select } from "../components/ui"

const BEHAVIOR_OPTIONS = Object.entries(COST_BEHAVIOR_LABELS) as [
  CostBehavior,
  (typeof COST_BEHAVIOR_LABELS)[CostBehavior],
][]

export function ExpenseCategoryManager() {
  const queryClient = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [name, setName] = useState("")
  const [behavior, setBehavior] = useState<CostBehavior>("shared_farm")
  const [error, setError] = useState<string | null>(null)

  const categoriesQuery = useQuery({
    queryKey: ["expense-categories"],
    queryFn: () => api.listExpenseCategories(true),
  })

  function resetForm() {
    setShowForm(false)
    setEditingId(null)
    setName("")
    setBehavior("shared_farm")
    setError(null)
  }

  function startEdit(category: ExpenseCategory) {
    setEditingId(category.id)
    setName(category.name)
    setBehavior(category.cost_behavior)
    setShowForm(true)
    setError(null)
  }

  const saveMutation = useMutation({
    mutationFn: () => {
      if (editingId) {
        return api.updateExpenseCategory(editingId, {
          name: name.trim(),
          cost_behavior: behavior,
        })
      }
      return api.createExpenseCategory({ name: name.trim(), cost_behavior: behavior })
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["expense-categories"] })
      resetForm()
    },
    onError: (err) => setError(apiErrorMessage(err)),
  })

  const toggleMutation = useMutation({
    mutationFn: (category: ExpenseCategory) =>
      api.updateExpenseCategory(category.id, { is_active: !category.is_active }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["expense-categories"] })
    },
    onError: (err) => setError(apiErrorMessage(err)),
  })

  const categories = categoriesQuery.data ?? []

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">Categorías de gasto</h2>
          <p className="text-sm text-[#66736A]">
            Definen el comportamiento del costo (directo, compartido, inventario u otro).
          </p>
        </div>
        {showForm ? null : (
          <Button
            variant="secondary"
            onClick={() => {
              resetForm()
              setShowForm(true)
            }}
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            Nueva categoría
          </Button>
        )}
      </div>

      {error ? <ErrorState message={error} /> : null}
      {categoriesQuery.isError ? (
        <ErrorState message={apiErrorMessage(categoriesQuery.error)} />
      ) : null}

      {showForm ? (
        <form
          className="space-y-4 rounded-xl border border-[#E2E8E3] bg-[#FBFCFB] p-4"
          onSubmit={(event) => {
            event.preventDefault()
            setError(null)
            if (!name.trim()) {
              setError("Escribe el nombre de la categoría.")
              return
            }
            saveMutation.mutate()
          }}
        >
          <h3 className="text-sm font-semibold text-[#34443A]">
            {editingId ? "Editar categoría" : "Nueva categoría"}
          </h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Nombre" htmlFor="category_name" required>
              <Input
                id="category_name"
                autoComplete="off"
                placeholder="Ej. Medicinas"
                value={name}
                onChange={(event) => setName(event.target.value)}
                required
              />
            </Field>
            <Field
              label="Comportamiento del costo"
              htmlFor="category_behavior"
              required
              hint="Directo requiere cerdo en el gasto."
            >
              <Select
                id="category_behavior"
                value={behavior}
                onChange={(event) => setBehavior(event.target.value as CostBehavior)}
              >
                {BEHAVIOR_OPTIONS.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={saveMutation.isPending}>
              <Check className="h-4 w-4" aria-hidden="true" />
              {saveMutation.isPending ? "Guardando…" : "Guardar"}
            </Button>
            <Button type="button" variant="ghost" onClick={resetForm}>
              <X className="h-4 w-4" aria-hidden="true" />
              Cancelar
            </Button>
          </div>
        </form>
      ) : null}

      {categories.length === 0 && !categoriesQuery.isPending ? (
        <p className="text-sm text-[#66736A]">
          No hay categorías todavía. Crea al menos una para registrar gastos.
        </p>
      ) : null}

      {categories.length > 0 ? (
        <ul className="divide-y divide-[#EEF1EE]">
          {categories.map((category) => (
            <li
              key={category.id}
              className="flex flex-wrap items-center justify-between gap-3 py-3"
            >
              <div className="min-w-0">
                <p className="truncate text-sm font-medium">
                  {category.name}
                  {category.is_active ? null : (
                    <span className="ml-2 rounded-full bg-[#EEF0F0] px-2 py-0.5 text-xs text-[#4B565E]">
                      Inactiva
                    </span>
                  )}
                </p>
                <p className="text-xs text-[#66736A]">
                  {COST_BEHAVIOR_LABELS[category.cost_behavior]} · {category.expense_count} gasto
                  {category.expense_count === 1 ? "" : "s"}
                </p>
              </div>
              <div className="flex gap-1">
                <Button
                  variant="ghost"
                  className="min-h-9 px-2"
                  aria-label={`Editar ${category.name}`}
                  onClick={() => startEdit(category)}
                >
                  <Pencil className="h-4 w-4" aria-hidden="true" />
                </Button>
                <Button
                  variant="ghost"
                  className="min-h-9 px-2"
                  aria-label={
                    category.is_active ? `Desactivar ${category.name}` : `Activar ${category.name}`
                  }
                  disabled={toggleMutation.isPending}
                  onClick={() => toggleMutation.mutate(category)}
                >
                  {category.is_active ? (
                    <X className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <Check className="h-4 w-4" aria-hidden="true" />
                  )}
                </Button>
              </div>
            </li>
          ))}
        </ul>
      ) : null}
    </Card>
  )
}
