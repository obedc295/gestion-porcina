import { act, fireEvent, render, screen } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { ToastProvider, useToast } from "./Toast"

function Probe() {
  const toast = useToast()
  return (
    <div>
      <button type="button" onClick={() => toast.success("Alimentación registrada correctamente.")}>
        guardar
      </button>
      <button type="button" onClick={() => toast.error("No pudimos guardar el lote.")}>
        fallar
      </button>
      <button type="button" onClick={() => toast.info("Periodo actualizado.")}>
        informar
      </button>
    </div>
  )
}

function renderToasts() {
  return render(
    <ToastProvider>
      <Probe />
    </ToastProvider>,
  )
}

describe("Toast", () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it("muestra el mensaje de éxito en una región aria-live", () => {
    renderToasts()
    fireEvent.click(screen.getByRole("button", { name: "guardar" }))

    const region = screen.getByRole("status")
    expect(region).toHaveAttribute("aria-live", "polite")
    expect(region).toHaveTextContent("Alimentación registrada correctamente.")
    expect(screen.getByLabelText("Cerrar mensaje")).toBeInTheDocument()
  })

  it("oculta el mensaje de éxito después de su duración", () => {
    renderToasts()
    fireEvent.click(screen.getByRole("button", { name: "guardar" }))
    expect(screen.getByRole("status")).toHaveTextContent("Alimentación registrada")

    act(() => {
      vi.advanceTimersByTime(4000)
    })
    expect(screen.getByRole("status")).not.toHaveTextContent("Alimentación registrada")
  })

  it("mantiene el mensaje de error más tiempo que el de éxito", () => {
    renderToasts()
    fireEvent.click(screen.getByRole("button", { name: "fallar" }))

    act(() => {
      vi.advanceTimersByTime(4000)
    })
    expect(screen.getByRole("status")).toHaveTextContent("No pudimos guardar el lote.")

    act(() => {
      vi.advanceTimersByTime(5000)
    })
    expect(screen.getByRole("status")).not.toHaveTextContent("No pudimos guardar el lote.")
  })

  it("permite cerrar un mensaje manualmente", () => {
    renderToasts()
    fireEvent.click(screen.getByRole("button", { name: "informar" }))
    expect(screen.getByRole("status")).toHaveTextContent("Periodo actualizado.")

    fireEvent.click(screen.getByLabelText("Cerrar mensaje"))
    expect(screen.getByRole("status")).not.toHaveTextContent("Periodo actualizado.")
  })

  it("acumula varios mensajes a la vez", () => {
    renderToasts()
    fireEvent.click(screen.getByRole("button", { name: "guardar" }))
    fireEvent.click(screen.getByRole("button", { name: "fallar" }))

    expect(screen.getByRole("status")).toHaveTextContent("Alimentación registrada correctamente.")
    expect(screen.getByRole("status")).toHaveTextContent("No pudimos guardar el lote.")
  })

  it("falla si se usa fuera del proveedor", () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {})
    expect(() => render(<Probe />)).toThrow("useToast debe usarse dentro de ToastProvider.")
    spy.mockRestore()
  })
})
