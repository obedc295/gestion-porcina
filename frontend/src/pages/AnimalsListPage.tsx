import { keepPreviousData, useQuery } from "@tanstack/react-query"
import {
  ChevronLeft,
  ChevronRight,
  PiggyBank,
  Plus,
  Search,
  SlidersHorizontal,
  X,
} from "lucide-react"
import { useRef, type FormEvent } from "react"
import { Link, useSearchParams } from "react-router-dom"

import { ageLabel, PURPOSE_OPTIONS, STATUS_OPTIONS } from "../lib/animal-options"
import { api, apiErrorMessage } from "../lib/api"
import {
  Button,
  ButtonLink,
  Card,
  EmptyState,
  ErrorState,
  Input,
  PageHeader,
  PageSpinner,
  PurposeBadge,
  Select,
  StatusBadge,
} from "../components/ui"
import { formatDate } from "../lib/utils"

const PAGE_SIZE = 20

export function AnimalsListPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const q = searchParams.get("q") ?? ""
  const statusParam = searchParams.get("status") ?? ""
  const purposeParam = searchParams.get("production_purpose") ?? ""
  const status = STATUS_OPTIONS.find((option) => option.value === statusParam)?.value ?? ""
  const productionPurpose =
    PURPOSE_OPTIONS.find((option) => option.value === purposeParam)?.value ?? ""
  const page = Math.max(1, Number(searchParams.get("page") ?? "1") || 1)
  const searchInputRef = useRef<HTMLInputElement>(null)

  const animalsQuery = useQuery({
    queryKey: ["animals", q, status, productionPurpose, page],
    queryFn: () =>
      api.listAnimals({
        q,
        status,
        production_purpose: productionPurpose,
        page,
        page_size: PAGE_SIZE,
      }),
    placeholderData: keepPreviousData,
  })

  const totalPages = Math.max(1, Math.ceil((animalsQuery.data?.total ?? 0) / PAGE_SIZE))
  const hasFilters = Boolean(q || status || productionPurpose)

  function updateParam(key: string, value: string) {
    const next = new URLSearchParams(searchParams)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== "page") next.delete("page")
    setSearchParams(next, { replace: true })
  }

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    updateParam("q", searchInputRef.current?.value.trim() ?? "")
  }

  function clearFilters() {
    setSearchParams({}, { replace: true })
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Cerdos"
        subtitle="Registra, busca y consulta la ficha individual de cada cerdo."
        actions={
          <ButtonLink to="/animales/nuevo">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Nuevo cerdo
          </ButtonLink>
        }
      />

      <Card className="space-y-4">
        <form onSubmit={handleSearch} className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#66736A]"
              aria-hidden="true"
            />
            <Input
              key={q}
              ref={searchInputRef}
              defaultValue={q}
              placeholder="Buscar por identificador o nombre"
              aria-label="Buscar cerdos"
              className="pl-9"
            />
          </div>
          <Button type="submit" variant="secondary">
            <Search className="h-4 w-4" aria-hidden="true" />
            Buscar
          </Button>
        </form>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="flex items-center gap-2 text-sm font-medium text-[#445147] sm:w-32">
            <SlidersHorizontal className="h-4 w-4" aria-hidden="true" />
            Filtros
          </div>
          <label className="flex-1 space-y-1 text-sm text-[#526157]">
            <span>Estado</span>
            <Select value={status} onChange={(event) => updateParam("status", event.target.value)}>
              <option value="">Todos</option>
              {STATUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </label>
          <label className="flex-1 space-y-1 text-sm text-[#526157]">
            <span>Finalidad</span>
            <Select
              value={productionPurpose}
              onChange={(event) => updateParam("production_purpose", event.target.value)}
            >
              <option value="">Todas</option>
              {PURPOSE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </label>
          {hasFilters ? (
            <Button variant="ghost" onClick={clearFilters} className="sm:mb-0.5">
              <X className="h-4 w-4" aria-hidden="true" />
              Limpiar
            </Button>
          ) : null}
        </div>
      </Card>

      {animalsQuery.isPending ? <PageSpinner label="Cargando cerdos…" /> : null}

      {animalsQuery.isError ? <ErrorState message={apiErrorMessage(animalsQuery.error)} /> : null}

      {animalsQuery.data && animalsQuery.data.total === 0 ? (
        <EmptyState
          icon={PiggyBank}
          title={
            hasFilters ? "No hay cerdos con esos filtros" : "Todavía no hay cerdos registrados"
          }
          description={
            hasFilters
              ? "Prueba con otro identificador, estado o finalidad."
              : "Registra el primer cerdo para comenzar su ficha individual."
          }
          action={
            hasFilters ? (
              <Button variant="secondary" onClick={clearFilters}>
                Limpiar filtros
              </Button>
            ) : (
              <ButtonLink to="/animales/nuevo">
                <Plus className="h-4 w-4" aria-hidden="true" />
                Registrar cerdo
              </ButtonLink>
            )
          }
        />
      ) : null}

      {animalsQuery.data && animalsQuery.data.total > 0 ? (
        <>
          <div className="space-y-3 md:hidden">
            {animalsQuery.data.items.map((animal) => (
              <Link
                key={animal.id}
                to={`/animales/${animal.id}`}
                className="block rounded-xl border border-[#E2E8E3] bg-white p-4 shadow-sm transition hover:border-[#B9CDBF]"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-lg font-semibold text-[#17211B]">{animal.code}</p>
                    {animal.name ? (
                      <p className="truncate text-sm text-[#66736A]">{animal.name}</p>
                    ) : null}
                  </div>
                  <StatusBadge status={animal.status} />
                </div>
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <PurposeBadge purpose={animal.production_purpose} />
                  <span className="text-xs text-[#66736A]">
                    {ageLabel(animal.age_days, animal.birth_date_is_estimated)}
                  </span>
                </div>
                <p className="mt-3 text-xs text-[#66736A]">
                  Alta: {formatDate(animal.entry_date)}
                  {animal.origin ? ` · ${animal.origin}` : ""}
                </p>
              </Link>
            ))}
          </div>

          <Card className="hidden overflow-hidden p-0 md:block">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E2E8E3] text-left text-sm">
                <thead className="bg-[#F7F9F7] text-xs uppercase tracking-wide text-[#66736A]">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Identificador
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Nombre
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Edad
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Finalidad
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Estado
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Alta
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF1EE]">
                  {animalsQuery.data.items.map((animal) => (
                    <tr key={animal.id} className="transition hover:bg-[#FAFBFA]">
                      <td className="px-4 py-3 font-semibold">
                        <Link
                          className="text-[#174B3A] hover:underline"
                          to={`/animales/${animal.id}`}
                        >
                          {animal.code}
                        </Link>
                      </td>
                      <td className="px-4 py-3 text-[#526157]">{animal.name ?? "—"}</td>
                      <td className="px-4 py-3 text-[#526157]">
                        {ageLabel(animal.age_days, animal.birth_date_is_estimated)}
                      </td>
                      <td className="px-4 py-3">
                        <PurposeBadge purpose={animal.production_purpose} />
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={animal.status} />
                      </td>
                      <td className="px-4 py-3 text-[#526157]">{formatDate(animal.entry_date)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <div className="flex flex-col items-center justify-between gap-3 sm:flex-row">
            <p className="text-sm text-[#66736A]">
              {animalsQuery.data.total} {animalsQuery.data.total === 1 ? "cerdo" : "cerdos"} ·
              Página {page} de {totalPages}
            </p>
            <div className="flex gap-2">
              <Button
                variant="secondary"
                disabled={page <= 1}
                onClick={() => updateParam("page", String(page - 1))}
                aria-label="Página anterior"
              >
                <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                Anterior
              </Button>
              <Button
                variant="secondary"
                disabled={page >= totalPages}
                onClick={() => updateParam("page", String(page + 1))}
                aria-label="Página siguiente"
              >
                Siguiente
                <ChevronRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
          </div>
        </>
      ) : null}
    </div>
  )
}
