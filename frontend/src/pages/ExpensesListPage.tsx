import { useQuery } from "@tanstack/react-query"
import { Calculator, Plus, Receipt } from "lucide-react"
import { useState } from "react"
import { Link } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatDate, formatMoney } from "../lib/utils"
import { COST_BEHAVIOR_LABELS } from "../types/expense"
import type { ExpenseStatus } from "../types/expense"
import { ExpenseCategoryManager } from "../components/ExpenseCategoryManager"
import {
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

export function ExpensesListPage() {
  const [fromDate, setFromDate] = useState("")
  const [toDate, setToDate] = useState("")
  const [categoryId, setCategoryId] = useState("")
  const [status, setStatus] = useState<ExpenseStatus | "">("")

  const categoriesQuery = useQuery({
    queryKey: ["expense-categories"],
    queryFn: () => api.listExpenseCategories(true),
  })

  const expensesQuery = useQuery({
    queryKey: ["expenses", fromDate, toDate, categoryId, status],
    queryFn: () =>
      api.listExpenses({
        from_date: fromDate || undefined,
        to_date: toDate || undefined,
        category_id: categoryId || undefined,
        status: status || undefined,
        page_size: 100,
      }),
  })

  const totalPosted =
    expensesQuery.data?.items
      .filter((expense) => expense.status === "posted")
      .reduce((sum, expense) => sum + Number(expense.amount), 0) ?? 0

  return (
    <div className="space-y-6">
      <PageHeader
        title="Gastos"
        subtitle="Gastos generales, de inventario y gastos directos de animales."
        actions={
          <>
            <ButtonLink to="/reportes?r=costo-acumulado" variant="secondary">
              <Calculator className="h-4 w-4" aria-hidden="true" />
              Reporte de costos
            </ButtonLink>
            <ButtonLink to="/gastos/nueva">
              <Plus className="h-4 w-4" aria-hidden="true" />
              Nuevo gasto
            </ButtonLink>
          </>
        }
      />

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Filtros</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Desde" htmlFor="filter_from">
            <Input
              id="filter_from"
              type="date"
              value={fromDate}
              onChange={(event) => setFromDate(event.target.value)}
            />
          </Field>
          <Field label="Hasta" htmlFor="filter_to">
            <Input
              id="filter_to"
              type="date"
              value={toDate}
              onChange={(event) => setToDate(event.target.value)}
            />
          </Field>
          <Field label="Categoría" htmlFor="filter_category">
            <Select
              id="filter_category"
              value={categoryId}
              onChange={(event) => setCategoryId(event.target.value)}
            >
              <option value="">Todas</option>
              {categoriesQuery.data?.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Estado" htmlFor="filter_status">
            <Select
              id="filter_status"
              value={status}
              onChange={(event) => setStatus(event.target.value as ExpenseStatus | "")}
            >
              <option value="">Todos</option>
              <option value="posted">Vigentes</option>
              <option value="voided">Anulados</option>
            </Select>
          </Field>
        </div>
        <p className="text-sm text-[#66736A]">
          Total vigente filtrado: <span className="font-semibold">{formatMoney(totalPosted)}</span>
        </p>
      </Card>

      {expensesQuery.isPending ? <PageSpinner label="Cargando gastos…" /> : null}
      {expensesQuery.isError ? <ErrorState message={apiErrorMessage(expensesQuery.error)} /> : null}

      {expensesQuery.data && expensesQuery.data.items.length === 0 ? (
        <EmptyState
          icon={Receipt}
          title="No hay gastos registrados"
          description="Registra el primer gasto para empezar a llevar los costos de la granja."
          action={
            <ButtonLink to="/gastos/nueva">
              <Plus className="h-4 w-4" aria-hidden="true" />
              Registrar gasto
            </ButtonLink>
          }
        />
      ) : null}

      {expensesQuery.data && expensesQuery.data.items.length > 0 ? (
        <div className="space-y-3 md:hidden">
          {expensesQuery.data.items.map((expense) => (
            <Link
              key={expense.id}
              to={`/gastos/${expense.id}`}
              className="block rounded-xl border border-[#E2E8E3] bg-white p-4 shadow-sm transition hover:border-[#B9CDBF]"
            >
              <div className="flex items-start justify-between gap-3">
                <p className="font-semibold">{expense.description}</p>
                <span
                  className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                    expense.status === "posted"
                      ? "bg-[#E5F0E8] text-[#174B3A]"
                      : "bg-[#FBEAEA] text-[#9B2C2C]"
                  }`}
                >
                  {expense.status === "posted" ? "Vigente" : "Anulado"}
                </span>
              </div>
              <p className="mt-2 text-sm text-[#526157]">
                {formatDate(expense.expense_date)} · {expense.category_name}
                {expense.animal_code ? ` · Cerdo ${expense.animal_code}` : ""}
              </p>
              <p className="text-sm font-medium">{formatMoney(expense.amount)}</p>
            </Link>
          ))}
        </div>
      ) : null}

      {expensesQuery.data && expensesQuery.data.items.length > 0 ? (
        <Card className="hidden overflow-hidden p-0 md:block">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
              <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                <tr>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Fecha
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Descripción
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Categoría
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Cerdo
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Monto
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Estado
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF1EE]">
                {expensesQuery.data.items.map((expense) => (
                  <tr key={expense.id} className="transition hover:bg-[#FAFBFA]">
                    <td className="px-4 py-3">{formatDate(expense.expense_date)}</td>
                    <td className="px-4 py-3 font-semibold">
                      <Link className="text-[#174B3A] hover:underline" to={`/gastos/${expense.id}`}>
                        {expense.description}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-[#526157]">
                      {expense.category_name}
                      <span className="block text-xs text-[#8A968E]">
                        {COST_BEHAVIOR_LABELS[expense.cost_behavior]}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-[#526157]">{expense.animal_code ?? "—"}</td>
                    <td className="px-4 py-3 font-medium">{formatMoney(expense.amount)}</td>
                    <td className="px-4 py-3 text-[#526157]">
                      {expense.status === "posted" ? "Vigente" : "Anulado"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : null}

      <ExpenseCategoryManager />
    </div>
  )
}
