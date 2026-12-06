import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { History, Pencil, Plus, Wheat, XCircle } from "lucide-react"
import { useState, type FormEvent } from "react"

import { api, apiErrorMessage } from "../lib/api"
import { formatDate, formatKg, formatDateTime, newIdempotencyKey } from "../lib/utils"
import { ConfirmDialog } from "../components/ConfirmDialog"
import { useToast } from "../components/Toast"
import {
  Button,
  ButtonLink,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Input,
  PageHeader,
  PageSpinner,
  Select,
} from "../components/ui"
import type { FeedingRecord, FeedingRecordPayload } from "../types/feeding"

function kg(value: string | number) {
  return formatKg(value)
}

interface CorrectionIndividual {
  delivered: string
  leftover: string
}

interface CorrectionState {
  record: FeedingRecord
  reason: string
  delivered: string
  leftover: string
  individuals: Record<string, CorrectionIndividual>
  idempotencyKey: string
}

export function FeedingHistoryPage() {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [fromDate, setFromDate] = useState("")
  const [toDate, setToDate] = useState("")
  const [animalId, setAnimalId] = useState("")
  const [page, setPage] = useState(1)
  const [voidTarget, setVoidTarget] = useState<FeedingRecord | null>(null)
  const [voidReason, setVoidReason] = useState("")
  const [actionError, setActionError] = useState<string | null>(null)
  const [correction, setCorrection] = useState<CorrectionState | null>(null)

  const recordsQuery = useQuery({
    queryKey: ["feeding-records", fromDate, toDate, animalId, page],
    queryFn: () =>
      api.listFeedingRecords({
        from_date: fromDate || undefined,
        to_date: toDate || undefined,
        animal_id: animalId || undefined,
        page,
        page_size: 20,
      }),
  })

  const summaryQuery = useQuery({
    queryKey: ["feeding-summary", fromDate, toDate, animalId],
    queryFn: () =>
      api.getFeedingSummary({
        from_date: fromDate || undefined,
        to_date: toDate || undefined,
        animal_id: animalId || undefined,
      }),
  })

  const animalsQuery = useQuery({
    queryKey: ["animals", "all", "feeding-history"],
    queryFn: () => api.listAnimals({ page: 1, page_size: 100 }),
  })

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["feeding-records"] })
    void queryClient.invalidateQueries({ queryKey: ["feeding-summary"] })
  }

  const voidMutation = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) =>
      api.voidFeedingRecord(id, reason),
    onSuccess: () => {
      invalidate()
      setVoidTarget(null)
      setVoidReason("")
      setActionError(null)
      toast.success("Registro anulado. Los totales ya no lo incluyen.")
    },
    onError: (error) => setActionError(apiErrorMessage(error)),
  })

  const correctMutation = useMutation({
    mutationFn: ({
      id,
      reason,
      payload,
    }: {
      id: string
      reason: string
      payload: FeedingRecordPayload
    }) => api.correctFeedingRecord(id, reason, payload),
    onSuccess: () => {
      invalidate()
      setCorrection(null)
      setActionError(null)
      toast.success("Corrección guardada: se creó un registro nuevo y el anterior quedó anulado.")
    },
    onError: (error) => setActionError(apiErrorMessage(error)),
  })

  function startCorrection(record: FeedingRecord) {
    setActionError(null)
    const individuals: Record<string, CorrectionIndividual> = {}
    for (const item of record.animals) {
      individuals[item.animal_id] = {
        delivered: item.delivered_share_kg,
        leftover: item.leftover_share_kg,
      }
    }
    setCorrection({
      record,
      reason: "",
      delivered: record.quantity_delivered_kg,
      leftover: record.leftover_kg,
      individuals,
      idempotencyKey: newIdempotencyKey(),
    })
  }

  function handleCorrectionSubmit(event: FormEvent) {
    event.preventDefault()
    if (!correction) return
    const { record } = correction
    if (!correction.reason.trim()) {
      setActionError("Indica el motivo de la corrección.")
      return
    }

    const payload: FeedingRecordPayload = {
      feeding_date: record.feeding_date,
      feed_product_id: record.feed_product_id,
      record_mode: record.record_mode,
      notes: record.notes,
      idempotency_key: correction.idempotencyKey,
      animals: [],
    }

    if (record.record_mode === "group") {
      payload.quantity_delivered_kg = correction.delivered
      payload.leftover_kg = correction.leftover
      payload.animals = record.animals.map((item) => ({ animal_id: item.animal_id }))
    } else {
      payload.animals = record.animals.map((item) => ({
        animal_id: item.animal_id,
        delivered_kg: correction.individuals[item.animal_id]?.delivered ?? "0",
        leftover_kg: correction.individuals[item.animal_id]?.leftover ?? "0",
      }))
    }

    correctMutation.mutate({
      id: record.id,
      reason: correction.reason.trim(),
      payload,
    })
  }

  if (recordsQuery.isLoading || summaryQuery.isLoading) {
    return <PageSpinner label="Cargando historial…" />
  }
  if (recordsQuery.isError) return <ErrorState message={apiErrorMessage(recordsQuery.error)} />

  const records = recordsQuery.data?.items ?? []
  const total = recordsQuery.data?.total ?? 0
  const pageSize = recordsQuery.data?.page_size ?? 20
  const summary = summaryQuery.data
  const totalPages = Math.max(1, Math.ceil(total / pageSize))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Historial de alimentación"
        subtitle="Consumo real registrado por cerdo, etapa y grupo. Los registros anulados se conservan con trazabilidad."
        actions={
          <ButtonLink to="/alimentacion/registro">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Nuevo registro
          </ButtonLink>
        }
      />

      <Card className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <Field label="Desde" htmlFor="from_date">
          <Input
            id="from_date"
            type="date"
            value={fromDate}
            onChange={(event) => {
              setFromDate(event.target.value)
              setPage(1)
            }}
          />
        </Field>
        <Field label="Hasta" htmlFor="to_date">
          <Input
            id="to_date"
            type="date"
            value={toDate}
            onChange={(event) => {
              setToDate(event.target.value)
              setPage(1)
            }}
          />
        </Field>
        <Field label="Cerdo" htmlFor="animal_filter">
          <Select
            id="animal_filter"
            value={animalId}
            onChange={(event) => {
              setAnimalId(event.target.value)
              setPage(1)
            }}
          >
            <option value="">Todos los cerdos</option>
            {(animalsQuery.data?.items ?? []).map((animal) => (
              <option key={animal.id} value={animal.id}>
                {animal.code}
              </option>
            ))}
          </Select>
        </Field>
      </Card>

      {summary ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <Card className="space-y-1">
            <p className="text-sm text-[#66736A]">Consumo total del grupo</p>
            <p className="text-3xl font-bold text-[#174B3A]">{kg(summary.group_total_kg)}</p>
            <p className="text-xs text-[#8A968E]">
              {summary.from_date || summary.to_date
                ? `Período: ${summary.from_date ? formatDate(summary.from_date) : "inicio"} – ${
                    summary.to_date ? formatDate(summary.to_date) : "hoy"
                  }`
                : "Todo el período registrado"}
            </p>
          </Card>

          <Card className="space-y-2">
            <h2 className="font-semibold">Consumo por etapa</h2>
            {summary.by_stage.length === 0 ? (
              <p className="text-sm text-[#66736A]">Sin consumo en el período.</p>
            ) : (
              <ul className="space-y-1.5">
                {summary.by_stage.map((item) => (
                  <li
                    key={item.stage_id ?? "sin-etapa"}
                    className="flex items-center justify-between text-sm"
                  >
                    <span>{item.stage_name ?? "Sin etapa calculada"}</span>
                    <span className="font-semibold">{kg(item.consumed_kg)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card className="space-y-2">
            <h2 className="font-semibold">Consumo acumulado por cerdo</h2>
            {summary.by_animal.length === 0 ? (
              <p className="text-sm text-[#66736A]">Sin consumo en el período.</p>
            ) : (
              <ul className="max-h-56 space-y-1.5 overflow-y-auto">
                {summary.by_animal.map((item) => (
                  <li key={item.animal_id} className="flex items-center justify-between text-sm">
                    <span>{item.animal_code}</span>
                    <span className="font-semibold">{kg(item.consumed_kg)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      ) : null}

      {actionError ? <ErrorState message={actionError} /> : null}

      <div className="space-y-4">
        <h2 className="text-lg font-semibold">Registros</h2>
        {records.length === 0 ? (
          <EmptyState
            icon={Wheat}
            title="Sin registros"
            description="Aún no hay alimentación registrada con estos filtros."
            action={
              <ButtonLink to="/alimentacion/registro" variant="secondary">
                Registrar alimentación
              </ButtonLink>
            }
          />
        ) : (
          <ul className="space-y-4">
            {records.map((record) => (
              <li key={record.id}>
                <Card className="space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="flex flex-wrap items-center gap-2 font-semibold">
                        <History className="h-4 w-4 text-[#174B3A]" aria-hidden="true" />
                        {formatDate(record.feeding_date)}
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                            record.status === "posted"
                              ? "bg-[#E5F0E8] text-[#174B3A]"
                              : "bg-[#FDECEC] text-[#9B2C2C]"
                          }`}
                        >
                          {record.status === "posted" ? "Vigente" : "Anulado"}
                        </span>
                        <span className="rounded-full bg-[#EDF2EE] px-2.5 py-0.5 text-xs text-[#526157]">
                          {record.record_mode === "group" ? "Grupo" : "Individual"}
                        </span>
                      </p>
                      <p className="text-sm text-[#66736A]">
                        {record.feed_product_name ?? "Concentrado"} · {record.animals.length}{" "}
                        cerdo(s)
                      </p>
                      {record.status === "voided" && record.void_reason ? (
                        <p className="text-sm text-[#9B2C2C]">Motivo: {record.void_reason}</p>
                      ) : null}
                      {record.corrects_record_id ? (
                        <p className="text-xs text-[#8A968E]">Corrige un registro anterior.</p>
                      ) : null}
                    </div>
                    <div className="text-right">
                      <p className="text-xl font-bold text-[#174B3A]">
                        {kg(record.quantity_consumed_kg)}
                      </p>
                      <p className="text-xs text-[#66736A]">
                        {kg(record.quantity_delivered_kg)} – sobrante {kg(record.leftover_kg)}
                      </p>
                    </div>
                  </div>

                  <ul className="space-y-1.5 rounded-lg bg-[#F7F8F6] p-3">
                    {record.animals.map((item) => (
                      <li
                        key={item.animal_id}
                        className="flex flex-wrap items-center justify-between gap-2 text-sm"
                      >
                        <span>
                          {item.animal_code}
                          <span className="ml-2 text-xs text-[#66736A]">
                            {item.stage_name ?? "sin etapa"}
                          </span>
                        </span>
                        <span className="font-medium">{kg(item.consumed_share_kg)}</span>
                      </li>
                    ))}
                  </ul>

                  {record.notes ? (
                    <p className="text-sm text-[#526157]">Notas: {record.notes}</p>
                  ) : null}

                  {record.status === "posted" ? (
                    <div className="flex flex-wrap gap-2">
                      <Button variant="secondary" onClick={() => startCorrection(record)}>
                        <Pencil className="h-4 w-4" aria-hidden="true" />
                        Corregir
                      </Button>
                      <Button
                        variant="ghost"
                        className="text-[#9B2C2C] hover:bg-[#FDECEC]"
                        onClick={() => {
                          setVoidTarget(record)
                          setVoidReason("")
                          setActionError(null)
                        }}
                      >
                        <XCircle className="h-4 w-4" aria-hidden="true" />
                        Anular
                      </Button>
                    </div>
                  ) : null}
                  <p className="text-xs text-[#8A968E]">
                    Registrado {formatDateTime(record.created_at)}
                  </p>
                </Card>
              </li>
            ))}
          </ul>
        )}

        {totalPages > 1 ? (
          <div className="flex items-center justify-center gap-3">
            <Button
              variant="secondary"
              disabled={page <= 1}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
            >
              Anterior
            </Button>
            <span className="text-sm text-[#66736A]">
              Página {page} de {totalPages}
            </span>
            <Button
              variant="secondary"
              disabled={page >= totalPages}
              onClick={() => setPage((current) => Math.min(totalPages, current + 1))}
            >
              Siguiente
            </Button>
          </div>
        ) : null}
      </div>

      <ConfirmDialog
        open={voidTarget !== null}
        title={
          voidTarget
            ? `Anular registro del ${formatDate(voidTarget.feeding_date)}`
            : "Anular registro"
        }
        description="El registro no se borra: queda anulado con motivo y usuario. Los totales se recalculan sin él."
        confirmLabel="Anular registro"
        destructive
        loading={voidMutation.isPending}
        disabled={!voidReason.trim()}
        onConfirm={() => {
          if (voidTarget) voidMutation.mutate({ id: voidTarget.id, reason: voidReason.trim() })
        }}
        onCancel={() => {
          setVoidTarget(null)
          setVoidReason("")
          setActionError(null)
        }}
      >
        <div className="space-y-3">
          <Field label="Motivo de la anulación" htmlFor="void_reason" required>
            <Input
              id="void_reason"
              value={voidReason}
              onChange={(event) => setVoidReason(event.target.value)}
              placeholder="Ej. Captura incorrecta"
              required
            />
          </Field>
          {actionError ? <ErrorState message={actionError} /> : null}
        </div>
      </ConfirmDialog>

      {correction ? (
        <div role="region" aria-label="Corregir registro">
          <Card className="space-y-3">
            <h2 className="font-semibold">
              Corregir registro del {formatDate(correction.record.feeding_date)}
            </h2>
            <p className="text-sm text-[#66736A]">
              Se creará un registro nuevo con los valores corregidos y el original quedará anulado
              enlazado a este. Los totales usarán solo el registro vigente.
            </p>
            <form onSubmit={handleCorrectionSubmit} className="space-y-3">
              {correction.record.record_mode === "group" ? (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <Field label="Entregado (kg)" htmlFor="corr_delivered" required>
                    <Input
                      id="corr_delivered"
                      type="number"
                      min={0}
                      step="0.0001"
                      inputMode="decimal"
                      value={correction.delivered}
                      onChange={(event) =>
                        setCorrection({ ...correction, delivered: event.target.value })
                      }
                      required
                    />
                  </Field>
                  <Field
                    label="Sobrante (kg)"
                    htmlFor="corr_leftover"
                    required
                    hint="Escribe 0 si no hubo sobrante."
                  >
                    <Input
                      id="corr_leftover"
                      type="number"
                      min={0}
                      step="0.0001"
                      inputMode="decimal"
                      value={correction.leftover}
                      onChange={(event) =>
                        setCorrection({ ...correction, leftover: event.target.value })
                      }
                      required
                    />
                  </Field>
                </div>
              ) : (
                <ul className="space-y-3">
                  {correction.record.animals.map((item) => {
                    const entry = correction.individuals[item.animal_id] ?? {
                      delivered: "0",
                      leftover: "0",
                    }
                    return (
                      <li
                        key={item.animal_id}
                        className="grid grid-cols-1 gap-3 rounded-lg border border-[#E2E8E3] p-3 sm:grid-cols-3"
                      >
                        <div className="flex items-center font-semibold">{item.animal_code}</div>
                        <Field label="Entregado (kg)" htmlFor={`corr_d_${item.animal_id}`}>
                          <Input
                            id={`corr_d_${item.animal_id}`}
                            type="number"
                            min={0}
                            step="0.0001"
                            inputMode="decimal"
                            value={entry.delivered}
                            onChange={(event) =>
                              setCorrection({
                                ...correction,
                                individuals: {
                                  ...correction.individuals,
                                  [item.animal_id]: { ...entry, delivered: event.target.value },
                                },
                              })
                            }
                          />
                        </Field>
                        <Field label="Sobrante (kg)" htmlFor={`corr_l_${item.animal_id}`}>
                          <Input
                            id={`corr_l_${item.animal_id}`}
                            type="number"
                            min={0}
                            step="0.0001"
                            inputMode="decimal"
                            value={entry.leftover}
                            onChange={(event) =>
                              setCorrection({
                                ...correction,
                                individuals: {
                                  ...correction.individuals,
                                  [item.animal_id]: { ...entry, leftover: event.target.value },
                                },
                              })
                            }
                          />
                        </Field>
                      </li>
                    )
                  })}
                </ul>
              )}
              <Field label="Motivo de la corrección" htmlFor="corr_reason" required>
                <Input
                  id="corr_reason"
                  value={correction.reason}
                  onChange={(event) => setCorrection({ ...correction, reason: event.target.value })}
                  placeholder="Ej. Se pesó mal el sobrante"
                  required
                />
              </Field>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="submit"
                  disabled={correctMutation.isPending || !correction.reason.trim()}
                >
                  {correctMutation.isPending ? "Guardando…" : "Confirmar corrección"}
                </Button>
                <Button type="button" variant="ghost" onClick={() => setCorrection(null)}>
                  Cancelar
                </Button>
              </div>
            </form>
          </Card>
        </div>
      ) : null}

      <p className="text-xs text-[#8A968E]">
        Los valores mostrados provienen exclusivamente de registros reales; las raciones de etapa
        son planificadas y no se convierten en consumo.
      </p>
    </div>
  )
}
