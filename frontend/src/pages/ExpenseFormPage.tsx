import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Save } from "lucide-react"
import { useEffect, useState } from "react"
import { useForm } from "react-hook-form"
import { Link, useNavigate, useParams } from "react-router-dom"
import { z } from "zod"

import { api, apiErrorMessage } from "../lib/api"
import { newIdempotencyKey, todayInputValue } from "../lib/utils"
import { COST_BEHAVIOR_LABELS } from "../types/expense"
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
} from "../components/ui"

const expenseSchema = z.object({
  expense_date: z.string().min(1, "Selecciona la fecha del gasto."),
  category_id: z.string().min(1, "Selecciona la categoría del gasto."),
  description: z.string().trim().min(1, "Escribe una descripción del gasto."),
  amount: z
    .string()
    .trim()
    .min(1, "Escribe el monto del gasto.")
    .refine((value) => Number.isFinite(Number(value)) && Number(value) >= 0, {
      message: "Escribe un monto válido mayor o igual a cero.",
    }),
  reference: z.string().trim(),
  animal_id: z.string(),
})

type ExpenseFormValues = z.infer<typeof expenseSchema>

function emptyValues(): ExpenseFormValues {
  return {
    expense_date: todayInputValue(),
    category_id: "",
    description: "",
    amount: "",
    reference: "",
    animal_id: "",
  }
}

