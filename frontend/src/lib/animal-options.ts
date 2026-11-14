import type { AnimalStatus, ProductionPurpose } from "../types/animal"

export const STATUS_OPTIONS: { value: AnimalStatus; label: string; description: string }[] = [
  { value: "active", label: "Activo", description: "Cerdo en la granja" },
  { value: "sold", label: "Vendido", description: "Salió de la granja por venta" },
  { value: "deceased", label: "Muerto", description: "El cerdo falleció" },
  { value: "transferred", label: "Transferido", description: "Salió por transferencia" },
  { value: "inactive", label: "Inactivo", description: "Sin actividad productiva" },
]

export const PURPOSE_OPTIONS: {
  value: ProductionPurpose
  label: string
  description: string
}[] = [
  { value: "fattening", label: "Engorde", description: "Destinado a engorde" },
  { value: "breeding_female", label: "Reproductora", description: "Hembra para reproducción" },
  { value: "breeding_male", label: "Reproductor", description: "Macho para reproducción" },
  { value: "other", label: "Otro", description: "Otro destino productivo" },
]

export function statusLabel(status: AnimalStatus) {
  return STATUS_OPTIONS.find((option) => option.value === status)?.label ?? status
}

export function purposeLabel(purpose: ProductionPurpose) {
  return PURPOSE_OPTIONS.find((option) => option.value === purpose)?.label ?? purpose
}

export function ageLabel(ageDays: number | null, estimated: boolean) {
  if (ageDays === null) return "Sin fecha de nacimiento"
  const base = `${ageDays.toLocaleString("es-HN")} ${ageDays === 1 ? "día" : "días"}`
  return estimated ? `${base} (aproximada)` : base
}
