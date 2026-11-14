import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import App from "./App"

describe("App", () => {
  it("muestra la página inicial en español", () => {
    render(<App />)

    expect(screen.getByRole("heading", { name: /gestión porcina/i })).toBeInTheDocument()
    expect(screen.getByText(/fase 1/i)).toBeInTheDocument()
    expect(screen.getByText(/servicios configurados/i)).toBeInTheDocument()
  })
})
