import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import { afterEach, describe, expect, it, vi } from "vitest"

import { ReportsPage } from "./ReportsPage"

const dailyReport = {
  from_date: null,
  to_date: null,
  items: [
    {
      feeding_date: "2026-11-12",
      delivered_kg: "10",
      leftover_kg: "1",
      consumed_kg: "9",
      cost_hnl: "112.50",
      missing_cost_allocations: 0,
    },
  ],
  totals: {
    delivered_kg: "10",
    leftover_kg: "1",
    consumed_kg: "9",
    cost_hnl: "112.50",
    missing_cost_allocations: 0,
  },
  data_flags: { rows_without_stage: 0, rows_without_cost: 0 },
  notes: ["Nota de prueba del reporte."],
}

const emptyDailyReport = {
  from_date: null,
  to_date: null,
  items: [],
  totals: {
    delivered_kg: "0",
    leftover_kg: "0",
    consumed_kg: "0",
    cost_hnl: "0",
    missing_cost_allocations: 0,
  },
  data_flags: { rows_without_stage: 0, rows_without_cost: 0 },
  notes: [],
}

const historyReport = {
  from_date: null,
  to_date: null,
  page: 1,
  page_size: 20,
  total: 40,
  items: [
    {
      entry_date: "2026-11-12",
      entry_type: "feeding",
      reference: null,
      detail: "Registro de alimentación",
      quantity_kg: "10",
      amount_hnl: "125.00",
      status: "posted",
      entity_id: "e1",
    },
  ],
  totals: {
    feeding: { count: 1, amount_hnl: "125.00" },
    purchase: { count: 0, amount_hnl: "0" },
    expense: { count: 0, amount_hnl: "0" },
  },
  data_flags: { rows_without_stage: 0, rows_without_cost: 0 },
  notes: [],
}

const animalsResponse = {
  items: [{ id: "a1", code: "REP-A" }],
  total: 1,
  page: 1,
  page_size: 100,
}

const stagesResponse = [{ id: "s1", name: "Fase I" }]

interface MockRoute {
  status: number
  body: unknown
}

function installFetch(routes: Record<string, MockRoute>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input)
    for (const [key, route] of Object.entries(routes)) {
      if (url.includes(key)) {
        return {
          ok: route.status >= 200 && route.status < 300,
          status: route.status,
          json: async () => route.body,
          blob: async () => new Blob(["contenido"], { type: "text/csv" }),
          headers: new Headers({
            "Content-Disposition": 'attachment; filename="reporte.csv"',
          }),
        } as Response
      }
    }
    return {
      ok: false,
      status: 404,
      json: async () => ({ error: { code: "not_found", message: "Recurso no encontrado." } }),
      headers: new Headers(),
    } as Response
  })
  vi.stubGlobal("fetch", fetchMock)
  return fetchMock
}

function renderPage(path = "/reportes") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <ReportsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const baseRoutes: Record<string, MockRoute> = {
  "reports/consumption/daily": { status: 200, body: dailyReport },
  "catalog/stages": { status: 200, body: stagesResponse },
  "/animals?": { status: 200, body: animalsResponse },
  "expense-categories": {
    status: 200,
    body: [
      {
        id: "c1",
        name: "Servicios",
        cost_behavior: "shared_farm",
        is_active: true,
        expense_count: 1,
      },
    ],
  },
  "reports/history": { status: 200, body: historyReport },
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("ReportsPage", () => {
  it("muestra el reporte de consumo diario por defecto con sus datos", async () => {
    const fetchMock = installFetch(baseRoutes)
    renderPage()

    expect(await screen.findByRole("heading", { name: "Consumo diario" })).toBeInTheDocument()
    expect(screen.getByLabelText("Reporte")).toHaveValue("consumo-diario")
    // Consumo en la fila del día y en la fila de totales.
    expect(screen.getAllByText("9 kg")).toHaveLength(2)
    expect(screen.getByText(/Nota de prueba del reporte/)).toBeInTheDocument()

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("/reports/consumption/daily"),
        expect.anything(),
      ),
    )
  })

  it("cambia de reporte al elegirlo en el selector", async () => {
    const fetchMock = installFetch(baseRoutes)
    renderPage()

    await screen.findByRole("heading", { name: "Consumo diario" })
    fireEvent.change(screen.getByLabelText("Reporte"), { target: { value: "historial" } })

    expect(
      await screen.findByRole("heading", { name: /historial de alimentación/i }),
    ).toBeInTheDocument()
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("/reports/history"),
        expect.anything(),
      ),
    )
  })

  it("muestra estado vacío cuando no hay datos en el período", async () => {
    installFetch({
      ...baseRoutes,
      "reports/consumption/daily": { status: 200, body: emptyDailyReport },
    })
    renderPage()

    expect(await screen.findByText("Sin datos en el período")).toBeInTheDocument()
  })

  it("muestra el error del servidor cuando el reporte falla", async () => {
    installFetch({
      ...baseRoutes,
      "reports/consumption/daily": {
        status: 500,
        body: { error: { code: "internal_error", message: "Error interno del servidor." } },
      },
    })
    renderPage()

    expect(await screen.findByRole("alert")).toHaveTextContent("Error interno del servidor.")
  })

  it("envía el período seleccionado al backend", async () => {
    const fetchMock = installFetch(baseRoutes)
    renderPage()

    await screen.findByRole("heading", { name: "Consumo diario" })
    fireEvent.change(screen.getByLabelText("Desde"), { target: { value: "2026-11-01" } })

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("from_date=2026-11-01"),
        expect.anything(),
      ),
    )
  })

  it("pagina el historial con los botones de navegación", async () => {
    const fetchMock = installFetch(baseRoutes)
    renderPage("/reportes?r=historial")

    await screen.findByRole("heading", { name: /historial de alimentación/i })
    fireEvent.click(screen.getByRole("button", { name: /siguiente/i }))

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("page=2"), expect.anything()),
    )
  })

  it("descarga el CSV del reporte seleccionado", async () => {
    const fetchMock = installFetch(baseRoutes)
    const clickSpy = vi
      .spyOn(HTMLAnchorElement.prototype, "click")
      .mockImplementation(() => undefined)
    vi.stubGlobal(
      "URL",
      Object.assign(URL, {
        createObjectURL: vi.fn(() => "blob:mock"),
        revokeObjectURL: vi.fn(),
      }),
    )
    renderPage()

    await screen.findByRole("heading", { name: "Consumo diario" })
    fireEvent.click(screen.getByRole("button", { name: /descargar csv/i }))

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("format=csv"),
        expect.anything(),
      ),
    )
    expect(clickSpy).toHaveBeenCalled()
  })
})