export function ExpenseFormPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const toast = useToast()
  const isEdit = Boolean(id)
  const [idempotencyKey] = useState(() => newIdempotencyKey())

  const expenseQuery = useQuery({
    queryKey: ["expense", id],
    queryFn: () => api.getExpense(id as string),
    enabled: isEdit,
  })

  const categoriesQuery = useQuery({
    queryKey: ["expense-categories"],
    queryFn: () => api.listExpenseCategories(false),
  })

  const animalsQuery = useQuery({
    queryKey: ["animals", "all", "expense-select"],
    queryFn: () => api.listAnimals({ page: 1, page_size: 20 }),
  })

  const {
    register,
    handleSubmit,
    reset,
    watch,
    formState: { errors, isSubmitting, submitCount },
  } = useForm<ExpenseFormValues>({
    resolver: zodResolver(expenseSchema),
    defaultValues: emptyValues(),
  })

  useEffect(() => {
    const expense = expenseQuery.data
    if (!expense) return
    reset({
      expense_date: expense.expense_date,
      category_id: expense.category_id,
      description: expense.description,
      amount: expense.amount,
      reference: expense.reference ?? "",
      animal_id: expense.animal_id ?? "",
    })
  }, [expenseQuery.data, reset])

  const categoryId = watch("category_id")
  const animalId = watch("animal_id")
  const selectedCategory = categoriesQuery.data?.find((category) => category.id === categoryId)
  const requiresAnimal = selectedCategory?.cost_behavior === "direct_animal"

  const saveMutation = useMutation({
    mutationFn: (values: ExpenseFormValues) => {
      const reference = values.reference.trim() || null
      if (isEdit) {
        return api.updateExpense(id as string, {
          expense_date: values.expense_date,
          category_id: values.category_id,
          description: values.description.trim(),
          amount: values.amount.trim(),
          reference,
          animal_id: requiresAnimal ? values.animal_id : null,
        })
      }
      return api.createExpense({
        expense_date: values.expense_date,
        category_id: values.category_id,
        description: values.description.trim(),
        amount: values.amount.trim(),
        reference,
        animal_id: requiresAnimal ? values.animal_id : null,
        idempotency_key: idempotencyKey,
      })
    },
    onSuccess: (expense) => {
      void queryClient.invalidateQueries({ queryKey: ["expenses"] })
      void queryClient.invalidateQueries({ queryKey: ["animal-costs-report"] })
      toast.success(isEdit ? "Gasto actualizado correctamente." : "Gasto registrado correctamente.")
      navigate(`/gastos/${expense.id}`, { replace: true })
    },
  })

  function onSubmit(values: ExpenseFormValues) {
    if (requiresAnimal && !values.animal_id) return
    saveMutation.mutate(values)
  }
  if (isEdit && expenseQuery.isPending) return <PageSpinner label="Cargando gasto…" />
  if (categoriesQuery.isPending || animalsQuery.isPending) {
    return <PageSpinner label="Cargando formulario…" />
  }
  if (isEdit && expenseQuery.isError) {
    return (
      <div className="space-y-4">
        <BackLink />
        <ErrorState message={apiErrorMessage(expenseQuery.error)} />
      </div>
    )
  }
  if (isEdit && expenseQuery.data?.status === "voided") {
    return (
      <div className="space-y-4">
        <BackLink />
        <ErrorState message="Este gasto fue anulado y no puede editarse. Registra uno nuevo si es necesario." />
        <ButtonLink to={`/gastos/${id}`} variant="secondary">
          Ver gasto
        </ButtonLink>
      </div>
    )
  }

  const activeCategories = categoriesQuery.data ?? []

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <BackLink />
      <PageHeader
        title={isEdit ? "Editar gasto" : "Registrar gasto"}
        subtitle="Los gastos directos requieren cerdo; los demás van al total del grupo."
      />

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
        {saveMutation.isError ? <ErrorState message={apiErrorMessage(saveMutation.error)} /> : null}

        <Card className="space-y-5">
          <h2 className="text-lg font-semibold">Datos del gasto</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              label="Fecha"
              htmlFor="expense_date"
              required
              error={errors.expense_date?.message}
            >
              <Input id="expense_date" type="date" required {...register("expense_date")} />
            </Field>

            <Field label="Monto (HNL)" htmlFor="amount" required error={errors.amount?.message}>
              <Input
                id="amount"
                type="number"
                min="0"
                step="0.01"
                required
                {...register("amount")}
              />
            </Field>
          </div>

          <Field
            label="Categoría"
            htmlFor="category_id"
            required
            error={errors.category_id?.message}
          >
            <Select id="category_id" required {...register("category_id")}>
              <option value="">Selecciona…</option>
              {activeCategories.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name} · {COST_BEHAVIOR_LABELS[category.cost_behavior]}
                </option>
              ))}
            </Select>
          </Field>

          {requiresAnimal ? (
            <Field
              label="Cerdo"
              htmlFor="animal_id"
              required
              error={
                submitCount > 0 && !animalId ? "Selecciona el cerdo." : errors.animal_id?.message
              }
              hint="Gasto directo: se asigna a este animal."
            >
              <Select id="animal_id" required {...register("animal_id")}>
                <option value="">Selecciona…</option>
                {animalsQuery.data?.items.map((animal) => (
                  <option key={animal.id} value={animal.id}>
                    {animal.code}
                    {animal.name ? ` · ${animal.name}` : ""}
                  </option>
                ))}
              </Select>
            </Field>
          ) : null}

          <Field
            label="Descripción"
            htmlFor="description"
            required
            error={errors.description?.message}
          >
            <Input
              id="description"
              autoComplete="off"
              placeholder="Ej. Reparación de bebederos"
              required
              {...register("description")}
            />
          </Field>

          <Field
            label="Referencia"
            htmlFor="reference"
            hint="Opcional. N.° de factura o boleta."
            error={errors.reference?.message}
          >
            <Input
              id="reference"
              autoComplete="off"
              placeholder="Ej. F-00456"
              {...register("reference")}
            />
          </Field>

          {selectedCategory && !requiresAnimal ? (
            <p className="rounded-lg bg-[#F1F5F2] p-3 text-sm text-[#526157]">
              Este gasto se acumula en el total del grupo (
              {COST_BEHAVIOR_LABELS[selectedCategory.cost_behavior].toLowerCase()}). La distribución
              entre cerdos está pendiente de definición (D-008).
            </p>
          ) : null}
        </Card>

        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <ButtonLink to="/gastos" variant="secondary" className="w-full sm:w-auto">
            Cancelar
          </ButtonLink>
          <Button
            type="submit"
            disabled={isSubmitting || saveMutation.isPending || activeCategories.length === 0}
            className="w-full sm:w-auto"
          >
            <Save className="h-4 w-4" aria-hidden="true" />
            {saveMutation.isPending ? "Guardando…" : isEdit ? "Guardar cambios" : "Registrar gasto"}
          </Button>
        </div>
        {activeCategories.length === 0 ? (
          <ErrorState message="Primero debes crear categorías de gasto." />
        ) : null}
      </form>
    </div>
  )
}

function BackLink() {
  return (
    <Link
      to="/gastos"
      className="inline-flex min-h-10 items-center gap-2 text-sm font-medium text-[#174B3A] hover:underline"
    >
      <ArrowLeft className="h-4 w-4" aria-hidden="true" />
      Volver al listado
    </Link>
  )
}
