import { useQuery } from "@tanstack/react-query"
import { AlertTriangle, ArrowRight, Beaker, PiggyBank, Plus, Receipt, Wheat } from "lucide-react"
import { useState, type ReactNode } from "react"
import { Link } from "react-router-dom"

import { api, apiErrorMessage } from "../lib/api"
import { formatDate, formatKg, formatMoney, todayInputValue } from "../lib/utils"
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
} from "../components/ui"

function monthStartInputValue() {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, "0")
  return `${year}-${month}-01`
}

function IndicatorCard({
  title,
  value,
  hint,
  icon: Icon,
  to,
  children,
}: {
  title: string
  value: string
  hint?: string
  icon: typeof PiggyBank
  to?: string
  children?: ReactNode
}) {
  const body = (
    <>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-sm font-medium text-[#66736A]">{title}</p>
          <p className="mt-1 text-2xl font-bold tracking-tight text-[#17211B] sm:text-3xl">
            {value}
          </p>
          {hint ? <p className="mt-1 text-xs text-[#8A968E]">{hint}</p> : null}
        </div>
        <span className="rounded-full bg-[#EDF2EE] p-2.5 text-[#174B3A]">
          <Icon className="h-5 w-5" aria-hidden="true" />
        </span>
      </div>
      {children}
    </>
  )

  if (to) {
    return (
      <Link
        to={to}
        className="block rounded-xl border border-[#E2E8E3] bg-white p-4 shadow-sm transition hover:border-[#B9CDBF] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#174B3A] sm:p-5"
      >
        {body}
        <span className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-[#174B3A]">
          Ver detalle
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </span>
      </Link>
    )
  }

  return <Card className="p-4 sm:p-5">{body}</Card>
}

export function DashboardPage() {
  const [fromDate, setFromDate] = useState(monthStartInputValue())
  const [toDate, setToDate] = useState(todayInputValue())

  const summaryQuery = useQuery({
    queryKey: ["dashboard-summary", fromDate, toDate],
    queryFn: () => api.getDashboardSummary(fromDate || undefined, toDate || undefined),
  })

  const periodLabel =
    fromDate || toDate
      ? `${fromDate ? formatDate(fromDate) : "inicio"} – ${toDate ? formatDate(toDate) : "hoy"}`
      : "Todo el histórico"

  if (summaryQuery.isPending) return <PageSpinner label="Cargando indicadores…" />
  if (summaryQuery.isError) {
    return (
      <div className="space-y-4">
        <PageHeader title="Panel" subtitle="Indicadores reales de la granja." />
        <ErrorState message={apiErrorMessage(summaryQuery.error)} />
        <Button variant="secondary" onClick={() => void summaryQuery.refetch()}>
          Reintentar
        </Button>
      </div>
    )
  }

  const summary = summaryQuery.data
  const hasAnimals = summary.active_animals > 0

  return (
    <div className="space-y-5">
      <PageHeader
        title="Panel"
        subtitle="Indicadores reales de la granja. Sin valores ficticios: todo proviene de registros vigentes."
        actions={
          <>
            <ButtonLink to="/alimentacion/registro" variant="secondary">
              <Wheat className="h-4 w-4" aria-hidden="true" />
              Registrar alimentación
            </ButtonLink>
            <ButtonLink to="/animales/nuevo">
              <Plus className="h-4 w-4" aria-hidden="true" />
              Nuevo cerdo
            </ButtonLink>
          </>
        }
      />

      <Card className="space-y-3">
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Desde" htmlFor="dash_from" className="flex-1 sm:max-w-44">
            <Input
              id="dash_from"
              type="date"
              value={fromDate}
              onChange={(event) => setFromDate(event.target.value)}
            />
          </Field>
          <Field label="Hasta" htmlFor="dash_to" className="flex-1 sm:max-w-44">
            <Input
              id="dash_to"
              type="date"
              value={toDate}
              onChange={(event) => setToDate(event.target.value)}
            />
          </Field>
          <Button variant="ghost" onClick={() => setFromDate("")} className="sm:mb-0.5">
            Histórico completo
          </Button>
        </div>
        <p className="text-sm text-[#66736A]">
          Período de alimentación y gastos: <span className="font-semibold">{periodLabel}</span>
        </p>
      </Card>

      {!hasAnimals ? (
        <EmptyState
          icon={PiggyBank}
          title="Todavía no hay cerdos registrados"
          description="Registra el primer cerdo para ver sus indicadores, su etapa de alimentación y sus costos."
          action={
            <ButtonLink to="/animales/nuevo">
              <Plus className="h-4 w-4" aria-hidden="true" />
              Registrar cerdo
            </ButtonLink>
          }
        />
      ) : null}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <IndicatorCard
          title="Cerdos activos"
          value={String(summary.active_animals)}
          hint="Estado activo en la ficha individual"
          icon={PiggyBank}
          to="/animales?status=active"
        />

        <IndicatorCard
          title="Concentrado disponible"
          value={formatKg(summary.feed_stock_total_kg)}
          hint={`${summary.feed_products.length} concentrado(s) con stock`}
          icon={Beaker}
          to="/fabricacion"
        >
          {summary.feed_products.length > 0 ? (
            <ul className="mt-3 space-y-1 border-t border-[#EEF1EE] pt-3 text-sm">
              {summary.feed_products.map((product) => (
                <li key={product.id} className="flex items-center justify-between gap-2">
                  <span className="truncate text-[#526157]">{product.name}</span>
                  <span className="shrink-0 font-medium">{formatKg(product.stock_kg)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 border-t border-[#EEF1EE] pt-3 text-sm text-[#66736A]">
              Aún no hay concentrado fabricado.
            </p>
          )}
        </IndicatorCard>

        <IndicatorCard
          title="Gastos del período"
          value={formatMoney(summary.expenses_total_hnl)}
          hint={`${summary.expense_count} gasto(s) vigente(s)`}
          icon={Receipt}
          to="/gastos"
        />

        <IndicatorCard
          title="Alimentación del período"
          value={formatMoney(summary.feeding_cost_hnl)}
          hint={`${summary.feeding_record_count} registro(s) vigente(s)`}
          icon={Wheat}
          to="/alimentacion/historial"
        >
          <p className="mt-3 border-t border-[#EEF1EE] pt-3 text-sm text-[#526157]">
            Consumo registrado:{" "}
            <span className="font-semibold">{formatKg(summary.feeding_consumed_kg)}</span>
          </p>
        </IndicatorCard>

        <Card className="p-4 sm:p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="text-sm font-medium text-[#66736A]">Ingredientes bajo mínimo</p>
              <p className="mt-1 text-2xl font-bold tracking-tight text-[#17211B] sm:text-3xl">
                {summary.ingredients_below_reorder.length}
              </p>
              <p className="mt-1 text-xs text-[#8A968E]">
                Stock por debajo del nivel mínimo configurado
              </p>
            </div>
            <span
              className={
                summary.ingredients_below_reorder.length > 0
                  ? "rounded-full bg-[#FFF4E0] p-2.5 text-[#7A5212]"
                  : "rounded-full bg-[#EDF2EE] p-2.5 text-[#174B3A]"
              }
            >
              {summary.ingredients_below_reorder.length > 0 ? (
                <AlertTriangle className="h-5 w-5" aria-hidden="true" />
              ) : (
                <Beaker className="h-5 w-5" aria-hidden="true" />
              )}
            </span>
          </div>

          {summary.ingredients_below_reorder.length > 0 ? (
            <ul className="mt-3 space-y-1 border-t border-[#EEF1EE] pt-3 text-sm">
              {summary.ingredients_below_reorder.map((ingredient) => (
                <li key={ingredient.id} className="flex items-center justify-between gap-2">
                  <span className="truncate text-[#526157]">{ingredient.name}</span>
                  <span className="shrink-0 font-medium text-[#7A5212]">
                    {formatKg(ingredient.current_stock_kg)} /{" "}
                    {formatKg(ingredient.reorder_level_kg)}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 border-t border-[#EEF1EE] pt-3 text-sm text-[#1D633F]">
              Ningún ingrediente está bajo su nivel mínimo.
            </p>
          )}
          <Link
            to="/ingredientes"
            className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-[#174B3A] hover:underline"
          >
            Ver ingredientes
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </Card>

        <Card className="p-4 sm:p-5">
          <p className="text-sm font-medium text-[#66736A]">Cerdos por etapa</p>
          <p className="mt-1 text-2xl font-bold tracking-tight text-[#17211B] sm:text-3xl">
            {summary.animals_by_stage.reduce((sum, item) => sum + item.animal_count, 0)}
          </p>
          <p className="mt-1 text-xs text-[#8A968E]">
            Etapa calculada por edad o asignación; no implica consumo registrado.
          </p>
          {summary.animals_by_stage.length > 0 ? (
            <ul className="mt-3 space-y-1 border-t border-[#EEF1EE] pt-3 text-sm">
              {summary.animals_by_stage.map((item) => (
                <li
                  key={item.stage_id ?? "sin-etapa"}
                  className="flex items-center justify-between gap-2"
                >
                  <span className="truncate text-[#526157]">
                    {item.stage_name ?? "Sin etapa calculada"}
                  </span>
                  <span className="shrink-0 font-medium">{item.animal_count}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 border-t border-[#EEF1EE] pt-3 text-sm text-[#66736A]">
              Sin etapas calculadas todavía.
            </p>
          )}
          <Link
            to="/programa-alimentacion"
            className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-[#174B3A] hover:underline"
          >
            Ver programa de alimentación
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </Card>
      </div>

      <div className="flex flex-wrap gap-2">
        <ButtonLink to="/gastos/nueva" variant="secondary">
          <Receipt className="h-4 w-4" aria-hidden="true" />
          Nuevo gasto
        </ButtonLink>
        <ButtonLink to="/ingredientes/nuevo" variant="secondary">
          <Beaker className="h-4 w-4" aria-hidden="true" />
          Nuevo ingrediente
        </ButtonLink>
        <ButtonLink to="/reportes" variant="secondary">
          Ver reportes
        </ButtonLink>
      </div>
    </div>
  )
}
