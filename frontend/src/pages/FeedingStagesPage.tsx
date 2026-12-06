import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { CheckCircle2, Layers, Pencil, Plus, Power } from "lucide-react"
import { useState, type FormEvent } from "react"

import { api, apiErrorMessage } from "../lib/api"
import { formatKg, todayInputValue } from "../lib/utils"
import { purposeLabel } from "../lib/animal-options"
import { ConfirmDialog } from "../components/ConfirmDialog"
import { useToast } from "../components/Toast"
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
import type { ProductionPurpose } from "../types/animal"
import type { FeedingStage } from "../types/feeding"

const PURPOSE_CHOICES: { value: "" | ProductionPurpose; label: string }[] = [
  { value: "", label: "Todas las finalidades" },
  { value: "fattening", label: purposeLabel("fattening") },
  { value: "breeding_female", label: purposeLabel("breeding_female") },
  { value: "breeding_male", label: purposeLabel("breeding_male") },
  { value: "other", label: purposeLabel("other") },
]

function stageAgeLabel(stage: FeedingStage) {
  return `Días ${stage.start_age_day} a ${stage.end_age_day - 1}`
}

interface StageFormState {
  name: string
  sort_order: string
  start_age_day: string
  end_age_day: string
  daily_ration_kg_per_animal: string
  production_purpose: "" | ProductionPurpose
}

const emptyStageForm: StageFormState = {
  name: "",
  sort_order: "",
  start_age_day: "",
  end_age_day: "",
  daily_ration_kg_per_animal: "",
  production_purpose: "",
}

