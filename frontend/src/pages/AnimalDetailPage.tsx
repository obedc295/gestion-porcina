import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, History, Pencil } from "lucide-react"
import { useState } from "react"
import { Link, useParams } from "react-router-dom"

import {
  ageLabel,
  PURPOSE_OPTIONS,
  purposeLabel,
  STATUS_OPTIONS,
  statusLabel,
} from "../lib/animal-options"
import { api, apiErrorMessage } from "../lib/api"
import { formatDate, formatDateTime } from "../lib/utils"
import type { AnimalHistoryEntry, AnimalStatus } from "../types/animal"
import { ConfirmDialog } from "../components/ConfirmDialog"
import {
  Button,
  Card,
  ErrorState,
  PageHeader,
  PageSpinner,
  PurposeBadge,
  Select,
  StatusBadge,
} from "../components/ui"

export function AnimalDetailPage() {
  const { id } = useParams<{ id: string }>()
  const queryClient = useQueryClient()
  const animalQuery = useQuery({
    queryKey: ["animal", id],
    queryFn: () => api.getAnimal(id as string),
    enabled: Boolean(id),
  })
  const historyQuery = useQuery({
    queryKey: ["animal-history", id],
    queryFn: () => api.getAnimalHistory(id as string),
    enabled: Boolean(id),
  })
  const [selectedStatus, setSelectedStatus] = useState<AnimalStatus | null>(null)
  const [confirmStatus, setConfirmStatus] = useState(false)

  const statusMutation = useMutation({
    mutationFn: (status: AnimalStatus) => api.changeAnimalStatus(id as string, status),
    onSuccess: (animal) => {
      queryClient.setQueryData(["animal", id], animal)
      setSelectedStatus(animal.status)
      setConfirmStatus(false)
      void queryClient.invalidateQueries({ queryKey: ["animals"] })
      void queryClient.invalidateQueries({ queryKey: ["animal-history", id] })
    },
  })

  if (animalQuery.isPending) {
    return <PageSpinner label="Cargando ficha…" />
  }

  if (animalQuery.isError) {
    return (
      <div className="space-y-4">
        <BackLink />
        <ErrorState message={apiErrorMessage(animalQuery.error)} />
      </div>
    )
  }

  const animal = animalQuery.data
  const statusSelection = selectedStatus ?? animal.status

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <BackLink />
      <PageHeader
        title={animal.code}
        subtitle={animal.name ?? "Ficha individual del cerdo"}
        actions={
          <Link
            to={`/animales/${animal.id}/editar`}
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-[#CFD8D1] bg-white px-4 py-2 text-sm font-semibold text-[#17211B] transition hover:bg-[#F2F5F2]"
          >
            <Pencil className="h-4 w-4" aria-hidden="true" />
            Editar datos
          </Link>
        }
      />

      <div className="grid gap-5 lg:grid-cols-[1.35fr_1fr]">
        <Card className="space-y-5">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={animal.status} />
            <PurposeBadge purpose={animal.production_purpose} />
          </div>

          <dl className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2">
            <DetailItem label="Identificador" value={animal.code} />
            <DetailItem label="Nombre o alias" value={animal.name} />
            <DetailItem label="Sexo" value={animal.sex} />
            <DetailItem
              label="Edad"
              value={ageLabel(animal.age_days, animal.birth_date_is_estimated)}
            />
            <DetailItem
              label="Fecha de nacimiento"
              value={`${formatDate(animal.birth_date)}${
                animal.birth_date_is_estimated ? " (estimada)" : ""
              }`}
            />
            <DetailItem label="Origen" value={animal.origin} />
            <DetailItem label="Fecha de alta" value={formatDate(animal.entry_date)} />
            <DetailItem label="Fecha de baja" value={formatDate(animal.exit_date)} />
          </dl>

          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-[#66736A]">Notas</dt>
            <dd className="mt-1 whitespace-pre-wrap text-sm text-[#34443A]">
              {animal.notes || "Sin notas registradas."}
            </dd>
          </div>
        </Card>

        <div className="space-y-5">
          <Card className="space-y-4">
            <div>
              <h2 className="text-lg font-semibold">Cambiar estado</h2>
              <p className="mt-1 text-sm text-[#66736A]">
                El historial y los datos del cerdo se conservan.
              </p>
            </div>

            <label htmlFor="quick-status" className="block text-sm font-medium text-[#34443A]">
              Estado
            </label>
            <Select
              id="quick-status"
              value={statusSelection}
              onChange={(event) => setSelectedStatus(event.target.value as AnimalStatus)}
            >
              {STATUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>

            <Button
              className="w-full"
              disabled={statusMutation.isPending || statusSelection === animal.status}
              onClick={() => setConfirmStatus(true)}
            >
              {statusMutation.isPending ? "Actualizando…" : "Actualizar estado"}
            </Button>

            {statusMutation.isError ? (
              <ErrorState message={apiErrorMessage(statusMutation.error)} />
            ) : null}
            {statusMutation.isSuccess ? (
              <p role="status" className="text-sm font-medium text-[#1D633F]">
                Estado actualizado correctamente.
              </p>
            ) : null}
          </Card>

          <Card className="space-y-3">
            <div className="flex items-center gap-2">
              <History className="h-4 w-4 text-[#66736A]" aria-hidden="true" />
              <h2 className="text-lg font-semibold">Historial</h2>
            </div>
            {historyQuery.isPending ? (
              <p className="text-sm text-[#66736A]">Cargando historial…</p>
            ) : null}
            {historyQuery.isError ? (
              <ErrorState message={apiErrorMessage(historyQuery.error)} />
            ) : null}
            {historyQuery.data?.length === 0 ? (
              <p className="text-sm text-[#66736A]">Todavía no hay cambios registrados.</p>
            ) : null}
            {historyQuery.data && historyQuery.data.length > 0 ? (
              <ol className="space-y-3">
                {historyQuery.data.map((entry) => (
                  <li key={entry.id} className="border-l-2 border-[#D8E0DA] pl-3">
                    <p className="text-sm font-medium text-[#34443A]">{historyText(entry)}</p>
                    <p className="mt-0.5 text-xs text-[#66736A]">
                      {formatDateTime(entry.created_at)}
                      {entry.username ? ` · ${entry.username}` : ""}
                    </p>
                  </li>
                ))}
              </ol>
            ) : null}
          </Card>
        </div>
      </div>

      <ConfirmDialog
        open={confirmStatus}
        title="Cambiar estado del cerdo"
        description={`El nuevo estado será “${statusLabel(statusSelection)}”. El historial y los datos del cerdo se conservan; el cambio queda registrado con fecha y usuario.`}
        confirmLabel="Cambiar estado"
        destructive={statusSelection !== "active"}
        loading={statusMutation.isPending}
        onConfirm={() => statusMutation.mutate(statusSelection)}
        onCancel={() => setConfirmStatus(false)}
      >
        {statusMutation.isError ? (
          <ErrorState message={apiErrorMessage(statusMutation.error)} />
        ) : null}
      </ConfirmDialog>
    </div>
  )
}

function DetailItem({ label, value }: { label: string; value: string | null | undefined }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-[#66736A]">{label}</dt>
      <dd className="mt-1 text-[#17211B]">{value || "No registrado"}</dd>
    </div>
  )
}

function historyText(entry: AnimalHistoryEntry) {
  if (entry.action === "animal.created") return "Cerdo registrado"
  if (entry.action === "animal.status_changed") {
    const before = entry.before_data?.status
    const after = entry.after_data?.status
    if (typeof before === "string" && typeof after === "string") {
      return `Estado cambiado de ${statusLabel(before as AnimalStatus)} a ${statusLabel(
        after as AnimalStatus,
      )}`
    }
    return "Estado actualizado"
  }
  if (entry.action === "animal.updated") {
    const beforePurpose = entry.before_data?.production_purpose
    const afterPurpose = entry.after_data?.production_purpose
    if (typeof beforePurpose === "string" && typeof afterPurpose === "string") {
      if (beforePurpose !== afterPurpose) {
        return `Finalidad cambiada de ${purposeLabel(
          beforePurpose as (typeof PURPOSE_OPTIONS)[number]["value"],
        )} a ${purposeLabel(afterPurpose as (typeof PURPOSE_OPTIONS)[number]["value"])}`
      }
    }
    return "Datos del cerdo actualizados"
  }
  return "Cambio registrado"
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
