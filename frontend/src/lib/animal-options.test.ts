import { describe, expect, it } from "vitest"

import { ageLabel, purposeLabel, statusLabel } from "./animal-options"

describe("etiquetas de cerdos", () => {
  it("traduce estados y finalidades al español", () => {
    expect(statusLabel("active")).toBe("Activo")
    expect(statusLabel("sold")).toBe("Vendido")
    expect(purposeLabel("breeding_female")).toBe("Reproductora")
    expect(purposeLabel("fattening")).toBe("Engorde")
  })

  it("marca la edad cuando la fecha es estimada", () => {
    expect(ageLabel(30, false)).toBe("30 días")
    expect(ageLabel(30, true)).toBe("30 días (aproximada)")
    expect(ageLabel(null, false)).toBe("Sin fecha de nacimiento")
  })
})
