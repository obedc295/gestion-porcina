import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Save } from "lucide-react"
import { useEffect } from "react"
import { useForm } from "react-hook-form"
import { Link, useNavigate, useParams } from "react-router-dom"

import { animalSchema, type AnimalFormValues } from "../lib/animal-schema"
import { PURPOSE_OPTIONS, STATUS_OPTIONS } from "../lib/animal-options"
import { api, apiErrorMessage } from "../lib/api"
import { todayInputValue } from "../lib/utils"
import type { AnimalPayload } from "../types/animal"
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

function toPayload(values: AnimalFormValues): AnimalPayload {
  return {
    code: values.code.trim(),
    name: values.name?.trim() || null,
    sex: values.sex?.trim() || null,
    birth_date: values.birth_date || null,
    birth_date_is_estimated: values.birth_date_is_estimated,
    origin: values.origin?.trim() || null,
    production_purpose: values.production_purpose,
    status: values.status,
    entry_date: values.entry_date || null,
    exit_date: values.exit_date || null,
    notes: values.notes?.trim() || null,
  }
}

function emptyValues(): AnimalFormValues {
  return {
    code: "",
    name: "",
    sex: "",
    birth_date: "",
    birth_date_is_estimated: false,
    origin: "",
    production_purpose: "fattening",
    status: "active",
    entry_date: todayInputValue(),
    exit_date: "",
    notes: "",
  }
}

