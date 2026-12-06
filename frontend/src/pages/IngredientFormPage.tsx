import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Save } from "lucide-react"
import { useEffect } from "react"
import { useForm } from "react-hook-form"
import { Link, useNavigate, useParams } from "react-router-dom"
import { z } from "zod"

import { api, apiErrorMessage } from "../lib/api"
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
  Textarea,
} from "../components/ui"

const ingredientSchema = z.object({
  name: z.string().trim().min(1, "Escribe el nombre del ingrediente."),
  category: z.string().trim(),
  reorder_level_kg: z.string().trim(),
  is_active: z.boolean(),
  notes: z.string().trim(),
})

type IngredientFormValues = z.infer<typeof ingredientSchema>

function emptyValues(): IngredientFormValues {
  return { name: "", category: "", reorder_level_kg: "", is_active: true, notes: "" }
}

export function IngredientFormPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const toast = useToast()
  const isEdit = Boolean(id)

  const ingredientQuery = useQuery({
    queryKey: ["ingredient", id],
    queryFn: () => api.getIngredient(id as string),
    enabled: isEdit,
  })

  const {
    register,
    handleSubmit,
    reset,
    watch,
    setValue,
    formState: { errors },
  } = useForm<IngredientFormValues>({
    resolver: zodResolver(ingredientSchema),
    defaultValues: emptyValues(),
  })

  useEffect(() => {
    const ingredient = ingredientQuery.data
    if (!ingredient) return
    reset({
      name: ingredient.name,
      category: ingredient.category ?? "",
      reorder_level_kg: ingredient.reorder_level_kg ?? "",
      is_active: ingredient.is_active,
      notes: ingredient.notes ?? "",
    })
  }, [ingredientQuery.data, reset])

  const saveMutation = useMutation({
    mutationFn: (values: IngredientFormValues) => {
      const payload = {
        name: values.name.trim(),
        category: values.category.trim() || null,
        reorder_level_kg: values.reorder_level_kg.trim() || null,
        is_active: values.is_active,
        notes: values.notes.trim() || null,
      }
      return isEdit ? api.updateIngredient(id as string, payload) : api.createIngredient(payload)
    },
    onSuccess: (ingredient) => {
      void queryClient.invalidateQueries({ queryKey: ["ingredients"] })
      void queryClient.invalidateQueries({ queryKey: ["ingredient", ingredient.id] })
      toast.success(
        isEdit ? "Ingrediente actualizado correctamente." : "Ingrediente registrado correctamente.",
      )
      navigate(`/ingredientes/${ingredient.id}`, { replace: true })
    },
  })

  if (isEdit && ingredientQuery.isPending) {
    return <PageSpinner label="Cargando ingrediente…" />
  }

  if (isEdit && ingredientQuery.isError) {
    return (
      <div className="space-y-4">
        <BackLink />
        <ErrorState message={apiErrorMessage(ingredientQuery.error)} />
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <BackLink />
      <PageHeader
        title={
          isEdit ? `Editar ${ingredientQuery.data?.name ?? "ingrediente"}` : "Nuevo ingrediente"
        }
        subtitle="Las cantidades se almacenan en kilogramos. Los campos con * son obligatorios."
      />

      <form
        onSubmit={handleSubmit((values) => saveMutation.mutate(values))}
        className="space-y-5"
        noValidate
      >
        {saveMutation.isError ? <ErrorState message={apiErrorMessage(saveMutation.error)} /> : null}

        <Card className="space-y-5">
          <Field
            label="Nombre"
            htmlFor="name"
            required
            error={errors.name?.message}
            hint="Debe ser único. Ejemplo: Maíz amarillo."
          >
            <Input
              id="name"
              autoComplete="off"
              placeholder="Maíz amarillo"
              {...register("name")}
              aria-invalid={Boolean(errors.name)}
            />
          </Field>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Categoría" htmlFor="category" error={errors.category?.message}>
              <Input
                id="category"
                autoComplete="off"
                placeholder="Ej. Grano, proteína"
                {...register("category")}
              />
            </Field>

            <Field
              label="Nivel de reorden (kg)"
              htmlFor="reorder_level_kg"
              error={errors.reorder_level_kg?.message}
              hint="Opcional. Aviso de inventario bajo."
            >
              <Input
                id="reorder_level_kg"
                type="number"
                min="0"
                step="0.0001"
                placeholder="Ej. 100"
                {...register("reorder_level_kg")}
              />
            </Field>
          </div>

          <div className="flex items-start gap-3 rounded-lg border border-[#E2E8E3] bg-[#F7F9F7] p-3">
            <input
              id="is_active"
              type="checkbox"
              className="mt-0.5 h-5 w-5 rounded border-[#CFD8D1] text-[#174B3A] focus:ring-[#2F855A]"
              checked={watch("is_active")}
              onChange={(event) => setValue("is_active", event.target.checked)}
            />
            <label htmlFor="is_active" className="text-sm text-[#34443A]">
              Ingrediente activo (se puede comprar y usar en fórmulas)
            </label>
          </div>

          <Field label="Notas" htmlFor="notes" error={errors.notes?.message}>
            <Textarea id="notes" placeholder="Observaciones opcionales" {...register("notes")} />
          </Field>
        </Card>

        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <ButtonLink
            to={id ? `/ingredientes/${id}` : "/ingredientes"}
            variant="secondary"
            className="w-full sm:w-auto"
          >
            Cancelar
          </ButtonLink>
          <Button type="submit" disabled={saveMutation.isPending} className="w-full sm:w-auto">
            <Save className="h-4 w-4" aria-hidden="true" />
            {saveMutation.isPending ? "Guardando…" : "Guardar ingrediente"}
          </Button>
        </div>
      </form>
    </div>
  )
}

function BackLink() {
  return (
    <Link
      to="/ingredientes"
      className="inline-flex min-h-10 items-center gap-2 text-sm font-medium text-[#174B3A] hover:underline"
    >
      <ArrowLeft className="h-4 w-4" aria-hidden="true" />
      Volver al listado
    </Link>
  )
}
