import { describe, expect, it } from "vitest"

import { animalSchema } from "./animal-schema"
import { todayInputValue } from "./utils"

const validValues = {
  code: "C-001",
  name: "",
  sex: "",
  birth_date: "2026-01-10",
  birth_date_is_estimated: false,
  origin: "",
  production_purpose: "fattening" as const,
  status: "active" as const,
  entry_date: "2026-01-20",
  exit_date: "",
  notes: "",
}

describe("animalSchema", () => {
  it("acepta un cerdo con los datos básicos", () => {
    const result = animalSchema.safeParse(validValues)

    expect(result.success).toBe(true)
  })

  it("exige el identificador y la finalidad", () => {
    const withoutCode = animalSchema.safeParse({ ...validValues, code: "   " })
    const withoutPurpose = animalSchema.safeParse({
      ...validValues,
      production_purpose: undefined,
    })

    expect(withoutCode.success).toBe(false)
    expect(withoutCode.error?.issues[0]?.message).toMatch(/identificador/i)
    expect(withoutPurpose.success).toBe(false)
  })

  it("exige fecha cuando el nacimiento es estimado", () => {
    const result = animalSchema.safeParse({
      ...validValues,
      birth_date: "",
      birth_date_is_estimated: true,
    })

    expect(result.success).toBe(false)
    expect(result.error?.issues.some((issue) => issue.path[0] === "birth_date")).toBe(true)
  })

  it("impide fechas futuras y bajas anteriores al alta", () => {
    const future = animalSchema.safeParse({ ...validValues, birth_date: "2999-01-01" })
    const exitBeforeEntry = animalSchema.safeParse({
      ...validValues,
      entry_date: "2026-05-10",
      exit_date: "2026-05-01",
    })

    expect(future.success).toBe(false)
    expect(exitBeforeEntry.success).toBe(false)
    expect(exitBeforeEntry.error?.issues[0]?.path[0]).toBe("exit_date")
  })

  it("permite fecha de nacimiento desconocida", () => {
    const result = animalSchema.safeParse({
      ...validValues,
      birth_date: "",
      birth_date_is_estimated: false,
      entry_date: todayInputValue(),
    })

    expect(result.success).toBe(true)
  })
})
