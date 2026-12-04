import { formatDate } from "../../lib/utils"
import { Button, Card, Field, Input, Select } from "../ui"

export interface ReportFilterValues {
  from_date: string
  to_date: string
  animal_id: string
  stage_id: string
  category_id: string
  entry_type: string
}

export interface ReportFilterVisibility {
  animal?: boolean
  stage?: boolean
  category?: boolean
  entryType?: boolean
}

interface ReportFiltersProps {
  value: ReportFilterValues
  onChange: (patch: Partial<ReportFilterValues>) => void
  onClear: () => void
  show?: ReportFilterVisibility
  animals?: { id: string; code: string }[]
  stages?: { id: string; name: string }[]
  categories?: { id: string; name: string }[]
}

export function ReportFilters({
  value,
  onChange,
  onClear,
  show,
  animals,
  stages,
  categories,
}: ReportFiltersProps) {
  const showAnimal = show?.animal ?? false
  const showStage = show?.stage ?? false
  const showCategory = show?.category ?? false
  const showEntryType = show?.entryType ?? false
  const columns =
    2 + Number(showAnimal) + Number(showStage) + Number(showCategory) + Number(showEntryType)

  return (
    <Card className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">Filtros</h2>
        <Button variant="ghost" onClick={onClear}>
          Limpiar filtros
        </Button>
      </div>

      <div className={`grid gap-4 sm:grid-cols-2 ${columns > 4 ? "lg:grid-cols-3" : ""}`}>
        <Field label="Desde" htmlFor="report_from">
          <Input
            id="report_from"
            type="date"
            value={value.from_date}
            onChange={(event) => onChange({ from_date: event.target.value })}
          />
        </Field>
        <Field label="Hasta" htmlFor="report_to">
          <Input
            id="report_to"
            type="date"
            value={value.to_date}
            onChange={(event) => onChange({ to_date: event.target.value })}
          />
        </Field>

        {showAnimal ? (
          <Field
            label="Cerdo"
            htmlFor="report_animal"
            hint="Opcional. Deja vacío para ver todo el grupo."
          >
            <Select
              id="report_animal"
              value={value.animal_id}
              onChange={(event) => onChange({ animal_id: event.target.value })}
            >
              <option value="">Todos los cerdos</option>
              {(animals ?? []).map((animal) => (
                <option key={animal.id} value={animal.id}>
                  {animal.code}
                </option>
              ))}
            </Select>
          </Field>
        ) : null}

        {showStage ? (
          <Field
            label="Etapa"
            htmlFor="report_stage"
            hint="Opcional. Etapa congelada en el registro."
          >
            <Select
              id="report_stage"
              value={value.stage_id}
              onChange={(event) => onChange({ stage_id: event.target.value })}
            >
              <option value="">Todas las etapas</option>
              {(stages ?? []).map((stage) => (
                <option key={stage.id} value={stage.id}>
                  {stage.name}
                </option>
              ))}
            </Select>
          </Field>
        ) : null}

        {showCategory ? (
          <Field label="Categoría de gasto" htmlFor="report_category">
            <Select
              id="report_category"
              value={value.category_id}
              onChange={(event) => onChange({ category_id: event.target.value })}
            >
              <option value="">Todas las categorías</option>
              {(categories ?? []).map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </Select>
          </Field>
        ) : null}

        {showEntryType ? (
          <Field label="Tipo de movimiento" htmlFor="report_entry_type">
            <Select
              id="report_entry_type"
              value={value.entry_type}
              onChange={(event) => onChange({ entry_type: event.target.value })}
            >
              <option value="">Todos los tipos</option>
              <option value="feeding">Alimentación</option>
              <option value="purchase">Compras</option>
              <option value="expense">Gastos</option>
            </Select>
          </Field>
        ) : null}
      </div>

      <p className="text-xs text-[#66736A]">
        {value.from_date || value.to_date
          ? `Período: ${value.from_date ? formatDate(value.from_date) : "inicio"} – ${value.to_date ? formatDate(value.to_date) : "hoy"}`
          : "Sin período: se incluyen todos los registros vigentes."}
      </p>
    </Card>
  )
}