export function FeedingStagesPage() {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [programName, setProgramName] = useState("")
  const [programFrom, setProgramFrom] = useState(todayInputValue())
  const [programError, setProgramError] = useState<string | null>(null)
  const [stageForm, setStageForm] = useState<StageFormState>(emptyStageForm)
  const [editingStageId, setEditingStageId] = useState<string | null>(null)
  const [formProgramId, setFormProgramId] = useState<string | null>(null)
  const [stageError, setStageError] = useState<string | null>(null)
  const [confirmActivate, setConfirmActivate] = useState<{ id: string; name: string } | null>(null)

  const programsQuery = useQuery({
    queryKey: ["feeding-programs"],
    queryFn: api.listFeedingPrograms,
  })

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["feeding-programs"] })
    void queryClient.invalidateQueries({ queryKey: ["catalog-stages"] })
  }

  const createProgramMutation = useMutation({
    mutationFn: api.createFeedingProgram,
    onSuccess: () => {
      invalidate()
      setProgramName("")
      setProgramError(null)
      toast.success("Programa creado. Ahora puedes agregar sus etapas.")
    },
    onError: (error) => setProgramError(apiErrorMessage(error)),
  })

  const activateMutation = useMutation({
    mutationFn: api.activateFeedingProgram,
    onSuccess: () => {
      invalidate()
      setConfirmActivate(null)
      toast.success("Programa activado. Las etapas se resolverán con este programa.")
    },
    onError: (error) => {
      setConfirmActivate(null)
      setStageError(apiErrorMessage(error))
    },
  })

  const createStageMutation = useMutation({
    mutationFn: ({ programId, payload }: { programId: string; payload: typeof stageForm }) =>
      api.createFeedingStage(programId, buildStagePayload(payload)),
    onSuccess: () => {
      invalidate()
      setStageForm(emptyStageForm)
      setStageError(null)
      toast.success("Etapa creada correctamente.")
    },
    onError: (error) => setStageError(apiErrorMessage(error)),
  })

  const updateStageMutation = useMutation({
    mutationFn: ({ stageId, payload }: { stageId: string; payload: typeof stageForm }) =>
      api.updateFeedingStage(stageId, buildStagePayload(payload)),
    onSuccess: () => {
      invalidate()
      setEditingStageId(null)
      setStageForm(emptyStageForm)
      setStageError(null)
      toast.success("Etapa actualizada correctamente.")
    },
    onError: (error) => setStageError(apiErrorMessage(error)),
  })

  function handleProgramSubmit(event: FormEvent) {
    event.preventDefault()
    if (!programName.trim()) return
    createProgramMutation.mutate({
      name: programName.trim(),
      effective_from: programFrom,
    })
  }

  function startEdit(stage: FeedingStage) {
    setEditingStageId(stage.id)
    setFormProgramId(stage.program_id)
    setStageError(null)
    setStageForm({
      name: stage.name,
      sort_order: String(stage.sort_order),
      start_age_day: String(stage.start_age_day),
      end_age_day: String(stage.end_age_day),
      daily_ration_kg_per_animal: stage.daily_ration_kg_per_animal,
      production_purpose: stage.production_purpose ?? "",
    })
  }

  function handleStageSubmit(event: FormEvent, programId: string) {
    event.preventDefault()
    if (editingStageId) {
      updateStageMutation.mutate({ stageId: editingStageId, payload: stageForm })
    } else {
      createStageMutation.mutate({ programId, payload: stageForm })
    }
  }

  if (programsQuery.isLoading) return <PageSpinner label="Cargando programa…" />
  if (programsQuery.isError) return <ErrorState message={apiErrorMessage(programsQuery.error)} />

  const programs = programsQuery.data ?? []
  const pending = createProgramMutation.isPending || activateMutation.isPending

  return (
    <div className="space-y-6">
      <PageHeader
        title="Programa de alimentación"
        subtitle="Define las etapas por edad y finalidad. Los rangos son semiabiertos: cada etapa cubre desde el día de inicio hasta el día final sin incluirlo."
      />

      <Card className="space-y-3">
        <h2 className="text-lg font-semibold">Programas</h2>
        {programs.length === 0 ? (
          <p className="text-sm text-[#66736A]">
            Aún no hay programas. Crea el primero para configurar etapas.
          </p>
        ) : (
          <ul className="space-y-2">
            {programs.map((program) => (
              <li
                key={program.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E2E8E3] px-3 py-2"
              >
                <div className="min-w-0">
                  <p className="truncate font-medium">{program.name}</p>
                  <p className="text-xs text-[#66736A]">
                    {program.effective_from}
                    {program.effective_to ? ` – ${program.effective_to}` : ""} ·{" "}
                    {program.stages.length} etapa(s)
                  </p>
                </div>
                {program.is_active ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-[#E5F0E8] px-3 py-1 text-xs font-semibold text-[#174B3A]">
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Activo
                  </span>
                ) : (
                  <Button
                    variant="secondary"
                    disabled={pending}
                    onClick={() => setConfirmActivate({ id: program.id, name: program.name })}
                  >
                    <Power className="h-4 w-4" aria-hidden="true" />
                    Activar
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}

        <form
          onSubmit={handleProgramSubmit}
          className="flex flex-col gap-3 sm:flex-row sm:items-end"
        >
          <Field label="Nombre del programa" htmlFor="program_name" className="flex-1">
            <Input
              id="program_name"
              value={programName}
              onChange={(event) => setProgramName(event.target.value)}
              placeholder="Ej. Programa 2026"
              autoComplete="off"
            />
          </Field>
          <Field label="Vigente desde" htmlFor="program_from">
            <Input
              id="program_from"
              type="date"
              value={programFrom}
              onChange={(event) => setProgramFrom(event.target.value)}
            />
          </Field>
          <Button type="submit" disabled={!programName.trim() || createProgramMutation.isPending}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            Crear programa
          </Button>
        </form>
        {programError ? <ErrorState message={programError} /> : null}
      </Card>

      {programs.map((program) => (
        <Card key={program.id} className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Layers className="h-5 w-5 text-[#174B3A]" aria-hidden="true" />
              <h2 className="text-lg font-semibold">{program.name}</h2>
              {program.is_active ? (
                <span className="rounded-full bg-[#E5F0E8] px-2.5 py-0.5 text-xs font-semibold text-[#174B3A]">
                  Activo
                </span>
              ) : null}
            </div>
          </div>

          {program.stages.length === 0 ? (
            <EmptyState
              icon={Layers}
              title="Sin etapas"
              description="Agrega la primera etapa de este programa."
            />
          ) : (
            <ul className="space-y-3">
              {program.stages.map((stage) => (
                <li key={stage.id} className="rounded-lg border border-[#E2E8E3] p-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold">
                        {stage.sort_order}. {stage.name}
                        {!stage.is_active ? (
                          <span className="ml-2 text-xs font-normal text-[#8A968E]">
                            (inactiva)
                          </span>
                        ) : null}
                      </p>
                      <p className="text-sm text-[#526157]">{stageAgeLabel(stage)}</p>
                      <p className="text-sm text-[#526157]">
                        Ración planificada: {formatKg(stage.daily_ration_kg_per_animal)} por
                        animal/día <span className="text-xs text-[#8A968E]">(valor estimado)</span>
                      </p>
                      <p className="text-sm text-[#526157]">
                        Finalidad:{" "}
                        {stage.production_purpose
                          ? purposeLabel(stage.production_purpose)
                          : "Todas las finalidades"}
                      </p>
                    </div>
                    <Button variant="secondary" onClick={() => startEdit(stage)}>
                      <Pencil className="h-4 w-4" aria-hidden="true" />
                      Editar
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          )}

          {formProgramId === program.id ? (
            <form
              onSubmit={(event) => handleStageSubmit(event, program.id)}
              className="grid grid-cols-1 gap-3 rounded-lg bg-[#F7F8F6] p-4 sm:grid-cols-2 lg:grid-cols-3"
            >
              <h3 className="sm:col-span-2 lg:col-span-3 text-sm font-semibold text-[#34443A]">
                {editingStageId ? "Editar etapa" : "Nueva etapa"}
              </h3>
              <Field label="Nombre" htmlFor={`stage_name_${program.id}`}>
                <Input
                  id={`stage_name_${program.id}`}
                  value={stageForm.name}
                  onChange={(event) => setStageForm({ ...stageForm, name: event.target.value })}
                  placeholder="Ej. Crecimiento I"
                  required
                />
              </Field>
              <Field label="Orden" htmlFor={`stage_order_${program.id}`}>
                <Input
                  id={`stage_order_${program.id}`}
                  type="number"
                  min={0}
                  value={stageForm.sort_order}
                  onChange={(event) =>
                    setStageForm({ ...stageForm, sort_order: event.target.value })
                  }
                  required
                />
              </Field>
              <Field
                label="Ración planificada (kg/animal/día)"
                htmlFor={`stage_ration_${program.id}`}
                hint="Valor estimado; el consumo real se registra en alimentación diaria."
              >
                <Input
                  id={`stage_ration_${program.id}`}
                  type="number"
                  min={0}
                  step="0.0001"
                  value={stageForm.daily_ration_kg_per_animal}
                  onChange={(event) =>
                    setStageForm({ ...stageForm, daily_ration_kg_per_animal: event.target.value })
                  }
                  required
                />
              </Field>
              <Field
                label="Edad inicial (día)"
                htmlFor={`stage_start_${program.id}`}
                hint="Incluido en la etapa."
              >
                <Input
                  id={`stage_start_${program.id}`}
                  type="number"
                  min={0}
                  value={stageForm.start_age_day}
                  onChange={(event) =>
                    setStageForm({ ...stageForm, start_age_day: event.target.value })
                  }
                  required
                />
              </Field>
              <Field
                label="Edad final (día)"
                htmlFor={`stage_end_${program.id}`}
                hint="No se incluye: la etapa termina el día anterior."
              >
                <Input
                  id={`stage_end_${program.id}`}
                  type="number"
                  min={1}
                  value={stageForm.end_age_day}
                  onChange={(event) =>
                    setStageForm({ ...stageForm, end_age_day: event.target.value })
                  }
                  required
                />
              </Field>
              <Field label="Finalidad" htmlFor={`stage_purpose_${program.id}`}>
                <Select
                  id={`stage_purpose_${program.id}`}
                  value={stageForm.production_purpose}
                  onChange={(event) =>
                    setStageForm({
                      ...stageForm,
                      production_purpose: event.target
                        .value as StageFormState["production_purpose"],
                    })
                  }
                >
                  {PURPOSE_CHOICES.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </Select>
              </Field>
              <div className="flex flex-wrap gap-2 sm:col-span-2 lg:col-span-3">
                <Button
                  type="submit"
                  disabled={
                    createStageMutation.isPending ||
                    updateStageMutation.isPending ||
                    !stageForm.name
                  }
                >
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  {editingStageId ? "Guardar cambios" : "Agregar etapa"}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => {
                    setEditingStageId(null)
                    setFormProgramId(null)
                    setStageForm(emptyStageForm)
                    setStageError(null)
                  }}
                >
                  Cancelar
                </Button>
              </div>
            </form>
          ) : (
            <div>
              <Button
                variant="secondary"
                onClick={() => {
                  setEditingStageId(null)
                  setFormProgramId(program.id)
                  setStageForm({
                    ...emptyStageForm,
                    sort_order: String(program.stages.length + 1),
                  })
                  setStageError(null)
                }}
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                Agregar etapa
              </Button>
            </div>
          )}
          {stageError && formProgramId === program.id ? <ErrorState message={stageError} /> : null}
        </Card>
      ))}

      <ConfirmDialog
        open={confirmActivate !== null}
        title="Activar programa de alimentación"
        description={
          confirmActivate
            ? `Se activará el programa “${confirmActivate.name}”. Las etapas futuras se resolverán con este programa.`
            : ""
        }
        confirmLabel="Activar programa"
        loading={activateMutation.isPending}
        onCancel={() => setConfirmActivate(null)}
        onConfirm={() => {
          if (confirmActivate) activateMutation.mutate(confirmActivate.id)
        }}
      />
    </div>
  )
}

function buildStagePayload(form: StageFormState) {
  return {
    name: form.name.trim(),
    sort_order: Number(form.sort_order),
    start_age_day: Number(form.start_age_day),
    end_age_day: Number(form.end_age_day),
    daily_ration_kg_per_animal: form.daily_ration_kg_per_animal,
    production_purpose: form.production_purpose === "" ? null : form.production_purpose,
  }
}
