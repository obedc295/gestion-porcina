import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Plus, Save, Trash2 } from "lucide-react"
import { useState, type FormEvent } from "react"
import { Link, useNavigate } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { newIdempotencyKey, todayInputValue } from "../lib/utils"
import type { PurchaseLinePayload, PurchaseUnit } from "../types/ingredient"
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

interface LineDraft {
  key: number
  ingredient_id: string
  quantity_original: string
  unit_original: PurchaseUnit
  unit_price_original: string
}

function emptyLine(key: number): LineDraft {
  return {
    key,
    ingredient_id: "",
    quantity_original: "",
    unit_original: "kg",
    unit_price_original: "",
  }
}

function lineTotal(line: LineDraft): number {
  const quantity = Number(line.quantity_original)
  const price = Number(line.unit_price_original)
  if (!Number.isFinite(quantity) || !Number.isFinite(price)) return 0
  return quantity * price
}

export function PurchaseFormPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const toast = useToast()

  const [purchaseDate, setPurchaseDate] = useState(todayInputValue())
  const [supplierId, setSupplierId] = useState("")
  const [reference, setReference] = useState("")
  const [additionalCost, setAdditionalCost] = useState("0")
  const [notes, setNotes] = useState("")
  const [lines, setLines] = useState<LineDraft[]>([emptyLine(1)])
  const [nextKey, setNextKey] = useState(2)
  const [idempotencyKey] = useState(() => newIdempotencyKey())
  const [error, setError] = useState<string | null>(null)

  const [showSupplierForm, setShowSupplierForm] = useState(false)
  const [supplierName, setSupplierName] = useState("")

  const ingredientsQuery = useQuery({
    queryKey: ["ingredients"],
    queryFn: api.listIngredients,
  })
  const suppliersQuery = useQuery({
    queryKey: ["suppliers"],
    queryFn: api.listSuppliers,
  })

  const createSupplierMutation = useMutation({
    mutationFn: (name: string) => api.createSupplier({ name }),
    onSuccess: (supplier) => {
      void queryClient.invalidateQueries({ queryKey: ["suppliers"] })
      setSupplierId(supplier.id)
      setSupplierName("")
      setShowSupplierForm(false)
      toast.success("Proveedor guardado correctamente.")
    },
  })

  const saveMutation = useMutation({
    mutationFn: () => {
      const payloadLines: PurchaseLinePayload[] = lines.map((line) => ({
        ingredient_id: line.ingredient_id,
        quantity_original: line.quantity_original,
        unit_original: line.unit_original,
        unit_price_original: line.unit_price_original,
      }))
      return api.createPurchase({
        purchase_date: purchaseDate,
        supplier_id: supplierId || null,
        reference: reference.trim() || null,
        additional_cost: additionalCost.trim() || "0",
        notes: notes.trim() || null,
        idempotency_key: idempotencyKey,
        lines: payloadLines,
      })
    },
    onSuccess: (purchase) => {
      void queryClient.invalidateQueries({ queryKey: ["purchases"] })
      void queryClient.invalidateQueries({ queryKey: ["ingredients"] })
      void queryClient.invalidateQueries({ queryKey: ["ingredient-price-history"] })
      toast.success("Compra registrada correctamente.")
      navigate(`/compras/${purchase.id}`, { replace: true })
    },
    onError: (err) => setError(apiErrorMessage(err)),
  })

  function updateLine(key: number, patch: Partial<LineDraft>) {
    setLines((current) => current.map((line) => (line.key === key ? { ...line, ...patch } : line)))
  }

  function removeLine(key: number) {
    setLines((current) => (current.length > 1 ? current.filter((l) => l.key !== key) : current))
  }

  const subtotal = lines.reduce((sum, line) => sum + lineTotal(line), 0)
  const additional = Number(additionalCost) || 0
  const total = subtotal + additional

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)

    if (lines.some((line) => !line.ingredient_id)) {
      setError("Selecciona el ingrediente de cada línea.")
      return
    }
    if (lines.some((line) => !(Number(line.quantity_original) > 0))) {
      setError("Todas las cantidades deben ser mayores que cero.")
      return
    }
    if (
      lines.some((line) => Number(line.unit_price_original) < 0 || line.unit_price_original === "")
    ) {
      setError("Escribe el precio de compra de cada línea.")
      return
    }
    saveMutation.mutate()
  }

  if (ingredientsQuery.isPending || suppliersQuery.isPending) {
    return <PageSpinner label="Cargando formulario…" />
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <BackLink />
      <PageHeader
        title="Registrar compra"
        subtitle="Registra cantidades en libras o kilogramos; el sistema las convierte a kg."
      />

      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        {error ? <ErrorState message={error} /> : null}

        <Card className="space-y-5">
          <h2 className="text-lg font-semibold">Datos de la compra</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Fecha de compra" htmlFor="purchase_date" required>
              <Input
                id="purchase_date"
                type="date"
                value={purchaseDate}
                onChange={(event) => setPurchaseDate(event.target.value)}
                required
              />
            </Field>

            <Field label="Referencia" htmlFor="reference" hint="Opcional. N.° de factura o boleta.">
              <Input
                id="reference"
                autoComplete="off"
                placeholder="Ej. F-00123"
                value={reference}
                onChange={(event) => setReference(event.target.value)}
              />
            </Field>
          </div>

          <div className="space-y-2">
            <Field label="Proveedor" htmlFor="supplier" hint="Opcional.">
              <Select
                id="supplier"
                value={supplierId}
                onChange={(event) => setSupplierId(event.target.value)}
              >
                <option value="">Sin proveedor</option>
                {suppliersQuery.data?.map((supplier) => (
                  <option key={supplier.id} value={supplier.id}>
                    {supplier.name}
                  </option>
                ))}
              </Select>
            </Field>

            {showSupplierForm ? (
              <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
                <Field label="Nombre del proveedor" htmlFor="supplier_name" className="flex-1">
                  <Input
                    id="supplier_name"
                    autoComplete="off"
                    placeholder="Nombre"
                    value={supplierName}
                    onChange={(event) => setSupplierName(event.target.value)}
                  />
                </Field>
                <Button
                  type="button"
                  variant="secondary"
                  disabled={!supplierName.trim() || createSupplierMutation.isPending}
                  onClick={() => createSupplierMutation.mutate(supplierName.trim())}
                >
                  Guardar proveedor
                </Button>
                <Button type="button" variant="ghost" onClick={() => setShowSupplierForm(false)}>
                  Cancelar
                </Button>
              </div>
            ) : (
              <button
                type="button"
                className="min-h-10 text-sm font-medium text-[#174B3A] hover:underline"
                onClick={() => setShowSupplierForm(true)}
              >
                + Agregar proveedor
              </button>
            )}
            {createSupplierMutation.isError ? (
              <ErrorState message={apiErrorMessage(createSupplierMutation.error)} />
            ) : null}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              label="Costos adicionales (HNL)"
              htmlFor="additional_cost"
              hint="Flete, acarreo u otros. Se reparten proporcionalmente al valor de cada línea."
            >
              <Input
                id="additional_cost"
                type="number"
                min="0"
                step="0.01"
                value={additionalCost}
                onChange={(event) => setAdditionalCost(event.target.value)}
              />
            </Field>

            <Field label="Notas" htmlFor="notes">
              <Textarea
                id="notes"
                placeholder="Observaciones opcionales"
                value={notes}
                onChange={(event) => setNotes(event.target.value)}
              />
            </Field>
          </div>
        </Card>

        <Card className="space-y-4">
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-lg font-semibold">Ingredientes comprados</h2>
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setLines((current) => [...current, emptyLine(nextKey)])
                setNextKey((key) => key + 1)
              }}
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              Agregar línea
            </Button>
          </div>

          {ingredientsQuery.data && ingredientsQuery.data.length === 0 ? (
            <ErrorState message="Primero debes registrar ingredientes en el catálogo." />
          ) : null}

          <div className="space-y-4">
            {lines.map((line, index) => (
              <div key={line.key} className="rounded-xl border border-[#E2E8E3] bg-[#FBFCFB] p-4">
                <div className="mb-3 flex items-center justify-between">
                  <span className="text-sm font-semibold text-[#526157]">Línea {index + 1}</span>
                  {lines.length > 1 ? (
                    <button
                      type="button"
                      className="inline-flex min-h-9 items-center gap-1 text-sm font-medium text-[#9B2C2C] hover:underline"
                      onClick={() => removeLine(line.key)}
                      aria-label={`Eliminar línea ${index + 1}`}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                      Quitar
                    </button>
                  ) : null}
                </div>

                <div className="grid gap-3 sm:grid-cols-4">
                  <Field
                    label="Ingrediente"
                    htmlFor={`ingredient-${line.key}`}
                    className="sm:col-span-4"
                  >
                    <Select
                      id={`ingredient-${line.key}`}
                      value={line.ingredient_id}
                      onChange={(event) =>
                        updateLine(line.key, { ingredient_id: event.target.value })
                      }
                      required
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

                  <Field label="Cantidad" htmlFor={`quantity-${line.key}`}>
                    <Input
                      id={`quantity-${line.key}`}
                      type="number"
                      min="0"
                      step="0.0001"
                      value={line.quantity_original}
                      onChange={(event) =>
                        updateLine(line.key, { quantity_original: event.target.value })
                      }
                      required
                    />
                  </Field>

                  <Field label="Unidad" htmlFor={`unit-${line.key}`}>
                    <Select
                      id={`unit-${line.key}`}
                      value={line.unit_original}
                      onChange={(event) =>
                        updateLine(line.key, { unit_original: event.target.value as PurchaseUnit })
                      }
                    >
                      <option value="kg">Kilogramos (kg)</option>
                      <option value="lb">Libras (lb)</option>
                    </Select>
                  </Field>

                  <Field label={`Precio por ${line.unit_original}`} htmlFor={`price-${line.key}`}>
                    <Input
                      id={`price-${line.key}`}
                      type="number"
                      min="0"
                      step="0.01"
                      value={line.unit_price_original}
                      onChange={(event) =>
                        updateLine(line.key, { unit_price_original: event.target.value })
                      }
                      required
                    />
                  </Field>

                  <div className="flex flex-col justify-end pb-1">
                    <span className="text-xs uppercase tracking-wide text-[#66736A]">
                      Subtotal línea
                    </span>
                    <span className="font-semibold">
                      {lineTotal(line).toLocaleString("es-HN", {
                        style: "currency",
                        currency: "HNL",
                      })}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="rounded-xl bg-[#F1F5F2] p-4 text-sm">
            <div className="flex justify-between py-1">
              <span className="text-[#526157]">Subtotal</span>
              <span className="font-medium">
                {subtotal.toLocaleString("es-HN", { style: "currency", currency: "HNL" })}
              </span>
            </div>
            <div className="flex justify-between py-1">
              <span className="text-[#526157]">Costos adicionales</span>
              <span className="font-medium">
                {additional.toLocaleString("es-HN", { style: "currency", currency: "HNL" })}
              </span>
            </div>
            <div className="flex justify-between border-t border-[#DCE5DE] pt-2 text-base font-semibold">
              <span>Total</span>
              <span>{total.toLocaleString("es-HN", { style: "currency", currency: "HNL" })}</span>
            </div>
          </div>
        </Card>

        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <ButtonLink to="/compras" variant="secondary" className="w-full sm:w-auto">
            Cancelar
          </ButtonLink>
          <Button
            type="submit"
            disabled={saveMutation.isPending || ingredientsQuery.data?.length === 0}
            className="w-full sm:w-auto"
          >
            <Save className="h-4 w-4" aria-hidden="true" />
            {saveMutation.isPending ? "Guardando…" : "Registrar compra"}
          </Button>
        </div>
      </form>
    </div>
  )
}

function BackLink() {
  return (
    <Link
      to="/compras"
      className="inline-flex min-h-10 items-center gap-2 text-sm font-medium text-[#174B3A] hover:underline"
    >
      <ArrowLeft className="h-4 w-4" aria-hidden="true" />
      Volver al listado
    </Link>
  )
}
