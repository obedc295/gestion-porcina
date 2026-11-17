export type MassUnit = "kg" | "lb"

// Conversión exacta documentada: 1 lb = 0.45359237 kg (docs/06 §1).
export const LB_TO_KG = 0.45359237

export function toKilograms(value: number, unit: MassUnit): number {
  if (unit === "lb") return value * LB_TO_KG
  return value
}

function quantize4(value: number): number {
  return Math.round(value * 10000) / 10000
}

// División con redondeo half-even a entero escalado (misma regla que
// Decimal.quantize del backend) para que la vista previa coincida.
function divideHalfEven(totalScaled: number, count: number): number {
  const quotient = Math.floor(totalScaled / count)
  const remainder = totalScaled - quotient * count
  if (remainder * 2 < count) return quotient
  if (remainder * 2 > count) return quotient + 1
  return quotient % 2 === 0 ? quotient : quotient + 1
}

/**
 * Reparto igualitario de vista previa en kg (4 decimales). El residuo va al
 * primer valor para que la suma coincida exactamente con el total.
 * El backend es la fuente de verdad al guardar.
 */
export function splitEqually(totalKg: number, count: number): number[] {
  if (count <= 0) return []
  const totalScaled = Math.round(totalKg * 10000)
  const base = divideHalfEven(totalScaled, count)
  const residue = totalScaled - base * count
  const shares = Array.from({ length: count }, () => base)
  shares[0] += residue
  return shares.map((scaled) => scaled / 10000)
}

export function sumValues(values: number[]): number {
  return quantize4(values.reduce((total, value) => total + value, 0))
}
