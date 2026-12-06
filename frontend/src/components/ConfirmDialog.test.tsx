import { fireEvent, render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { ConfirmDialog } from "./ConfirmDialog"

describe("ConfirmDialog", () => {
  it("no se renderiza cuando está cerrado", () => {
    render(
      <ConfirmDialog
        open={false}
        title="Anular registro"
        onConfirm={() => {}}
        onCancel={() => {}}
      />,
    )
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument()
  })

  it("expone título, descripción y estado modal", () => {
    render(
      <ConfirmDialog
        open
        title="Anular registro"
        description="El registro no se borra: queda anulado con motivo y usuario."
        confirmLabel="Anular registro"
        onConfirm={() => {}}
        onCancel={() => {}}
      />,
    )
    const dialog = screen.getByRole("dialog")
    expect(dialog).toHaveAttribute("aria-modal", "true")
    expect(screen.getByRole("heading", { name: "Anular registro" })).toBeInTheDocument()
    expect(screen.getByText(/queda anulado con motivo/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Anular registro" })).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Cancelar" })).toBeInTheDocument()
  })

  it("confirmar invoca onConfirm y cancelar invoca onCancel", () => {
    const onConfirm = vi.fn()
    const onCancel = vi.fn()
    render(
      <ConfirmDialog
        open
        title="Anular registro"
        confirmLabel="Anular registro"
        onConfirm={onConfirm}
        onCancel={onCancel}
      />,
    )

    fireEvent.click(screen.getByRole("button", { name: "Anular registro" }))
    expect(onConfirm).toHaveBeenCalledTimes(1)

    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }))
    expect(onCancel).toHaveBeenCalledTimes(1)
  })

  it("cierra con Escape y con el fondo", () => {
    const onCancel = vi.fn()
    render(<ConfirmDialog open title="Anular registro" onConfirm={() => {}} onCancel={onCancel} />)

    fireEvent.keyDown(document, { key: "Escape" })
    expect(onCancel).toHaveBeenCalledTimes(1)

    fireEvent.click(screen.getByLabelText("Cerrar diálogo"))
    expect(onCancel).toHaveBeenCalledTimes(2)
  })

  it("deshabilita confirmar cuando se indica disabled", () => {
    render(
      <ConfirmDialog
        open
        title="Anular registro"
        disabled
        onConfirm={() => {}}
        onCancel={() => {}}
      />,
    )
    expect(screen.getByRole("button", { name: "Confirmar" })).toBeDisabled()
  })

  it("indica procesamiento y bloquea las acciones mientras carga", () => {
    const onConfirm = vi.fn()
    const onCancel = vi.fn()
    render(
      <ConfirmDialog
        open
        title="Anular registro"
        loading
        onConfirm={onConfirm}
        onCancel={onCancel}
      />,
    )
    const confirm = screen.getByRole("button", { name: "Procesando…" })
    expect(confirm).toBeDisabled()
    expect(screen.getByRole("button", { name: "Cancelar" })).toBeDisabled()

    fireEvent.click(confirm)
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }))
    expect(onConfirm).not.toHaveBeenCalled()
    expect(onCancel).not.toHaveBeenCalled()
  })

  it("renderiza el contenido auxiliar (campos del formulario)", () => {
    render(
      <ConfirmDialog open title="Anular registro" onConfirm={() => {}} onCancel={() => {}}>
        <label htmlFor="motivo">Motivo</label>
        <input id="motivo" />
      </ConfirmDialog>,
    )
    expect(screen.getByLabelText("Motivo")).toBeInTheDocument()
  })
})
