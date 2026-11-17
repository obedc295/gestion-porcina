import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatDate(value: string | null | undefined) {
  if (!value) return "No registrada"
  const date = new Date(`${value}T12:00:00`)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat("es-HN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(date)
}

export function formatDateTime(value: string | null | undefined) {
  if (!value) return "No registrado"
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat("es-HN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date)
}

export function todayInputValue() {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, "0")
  const day = String(now.getDate()).padStart(2, "0")
  return `${year}-${month}-${day}`
}

const moneyFormatter = new Intl.NumberFormat("es-HN", {
  style: "currency",
  currency: "HNL",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

const quantityFormatter = new Intl.NumberFormat("es-HN", {
  maximumFractionDigits: 4,
})

export function formatMoney(value: string | number | null | undefined) {
  if (value === null || value === undefined || value === "") return "—"
  const amount = typeof value === "number" ? value : Number(value)
  if (Number.isNaN(amount)) return "—"
  return moneyFormatter.format(amount)
}

export function formatKg(value: string | number | null | undefined, unit = "kg") {
  if (value === null || value === undefined || value === "") return "—"
  const amount = typeof value === "number" ? value : Number(value)
  if (Number.isNaN(amount)) return "—"
  return `${quantityFormatter.format(amount)} ${unit}`
}

export function formatPercent(value: string | number | null | undefined) {
  if (value === null || value === undefined || value === "") return "—"
  const amount = typeof value === "number" ? value : Number(value)
  if (Number.isNaN(amount)) return "—"
  return `${amount.toFixed(2)} %`
}

export function newIdempotencyKey() {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID()
  }
  return `k-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}