export function AnimalFormPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const toast = useToast()
  const isEdit = Boolean(id)

  const animalQuery = useQuery({
    queryKey: ["animal", id],
    queryFn: () => api.getAnimal(id as string),
    enabled: isEdit,
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<AnimalFormValues>({
    resolver: zodResolver(animalSchema),
    defaultValues: emptyValues(),
  })

  useEffect(() => {
    if (!animalQuery.data) return
    const animal = animalQuery.data
    reset({
      code: animal.code,
      name: animal.name ?? "",
      sex: animal.sex ?? "",
      birth_date: animal.birth_date ?? "",
      birth_date_is_estimated: animal.birth_date_is_estimated,
      origin: animal.origin ?? "",
      production_purpose: animal.production_purpose,
      status: animal.status,
      entry_date: animal.entry_date ?? "",
      exit_date: animal.exit_date ?? "",
      notes: animal.notes ?? "",
    })
  }, [animalQuery.data, reset])

  const saveMutation = useMutation({
    mutationFn: (values: AnimalFormValues) => {
      const payload = toPayload(values)
      return id ? api.updateAnimal(id, payload) : api.createAnimal(payload)
    },
    onSuccess: (animal) => {
      void queryClient.invalidateQueries({ queryKey: ["animals"] })
      void queryClient.invalidateQueries({ queryKey: ["animal", animal.id] })
      toast.success(isEdit ? "Ficha del cerdo actualizada." : "Cerdo registrado correctamente.")
      navigate(`/animales/${animal.id}`, { replace: true })
    },
  })

  if (isEdit && animalQuery.isPending) {
    return <PageSpinner label="Cargando cerdo…" />
  }

  if (isEdit && animalQuery.isError) {
    return (
      <div className="space-y-4">
        <BackLink />
        <ErrorState message={apiErrorMessage(animalQuery.error)} />
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <BackLink />
      <PageHeader
        title={isEdit ? `Editar ${animalQuery.data?.code ?? "cerdo"}` : "Registrar cerdo"}
        subtitle="Completa los datos básicos de la ficha individual. Los campos con * son obligatorios."
      />

      <form
        onSubmit={handleSubmit((values) => saveMutation.mutate(values))}
        className="space-y-5"
        noValidate
      >
        {saveMutation.isError ? <ErrorState message={apiErrorMessage(saveMutation.error)} /> : null}

        <Card className="space-y-5">
          <h2 className="text-lg font-semibold">Identificación</h2>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              label="Identificador"
              htmlFor="code"
              required
              error={errors.code?.message}
              hint="Debe ser único. Ejemplo: C-001."
            >
              <Input
                id="code"
                autoComplete="off"
                placeholder="C-001"
                {...register("code")}
                aria-invalid={Boolean(errors.code)}
              />
            </Field>

            <Field label="Nombre o alias" htmlFor="name" error={errors.name?.message}>
              <Input
                id="name"
                autoComplete="off"
                placeholder="Opcional"
                {...register("name")}
                aria-invalid={Boolean(errors.name)}
              />
            </Field>

            <Field
              label="Sexo"
              htmlFor="sex"
              error={errors.sex?.message}
              hint="Déjalo vacío si no se conoce."
            >
              <Input
                id="sex"
                autoComplete="off"
                placeholder="Ej. Macho, hembra"
                {...register("sex")}
                aria-invalid={Boolean(errors.sex)}
              />
            </Field>

            <Field label="Origen o procedencia" htmlFor="origin" error={errors.origin?.message}>
              <Input
                id="origin"
                autoComplete="off"
                placeholder="Opcional"
                {...register("origin")}
                aria-invalid={Boolean(errors.origin)}
              />
            </Field>
          </div>
        </Card>

        <Card className="space-y-5">
          <h2 className="text-lg font-semibold">Nacimiento y fechas</h2>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              label="Fecha de nacimiento"
              htmlFor="birth_date"
              error={errors.birth_date?.message}
              hint="Si no se conoce, deja la fecha vacía."
            >
              <Input
                id="birth_date"
                type="date"
                max={todayInputValue()}
                {...register("birth_date")}
                aria-invalid={Boolean(errors.birth_date)}
              />
            </Field>

            <Field label="Fecha de alta" htmlFor="entry_date" error={errors.entry_date?.message}>
              <Input
                id="entry_date"
                type="date"
                {...register("entry_date")}
                aria-invalid={Boolean(errors.entry_date)}
              />
            </Field>

            <Field
              label="Fecha de baja"
              htmlFor="exit_date"
              error={errors.exit_date?.message}
              hint="Opcional. Úsala cuando el cerdo salga de la granja."
            >
              <Input
                id="exit_date"
                type="date"
                {...register("exit_date")}
                aria-invalid={Boolean(errors.exit_date)}
              />
            </Field>

            <div className="flex items-start gap-3 rounded-lg border border-[#E2E8E3] bg-[#F7F9F7] p-3 sm:mt-7">
              <input
                id="birth_date_is_estimated"
                type="checkbox"
                className="mt-0.5 h-5 w-5 rounded border-[#CFD8D1] text-[#174B3A] focus:ring-[#2F855A]"
                {...register("birth_date_is_estimated")}
              />
              <label htmlFor="birth_date_is_estimated" className="text-sm text-[#34443A]">
                La fecha de nacimiento es estimada
              </label>
            </div>
          </div>
        </Card>

        <Card className="space-y-5">
          <h2 className="text-lg font-semibold">Estado y finalidad</h2>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              label="Estado"
              htmlFor="status"
              required
              error={errors.status?.message}
              hint="Los estados vendido, muerto y transferido conservan la ficha."
            >
              <Select id="status" {...register("status")} aria-invalid={Boolean(errors.status)}>
                {STATUS_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </Select>
            </Field>

            <Field
              label="Finalidad productiva"
              htmlFor="production_purpose"
              required
              error={errors.production_purpose?.message}
              hint="No es lo mismo que la etapa de alimentación."
            >
              <Select
                id="production_purpose"
                {...register("production_purpose")}
                aria-invalid={Boolean(errors.production_purpose)}
              >
                {PURPOSE_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </Select>
            </Field>
          </div>

          <Field label="Notas" htmlFor="notes" error={errors.notes?.message}>
            <Textarea
              id="notes"
              placeholder="Observaciones opcionales"
              {...register("notes")}
              aria-invalid={Boolean(errors.notes)}
            />
          </Field>
        </Card>

        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <ButtonLink
            to={id ? `/animales/${id}` : "/animales"}
            variant="secondary"
            className="w-full sm:w-auto"
          >
            Cancelar
          </ButtonLink>
          <Button type="submit" disabled={saveMutation.isPending} className="w-full sm:w-auto">
            <Save className="h-4 w-4" aria-hidden="true" />
            {saveMutation.isPending ? "Guardando…" : "Guardar cerdo"}
          </Button>
        </div>
      </form>
    </div>
  )
}

function BackLink() {
  return (
    <Link
      to="/animales"
      className="inline-flex min-h-10 items-center gap-2 text-sm font-medium text-[#174B3A] hover:underline"
    >
      <ArrowLeft className="h-4 w-4" aria-hidden="true" />
      Volver al listado
    </Link>
  )
}
