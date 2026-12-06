import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, Ban, History, Pencil } from "lucide-react"
import { useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatDate, formatDateTime, formatMoney } from "../lib/utils"
import { COST_BEHAVIOR_LABELS } from "../types/expense"
import type { ExpenseHistoryEntry } from "../types/expense"
import { ConfirmDialog } from "../components/ConfirmDialog"
import { useToast } from "../components/Toast"
import {
  Button,
  ButtonLink,
  Card,
  ErrorState,
  Field,
  PageHeader,
  PageSpinner,
  Textarea,
} from "../components/ui"

export function ExpenseDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const toast = useToast()
  const [confirmVoid, setConfirmVoid] = useState(false)
  const [voidReason, setVoidReason] = useState("")
  const [actionError, setActionError] = useState<string | null>(null)

  const expenseQuery = useQuery({
    queryKey: ["expense", id],
    queryFn: () => api.getExpense(id as string),
    enabled: Boolean(id),
  })

  const historyQuery = useQuery({
    queryKey: ["expense-history", id],
    queryFn: () => api.getExpenseHistory(id as string),
    enabled: Boolean(id),
  })

  const voidMutation = useMutation({
    mutationFn: (reason: string) => api.voidExpense(id as string, reason),
    onSuccess: (expense) => {
      void queryClient.invalidateQueries({ queryKey: ["expenses"] })
      void queryClient.invalidateQueries({ queryKey: ["animal-costs-report"] })
      void queryClient.invalidateQueries({ queryKey: ["expense", expense.id] })
      void queryClient.invalidateQueries({ queryKey: ["expense-history", expense.id] })
      setConfirmVoid(false)
      setVoidReason("")
      toast.success("Gasto anulado. El registro se conserva para auditoría.")
    },
    onError: (error) => setActionError(apiErrorMessage(error)),
  })

  if (expenseQuery.isPending) return <PageSpinner label="Cargando gasto…" />
  if (expenseQuery.isError || !expenseQuery.data) {
    return <ErrorState message={apiErrorMessage(expenseQuery.error)} />
  }

  const expense = expenseQuery.data
  const isDirect = expense.cost_behavior === "direct_animal"

  return (
    <div className="space-y-5">
      <Link
        to="/gastos"
        className="inline-flex min-h-10 items-center gap-2 text-sm font-medium text-[#174B3A] hover:underline"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Volver al listado
      </Link>

      <PageHeader
        title={expense.description}
        subtitle={`${formatDate(expense.expense_date)} · ${expense.category_name}`}
        actions={
          expense.status === "posted" ? (
            <>
              <ButtonLink to={`/gastos/${expense.id}/editar`} variant="secondary">
                <Pencil className="h-4 w-4" aria-hidden="true" />
                Editar
              </ButtonLink>
              <Button variant="secondary" onClick={() => setConfirmVoid(true)}>
                <Ban className="h-4 w-4" aria-hidden="true" />
                Anular gasto
              </Button>
            </>
          ) : null
        }
      />

      <div className="flex flex-wrap items-center gap-2">
        <span
          className={`rounded-full px-3 py-1 text-sm font-medium ${
            expense.status === "posted"
              ? "bg-[#E5F0E8] text-[#174B3A]"
              : "bg-[#FBEAEA] text-[#9B2C2C]"
          }`}
        >
          {expense.status === "posted" ? "Vigente" : "Anulado"}
        </span>
        <span className="rounded-full bg-[#EEF2F5] px-3 py-1 text-sm font-medium text-[#34443A]">
          {COST_BEHAVIOR_LABELS[expense.cost_behavior]}
        </span>
        {expense.reference ? (
          <span className="text-sm text-[#66736A]">Referencia: {expense.reference}</span>
        ) : null}
      </div>

      {actionError ? <ErrorState message={actionError} /> : null}
      {expense.status === "voided" ? (
        <Card className="border-[#F0D7D7] bg-[#FDF7F7]">
          <p className="text-sm text-[#9B2C2C]">
            Gasto anulado{expense.void_reason ? `: ${expense.void_reason}` : "."} El registro se
            conserva para auditoría; el monto ya no cuenta en los totales.
          </p>
          {expense.voided_at ? (
            <p className="mt-1 text-xs text-[#9B2C2C]">
              Anulado el {formatDateTime(expense.voided_at)}
            </p>
          ) : null}
        </Card>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <p className="text-sm text-[#66736A]">Monto</p>
          <p className="mt-1 text-xl font-semibold">{formatMoney(expense.amount)}</p>
        </Card>
        <Card>
          <p className="text-sm text-[#66736A]">Cerdo</p>
          <p className="mt-1 text-xl font-semibold">{expense.animal_code ?? "—"}</p>
        </Card>
        <Card>
          <p className="text-sm text-[#66736A]">Método de asignación</p>
          <p className="mt-1 text-xl font-semibold">
            {expense.allocation_method === "direct"
              ? "Directo"
              : expense.allocation_method === "equal_animals"
                ? "Partes iguales"
                : (expense.allocation_method ?? "—")}
          </p>
        </Card>
      </div>

      {expense.cost_behavior === "shared_farm" && expense.allocations.length > 0 ? (
        <Card className="space-y-3">
          <h2 className="text-lg font-semibold">Reparto entre cerdos</h2>
          <p className="text-sm text-[#66736A]">
            Partes iguales al fecha del gasto; el residuo de redondeo va al primer cerdo por código
            (D-008).
          </p>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
              <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                <tr>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Cerdo
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Porción
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF1EE]">
                {expense.allocations.map((allocation) => (
                  <tr key={allocation.animal_id}>
                    <td className="px-4 py-3 font-semibold">
                      <Link
                        to={`/reportes?r=costo-acumulado&animal_id=${allocation.animal_id}`}
                        className="text-[#174B3A] hover:underline"
                      >
                        {allocation.animal_code ?? allocation.animal_id}
                      </Link>
                    </td>
                    <td className="px-4 py-3 font-medium">
                      {formatMoney(allocation.allocated_amount)}
                    </td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr className="bg-[#F1F5F2]">
                  <td className="px-4 py-3 font-semibold">Suma de porciones</td>
                  <td className="px-4 py-3 font-semibold">
                    {formatMoney(
                      expense.allocations
                        .reduce((sum, a) => sum + Number(a.allocated_amount), 0)
                        .toFixed(4),
                    )}
                  </td>
                </tr>
              </tfoot>
            </table>
          </div>
        </Card>
      ) : null}

      {isDirect && expense.animal_id ? (
        <Card>
          <Link
            to={`/reportes?r=costo-acumulado&animal_id=${expense.animal_id}`}
            className="text-sm font-medium text-[#174B3A] hover:underline"
          >
            Ver costos de este cerdo →
          </Link>
        </Card>
      ) : null}

      <Card className="space-y-3">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-[#66736A]" aria-hidden="true" />
          <h2 className="text-lg font-semibold">Historial</h2>
        </div>
        {historyQuery.isPending ? (
          <p className="text-sm text-[#66736A]">Cargando historial…</p>
        ) : null}
        {historyQuery.isError ? <ErrorState message={apiErrorMessage(historyQuery.error)} /> : null}
        {historyQuery.data?.length === 0 ? (
          <p className="text-sm text-[#66736A]">Todavía no hay cambios registrados.</p>
        ) : null}
        {historyQuery.data && historyQuery.data.length > 0 ? (
          <ol className="space-y-3">
            {historyQuery.data.map((entry) => (
              <li key={entry.id} className="border-l-2 border-[#D8E0DA] pl-3">
                <p className="text-sm font-medium text-[#34443A]">{historyText(entry)}</p>
                <p className="mt-0.5 text-xs text-[#66736A]">{formatDateTime(entry.created_at)}</p>
              </li>
            ))}
          </ol>
        ) : null}
      </Card>

      <div className="flex justify-start">
        <Button variant="ghost" onClick={() => navigate("/gastos")} aria-label="Volver a gastos">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Volver
        </Button>
      </div>

      <ConfirmDialog
        open={confirmVoid}
        title="Anular este gasto"
        description="El registro no se borra: quedará anulado con motivo y usuario, y dejará de contar en los totales."
        confirmLabel="Anular gasto"
        destructive
        loading={voidMutation.isPending}
        disabled={!voidReason.trim()}
        onConfirm={() => voidMutation.mutate(voidReason.trim())}
        onCancel={() => {
          setConfirmVoid(false)
          setVoidReason("")
          setActionError(null)
        }}
      >
        <div className="space-y-3">
          <Field
            label="Motivo de la anulación"
            htmlFor="void_reason"
            required
            hint="Obligatorio. No borra el registro; lo marca como anulado."
          >
            <Textarea
              id="void_reason"
              value={voidReason}
              onChange={(event) => setVoidReason(event.target.value)}
              placeholder="Ej. Registro duplicado"
            />
          </Field>
          {actionError ? <ErrorState message={actionError} /> : null}
        </div>
      </ConfirmDialog>
    </div>
  )
}

function historyText(entry: ExpenseHistoryEntry) {
  if (entry.action === "expense.created") return "Gasto registrado"
  if (entry.action === "expense.voided") {
    const reason = entry.after_data?.void_reason
    if (typeof reason === "string" && reason) return `Gasto anulado · ${reason}`
    return "Gasto anulado"
  }
  if (entry.action === "expense.updated") {
    const changes: string[] = []
    const before = entry.before_data ?? {}
    const after = entry.after_data ?? {}
    const labels: Record<string, string> = {
      expense_date: "Fecha",
      category_id: "Categoría",
      description: "Descripción",
      amount: "Monto",
      animal_id: "Cerdo",
      reference: "Referencia",
    }
    for (const key of Object.keys(labels)) {
      if (String(before[key] ?? "") !== String(after[key] ?? "")) {
        changes.push(labels[key])
      }
    }
    if (changes.length > 0) return `Editado: ${changes.join(", ")}`
    return "Gasto actualizado"
  }
  return "Cambio registrado"
}
