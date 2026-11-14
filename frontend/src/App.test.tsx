import { render, screen } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import App from "./App"
import { queryClient } from "./lib/query-client"

afterEach(() => {
  vi.unstubAllGlobals()
  queryClient.clear()
})

describe("App", () => {
  it("muestra el inicio de sesión cuando no hay sesión activa", async () => {
    window.history.pushState({}, "", "/animales")
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        json: async () => ({
          error: { code: "not_authenticated", message: "No autenticado." },
        }),
      } as Response),
    )

    render(<App />)

    expect(await screen.findByRole("heading", { name: /gestión porcina/i })).toBeInTheDocument()
    expect(screen.getByLabelText(/usuario/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/contraseña/i)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: /iniciar sesión/i })).toBeInTheDocument()
  })
})
