import { useMutation, useQuery } from "@tanstack/react-query"
import { ChevronLeft, ChevronRight, Search, Wheat } from "lucide-react"
import { useMemo, useState, type FormEvent } from "react"
import { useNavigate } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatKg, newIdempotencyKey, todayInputValue } from "../lib/utils"
import { purposeLabel } from "../lib/animal-options"
import { splitEqually, sumValues, toKilograms, type MassUnit } from "../lib/feeding"
import { useToast } from "../components/Toast"
import {
  Button,
  Card,
  ErrorState,
  Field,
  Input,
  PageHeader,
  PageSpinner,
  Select,
  Textarea,
} from "../components/ui"
import type { ProductionPurpose } from "../types/animal"
import type { FeedingRecordPayload, FeedingSuggestionAnimal } from "../types/feeding"

interface IndividualEntry {
  delivered: string
  leftover: string
}

const STEPS = ["Fecha y cerdos", "Concentrado y cantidades", "Vista previa"] as const

export function FeedingRecordFormPage() {
  const navigate = useNavigate()
  const toast = useToast()
  const [feedingDate, setFeedingDate] = useState(todayInputValue())
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [animalFilter, setAnimalFilter] = useState("")
  const [productId, setProductId] = useState("")
  const [mode, setMode] = useState<"group" | "individual">("group")
  const [unit, setUnit] = useState<MassUnit>("kg")
  const [deliveredInput, setDeliveredInput] = useState("")
  const [leftoverInput, setLeftoverInput] = useState("")
  const [individual, setIndividual] = useState<Record<string, IndividualEntry>>({})
  const [notes, setNotes] = useState("")
  const [formError, setFormError] = useState<string | null>(null)
  const [step, setStep] = useState(1)
  const [idempotencyKey] = useState(() => newIdempotencyKey())

  const animalsQuery = useQuery({
    queryKey: ["animals", "active", "feeding"],
    queryFn: () => api.listAnimals({ status: "active", page: 1, page_size: 100 }),
  })
  const productsQuery = useQuery({
    queryKey: ["feed-products"],
    queryFn: api.listFeedProducts,
  })
  const suggestionsQuery = useQuery({
    queryKey: ["feeding-suggestions", feedingDate],
    queryFn: () => api.getFeedingSuggestions(feedingDate),
  })

  const suggestionByAnimal = useMemo(() => {
    const map = new Map<string, FeedingSuggestionAnimal>()
    for (const item of suggestionsQuery.data?.animals ?? []) map.set(item.animal_id, item)
    return map
  }, [suggestionsQuery.data])

  const animals = animalsQuery.data?.items ?? []
  const selectedAnimals = animals.filter((animal) => selectedIds.includes(animal.id))

  const filterTerm = animalFilter.trim().toLowerCase()
  const visibleAnimals = filterTerm
    ? animals.filter(
        (animal) =>
          animal.code.toLowerCase().includes(filterTerm) ||
          (animal.name ?? "").toLowerCase().includes(filterTerm),
      )
    : animals

  const deliveredKg = Number(deliveredInput) >= 0 ? toKilograms(Number(deliveredInput), unit) : NaN
  const leftoverKg = Number(leftoverInput) >= 0 ? toKilograms(Number(leftoverInput), unit) : NaN
  const previewShares =
    mode === "group" && selectedAnimals.length > 0 && Number.isFinite(deliveredKg)
      ? splitEqually(deliveredKg, selectedAnimals.length)
      : []
  const previewLeftoverShares =
    mode === "group" && selectedAnimals.length > 0 && Number.isFinite(leftoverKg)
      ? splitEqually(leftoverKg, selectedAnimals.length)
      : []

  function toggleAnimal(id: string) {
    setSelectedIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    )
    setIndividual((current) => {
      if (current[id]) {
        const next = { ...current }
        delete next[id]
        return next
      }
      return { ...current, [id]: { delivered: "", leftover: "0" } }
    })
  }

  function validateStep1(): string | null {
    if (!feedingDate) return "Selecciona la fecha."
    if (feedingDate > todayInputValue()) return "La fecha no puede ser futura."
    if (selectedAnimals.length === 0) return "Selecciona al menos un cerdo."
    return null
  }

  function validateStep2(): string | null {
    if (!productId) return "Elige el concentrado utilizado."
    if (mode === "group") {
      if (deliveredInput === "" || Number(deliveredInput) < 0)
        return "Indica la cantidad entregada."
      if (leftoverInput === "" || Number(leftoverInput) < 0)
        return "Indica el sobrante (escribe 0 si no hubo sobrante)."
      if (Number(leftoverInput) > Number(deliveredInput))
        return "El sobrante no puede superar la cantidad entregada."
    } else {
      for (const animal of selectedAnimals) {
        const entry = individual[animal.id]
        if (!entry || entry.delivered === "" || Number(entry.delivered) < 0)
          return `Indica la cantidad entregada para ${animal.code}.`
        if (entry.leftover === "" || Number(entry.leftover) < 0)
          return `Indica el sobrante para ${animal.code} (0 si no hubo).`
        if (Number(entry.leftover) > Number(entry.delivered))
          return `El sobrante de ${animal.code} no puede superar lo entregado.`
      }
    }
    return null
  }

  const createMutation = useMutation({
    mutationFn: (payload: FeedingRecordPayload) => api.createFeedingRecord(payload),
    onSuccess: () => {
      toast.success("Alimentación registrada correctamente.")
      navigate("/alimentacion/historial")
    },
    onError: (error) => setFormError(apiErrorMessage(error)),
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setFormError(null)
    const step1Error = validateStep1()
    if (step1Error) {
      setFormError(step1Error)
      setStep(1)
      return
    }
    const step2Error = validateStep2()
    if (step2Error) {
      setFormError(step2Error)
      setStep(2)
      return
    }

    const payload: FeedingRecordPayload = {
      feeding_date: feedingDate,
      feed_product_id: productId,
      record_mode: mode,
      animals: selectedAnimals.map((animal) => ({ animal_id: animal.id })),
      notes: notes.trim() || null,
      idempotency_key: idempotencyKey,
    }

    if (mode === "group") {
      payload.quantity_delivered_kg = String(
        Math.round(toKilograms(Number(deliveredInput), unit) * 10000) / 10000,
      )
      payload.leftover_kg = String(
        Math.round(toKilograms(Number(leftoverInput), unit) * 10000) / 10000,
      )
    } else {
      payload.animals = selectedAnimals.map((animal) => {
        const entry = individual[animal.id] ?? { delivered: "", leftover: "0" }
        return {
          animal_id: animal.id,
          delivered_kg: String(
            Math.round(toKilograms(Number(entry.delivered), unit) * 10000) / 10000,
          ),
          leftover_kg: String(
            Math.round(toKilograms(Number(entry.leftover), unit) * 10000) / 10000,
          ),
        }
      })
    }

    createMutation.mutate(payload)
  }

  function goToStep(next: number) {
    setFormError(null)
    if (next > step) {
      const error = step === 1 ? validateStep1() : validateStep2()
      if (error) {
        setFormError(error)
        return
      }
    }
    setStep(next)
    window.scrollTo({ top: 0, behavior: "smooth" })
  }

  if (animalsQuery.isLoading || productsQuery.isLoading) {
    return <PageSpinner label="Cargando…" />
  }

  const consumedPreview =
    mode === "group" && Number.isFinite(deliveredKg) && Number.isFinite(leftoverKg)
      ? Math.round((deliveredKg - leftoverKg) * 10000) / 10000
      : 0

  const consumedIndividualPreview = sumValues(
    selectedAnimals.map((animal) => {
      const entry = individual[animal.id]
      if (!entry || entry.delivered === "") return 0
      const delivered = toKilograms(Number(entry.delivered), unit)
      const leftover = entry.leftover === "" ? 0 : toKilograms(Number(entry.leftover), unit)
      return Math.round((delivered - leftover) * 10000) / 10000
    }),
  )

  return (
    <div className="space-y-5">
      <PageHeader
        title="Registrar alimentación"
        subtitle="Registro rápido diario: fecha, cerdos, concentrado y cantidades."
        actions={
          <Button variant="ghost" onClick={() => navigate("/alimentacion/historial")}>
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            Historial
          </Button>
        }
      />

      <ol className="flex gap-2 text-xs font-semibold text-[#66736A]" aria-label="Pasos">
        {STEPS.map((label, index) => {
          const number = index + 1
          const isActive = step === number
          const isDone = step > number
          return (
            <li
              key={label}
              className={`flex-1 rounded-lg px-2 py-2 text-center ${
                isActive
                  ? "bg-[#174B3A] text-white"
                  : isDone
                    ? "bg-[#E5F0E8] text-[#174B3A]"
                    : "bg-[#EDF2EE]"
              }`}
              aria-current={isActive ? "step" : undefined}
            >
              <span className="block">
                {number}. {label}
              </span>
            </li>
          )
        })}
      </ol>

      <form onSubmit={handleSubmit} className="space-y-5">
        {step === 1 ? (
          <Card className="space-y-4">
            <h2 className="font-semibold">1. Fecha y cerdos</h2>

            <Field
              label="Fecha de alimentación"
              htmlFor="feeding_date"
              required
              hint="Hoy por defecto; no se permiten fechas futuras."
            >
              <Input
                id="feeding_date"
                type="date"
                max={todayInputValue()}
                value={feedingDate}
                onChange={(event) => setFeedingDate(event.target.value)}
                required
              />
            </Field>

            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#66736A]"
                aria-hidden="true"
              />
              <Input
                type="search"
                value={animalFilter}
                onChange={(event) => setAnimalFilter(event.target.value)}
                placeholder="Filtrar por identificador o nombre"
                aria-label="Filtrar cerdos"
                className="pl-9"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                variant="secondary"
                onClick={() =>
                  setSelectedIds(
                    filterTerm
                      ? Array.from(new Set([...selectedIds, ...visibleAnimals.map((a) => a.id)]))
                      : animals.map((animal) => animal.id),
                  )
                }
              >
                {filterTerm ? "Seleccionar visibles" : "Seleccionar todos"}
              </Button>
              <Button type="button" variant="ghost" onClick={() => setSelectedIds([])}>
                Limpiar
              </Button>
              <span className="text-sm text-[#66736A]">
                {selectedIds.length} seleccionado(s)
                {filterTerm ? ` · ${visibleAnimals.length} coinciden` : ""}
              </span>
            </div>

            {animalsQuery.isError ? (
              <ErrorState message={apiErrorMessage(animalsQuery.error)} />
            ) : null}

            <ul className="max-h-[55vh] space-y-2 overflow-y-auto pr-1">
              {visibleAnimals.map((animal) => {
                const suggestion = suggestionByAnimal.get(animal.id)
                const checked = selectedIds.includes(animal.id)
                return (
                  <li key={animal.id}>
                    <label
                      className={`flex min-h-14 cursor-pointer items-start gap-3 rounded-lg border p-3 transition ${
                        checked ? "border-[#2F855A] bg-[#F0F7F2]" : "border-[#E2E8E3] bg-white"
                      }`}
                    >
                      <input
                        type="checkbox"
                        className="mt-1 h-5 w-5 accent-[#174B3A]"
                        checked={checked}
                        onChange={() => toggleAnimal(animal.id)}
                      />
                      <span className="min-w-0 flex-1">
                        <span className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold">{animal.code}</span>
                          <span className="rounded-full bg-[#EDF2EE] px-2 py-0.5 text-xs text-[#526157]">
                            {purposeLabel(animal.production_purpose as ProductionPurpose)}
                          </span>
                          {animal.age_days !== null ? (
                            <span className="text-xs text-[#66736A]">{animal.age_days} días</span>
                          ) : null}
                        </span>
                        <span className="mt-0.5 block text-sm text-[#526157]">
                          Etapa: <strong>{suggestion?.stage_name ?? "Sin etapa calculada"}</strong>
                          {suggestion?.planned_ration_kg_per_animal ? (
                            <span className="text-xs text-[#8A968E]">
                              {" "}
                              · ración planificada{" "}
                              {formatKg(suggestion.planned_ration_kg_per_animal)} (estimada)
                            </span>
                          ) : null}
                          {suggestion?.birth_date_is_estimated ? (
                            <span className="text-xs text-[#8A968E]"> · edad aproximada</span>
                          ) : null}
                        </span>
                      </span>
                    </label>
                  </li>
                )
              })}
            </ul>
            {visibleAnimals.length === 0 ? (
              <p className="text-sm text-[#66736A]">
                {animals.length === 0
                  ? "No hay cerdos activos para registrar."
                  : "Ningún cerdo coincide con el filtro."}
              </p>
            ) : null}
          </Card>
        ) : null}

        {step === 2 ? (
          <Card className="space-y-4">
            <h2 className="font-semibold">2. Concentrado y cantidades</h2>

            <Field label="Producto utilizado" htmlFor="feed_product" required>
              <Select
                id="feed_product"
                value={productId}
                onChange={(event) => setProductId(event.target.value)}
                required
              >
                <option value="">Selecciona un concentrado…</option>
                {(productsQuery.data ?? []).map((product) => (
                  <option key={product.id} value={product.id}>
                    {product.name}
                  </option>
                ))}
              </Select>
            </Field>
            {(productsQuery.data ?? []).length === 0 ? (
              <p className="text-sm text-[#66736A]">Primero crea un concentrado en Fabricación.</p>
            ) : null}

            <div className="flex flex-col gap-3 sm:flex-row">
              <Field label="Modo de registro" htmlFor="record_mode" className="flex-1">
                <Select
                  id="record_mode"
                  value={mode}
                  onChange={(event) => setMode(event.target.value as "group" | "individual")}
                >
                  <option value="group">Grupo (reparto igualitario)</option>
                  <option value="individual">Individual (cantidades por cerdo)</option>
                </Select>
              </Field>
              <Field label="Unidad" htmlFor="mass_unit" className="sm:w-40">
                <Select
                  id="mass_unit"
                  value={unit}
                  onChange={(event) => setUnit(event.target.value as MassUnit)}
                >
                  <option value="kg">kg</option>
                  <option value="lb">lb</option>
                </Select>
              </Field>
            </div>

            {mode === "group" ? (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <Field
                  label={`Cantidad entregada (${unit})`}
                  htmlFor="delivered"
                  required
                  hint={`Equivalente a ${formatKg(Number.isFinite(deliveredKg) ? deliveredKg : 0)}`}
                >
                  <Input
                    id="delivered"
                    type="number"
                    min={0}
                    step="0.0001"
                    inputMode="decimal"
                    value={deliveredInput}
                    onChange={(event) => setDeliveredInput(event.target.value)}
                    required
                  />
                </Field>
                <Field
                  label={`Sobrante (${unit})`}
                  htmlFor="leftover"
                  required
                  hint="Escribe 0 si no hubo sobrante (no se asume)."
                >
                  <Input
                    id="leftover"
                    type="number"
                    min={0}
                    step="0.0001"
                    inputMode="decimal"
                    value={leftoverInput}
                    onChange={(event) => setLeftoverInput(event.target.value)}
                    required
                  />
                </Field>
              </div>
            ) : (
              <ul className="space-y-3">
                {selectedAnimals.map((animal) => {
                  const entry = individual[animal.id] ?? { delivered: "", leftover: "0" }
                  return (
                    <li
                      key={animal.id}
                      className="grid grid-cols-1 gap-3 rounded-lg border border-[#E2E8E3] p-3 sm:grid-cols-3"
                    >
                      <div className="flex items-center gap-2 font-semibold">{animal.code}</div>
                      <Field label={`Entregado (${unit})`} htmlFor={`d_${animal.id}`}>
                        <Input
                          id={`d_${animal.id}`}
                          type="number"
                          min={0}
                          step="0.0001"
                          inputMode="decimal"
                          value={entry.delivered}
                          onChange={(event) =>
                            setIndividual({
                              ...individual,
                              [animal.id]: { ...entry, delivered: event.target.value },
                            })
                          }
                        />
                      </Field>
                      <Field label={`Sobrante (${unit})`} htmlFor={`l_${animal.id}`}>
                        <Input
                          id={`l_${animal.id}`}
                          type="number"
                          min={0}
                          step="0.0001"
                          inputMode="decimal"
                          value={entry.leftover}
                          onChange={(event) =>
                            setIndividual({
                              ...individual,
                              [animal.id]: { ...entry, leftover: event.target.value },
                            })
                          }
                        />
                      </Field>
                    </li>
                  )
                })}
                {selectedAnimals.length === 0 ? (
                  <p className="text-sm text-[#66736A]">Selecciona cerdos en el paso 1.</p>
                ) : null}
              </ul>
            )}
          </Card>
        ) : null}

        {step === 3 ? (
          <>
            <Card className="space-y-4">
              <h2 className="font-semibold">3. Notas (opcional)</h2>
              <Field label="Notas" htmlFor="notes">
                <Textarea
                  id="notes"
                  value={notes}
                  onChange={(event) => setNotes(event.target.value)}
                  rows={2}
                  placeholder="Observaciones del registro"
                />
              </Field>
            </Card>

            <Card className="space-y-3 bg-[#FBFCFA]">
              <h2 className="font-semibold">Vista previa del consumo</h2>
              <p className="text-sm text-[#66736A]">
                Consumo = entregado − sobrante. El reparto mostrado es una vista previa; el valor
                guardado lo calcula el servidor.
              </p>
              {mode === "group" ? (
                <>
                  <p className="text-2xl font-bold text-[#174B3A]">
                    {formatKg(Number.isFinite(consumedPreview) ? consumedPreview : 0)}
                    <span className="ml-2 text-sm font-medium text-[#66736A]">
                      en total · {selectedAnimals.length} cerdo(s)
                    </span>
                  </p>
                  <ul className="space-y-1">
                    {selectedAnimals.map((animal, index) => (
                      <li
                        key={animal.id}
                        className="flex items-center justify-between rounded-lg bg-white px-3 py-2 text-sm"
                      >
                        <span>{animal.code}</span>
                        <span className="font-medium">
                          {formatKg(previewShares[index] ?? 0)}
                          {(previewLeftoverShares[index] ?? 0) > 0 ? (
                            <span className="ml-2 text-xs text-[#8A968E]">
                              sobrante {formatKg(previewLeftoverShares[index])}
                            </span>
                          ) : null}
                        </span>
                      </li>
                    ))}
                  </ul>
                </>
              ) : (
                <>
                  <p className="text-2xl font-bold text-[#174B3A]">
                    {formatKg(consumedIndividualPreview)}
                    <span className="ml-2 text-sm font-medium text-[#66736A]">en total</span>
                  </p>
                  <ul className="space-y-1">
                    {selectedAnimals.map((animal) => {
                      const entry = individual[animal.id]
                      const delivered = entry?.delivered
                        ? toKilograms(Number(entry.delivered), unit)
                        : 0
                      const leftover = entry?.leftover
                        ? toKilograms(Number(entry.leftover), unit)
                        : 0
                      return (
                        <li
                          key={animal.id}
                          className="flex items-center justify-between rounded-lg bg-white px-3 py-2 text-sm"
                        >
                          <span>{animal.code}</span>
                          <span className="font-medium">
                            {formatKg(Math.round((delivered - leftover) * 10000) / 10000)}
                          </span>
                        </li>
                      )
                    })}
                  </ul>
                </>
              )}
            </Card>
          </>
        ) : null}

        {formError ? <ErrorState message={formError} /> : null}

        <div className="sticky bottom-[4.75rem] z-10 lg:bottom-4">
          <div className="flex flex-wrap items-center gap-2 rounded-xl border border-[#E2E8E3] bg-white/95 p-3 shadow-lg backdrop-blur">
            {step > 1 ? (
              <Button type="button" variant="secondary" onClick={() => goToStep(step - 1)}>
                <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                Anterior
              </Button>
            ) : (
              <Button type="button" variant="secondary" onClick={() => navigate("/animales")}>
                Cancelar
              </Button>
            )}

            {step < 3 ? (
              <Button type="button" onClick={() => goToStep(step + 1)}>
                Siguiente
                <ChevronRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            ) : (
              <Button type="submit" disabled={createMutation.isPending}>
                <Wheat className="h-4 w-4" aria-hidden="true" />
                {createMutation.isPending ? "Guardando…" : "Guardar registro"}
              </Button>
            )}

            <span className="ml-auto hidden text-sm text-[#66736A] sm:block">
              {mode === "group"
                ? `Consumo previsto: ${formatKg(Number.isFinite(consumedPreview) ? consumedPreview : 0)}`
                : `Consumo previsto: ${formatKg(consumedIndividualPreview)}`}
            </span>
          </div>
        </div>
      </form>
    </div>
  )
}
