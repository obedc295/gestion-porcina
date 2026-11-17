import { describe, expect, it } from "vitest"

import { LB_TO_KG, splitEqually, sumValues, toKilograms } from "./feeding"

describe("toKilograms", () => {
  it("convierte libras a kilogramos con el factor exacto", () => {
    expect(toKilograms(100, "lb")).toBe(45.359237)
    expect(toKilograms(1, "lb")).toBe(LB_TO_KG)
  })

  it("devuelve el mismo valor cuando la unidad es kg", () => {
    expect(toKilograms(12.5, "kg")).toBe(12.5)
  })
})

describe("splitEqually", () => {
  it("reparte en partes iguales cuando no hay residuo", () => {
    expect(splitEqually(12, 3)).toEqual([4, 4, 4])
    expect(splitEqually(27, 3)).toEqual([9, 9, 9])
  })

  it("asigna el residuo de redondeo al primer valor y la suma coincide", () => {
    const shares = splitEqually(10, 3)
    expect(shares).toHaveLength(3)
    expect(sumValues(shares)).toBe(10)
    expect(shares[0]).toBe(3.3334)
    expect(shares[1]).toBe(3.3333)
    expect(shares[2]).toBe(3.3333)
  })

  it("maneja cero y un solo animal", () => {
    expect(splitEqually(0, 4)).toEqual([0, 0, 0, 0])
    expect(splitEqually(5.5, 1)).toEqual([5.5])
    expect(splitEqually(5, 0)).toEqual([])
  })

  it("mantiene 4 decimales como máximo", () => {
    const shares = splitEqually(1, 8)
    expect(sumValues(shares)).toBe(1)
    for (const share of shares) {
      expect(Number.isInteger(Math.round(share * 10000))).toBe(true)
    }
  })
})
