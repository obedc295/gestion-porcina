import type {
  Animal,
  AnimalHistoryEntry,
  AnimalListFilters,
  AnimalListResponse,
  AnimalPayload,
  AnimalStatus,
  AuthUser,
} from "../types/animal"
import type {
  FeedingStage,
  Ingredient,
  IngredientPayload,
  PriceHistoryEntry,
  Purchase,
  PurchasePayload,
  Supplier,
  SupplierPayload,
} from "../types/ingredient"
import type { FeedProduct, ProductionBatch, ProductionBatchPayload } from "../types/production"
import type {
  FeedingProgram,
  FeedingProgramPayload,
  FeedingRecord,
  FeedingRecordFilters,
  FeedingRecordListResponse,
  FeedingRecordPayload,
  FeedingStagePayload,
  FeedingSummary,
  FeedingSuggestion,
} from "../types/feeding"
import type {
  Recipe,
  RecipeCostEstimate,
  RecipePayload,
  RecipeVersion,
  RecipeVersionPayload,
} from "../types/recipe"
import type {
  AnimalFeedingCosts,
  Expense,
  ExpenseCategory,
  ExpenseCategoryPatch,
  ExpenseCategoryPayload,
  ExpenseFilters,
  ExpenseHistoryEntry,
  ExpenseListResponse,
  ExpensePayload,
  ExpenseUpdatePayload,
} from "../types/expense"
import type { DashboardSummary } from "../types/dashboard"
import type {
  AnimalCostsReport,
  AnimalCostsReportFilters,
  ComparisonReport,
  ConsumptionByAnimalReport,
  ConsumptionByStageReport,
  CostByStageReport,
  DailyConsumptionReport,
  ExpensesByCategoryReport,
  FeedingCostByAnimalReport,
  GroupConsumptionReport,
  HistoryFilters,
  HistoryReport,
  IngredientCostsReport,
  ProductionCostPerBagReport,
  ReportFilters,
} from "../types/report"

const API_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1"

interface ErrorDetail {
  field?: string
  message?: string
}

interface ErrorPayload {
  error?: {
    code?: string
    message?: string
    details?: ErrorDetail[]
  }
}

export class ApiError extends Error {
  status: number
  code: string
  details: ErrorDetail[]

  constructor(status: number, payload: ErrorPayload | null) {
    super(payload?.error?.message ?? "No fue posible completar la solicitud.")
    this.name = "ApiError"
    this.status = status
    this.code = payload?.error?.code ?? "request_failed"
    this.details = payload?.error?.details ?? []
  }
}

let refreshPromise: Promise<boolean> | null = null

async function refreshAccessToken(): Promise<boolean> {
  if (!refreshPromise) {
    refreshPromise = fetch(`${API_URL}/auth/refresh`, {
      method: "POST",
      credentials: "include",
      headers: { Accept: "application/json" },
    })
      .then((response) => response.ok)
      .catch(() => false)
      .finally(() => {
        refreshPromise = null
      })
  }
  return refreshPromise
}

async function parseError(response: Response) {
  try {
    return (await response.json()) as ErrorPayload
  } catch {
    return null
  }
}

async function request<T>(path: string, init: RequestInit = {}, allowRefresh = true): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set("Accept", "application/json")
  if (init.body && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json")
  }

  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers,
    credentials: "include",
  })

  if (response.status === 401 && allowRefresh && !path.startsWith("/auth/")) {
    const refreshed = await refreshAccessToken()
    if (refreshed) {
      return request<T>(path, init, false)
    }
  }

  if (!response.ok) {
    throw new ApiError(response.status, await parseError(response))
  }

  if (response.status === 204) {
    return undefined as T
  }

  return (await response.json()) as T
}

export const api = {
  login(username: string, password: string) {
    return request<AuthUser>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    })
  },
  logout() {
    return request<void>("/auth/logout", { method: "POST" })
  },
  me() {
    return request<AuthUser>("/auth/me")
  },
  listAnimals(filters: AnimalListFilters) {
    const params = new URLSearchParams()
    if (filters.q?.trim()) params.set("q", filters.q.trim())
    if (filters.status) params.set("status", filters.status)
    if (filters.production_purpose) params.set("production_purpose", filters.production_purpose)
    params.set("page", String(filters.page))
    params.set("page_size", String(filters.page_size ?? 20))
    return request<AnimalListResponse>(`/animals?${params.toString()}`)
  },
  getAnimal(id: string) {
    return request<Animal>(`/animals/${id}`)
  },
  createAnimal(payload: AnimalPayload) {
    return request<Animal>("/animals", {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
  updateAnimal(id: string, payload: Partial<AnimalPayload>) {
    return request<Animal>(`/animals/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    })
  },
  changeAnimalStatus(id: string, status: AnimalStatus) {
    return request<Animal>(`/animals/${id}/status`, {
      method: "POST",
      body: JSON.stringify({ status }),
    })
  },
  getAnimalHistory(id: string) {
    return request<AnimalHistoryEntry[]>(`/animals/${id}/history`)
  },

  // --- Catálogo: ingredientes, proveedores y compras ---
  listIngredients() {
    return request<Ingredient[]>("/catalog/ingredients")
  },
  getIngredient(id: string) {
    return request<Ingredient>(`/catalog/ingredients/${id}`)
  },
  createIngredient(payload: IngredientPayload) {
    return request<Ingredient>("/catalog/ingredients", {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
  updateIngredient(id: string, payload: Partial<IngredientPayload>) {
    return request<Ingredient>(`/catalog/ingredients/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    })
  },
  getIngredientPriceHistory(id: string) {
    return request<PriceHistoryEntry[]>(`/catalog/ingredients/${id}/price-history`)
  },
  listSuppliers() {
    return request<Supplier[]>("/catalog/suppliers")
  },
  createSupplier(payload: SupplierPayload) {
    return request<Supplier>("/catalog/suppliers", {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
  listPurchases() {
    return request<Purchase[]>("/catalog/purchases")
  },
  getPurchase(id: string) {
    return request<Purchase>(`/catalog/purchases/${id}`)
  },
  createPurchase(payload: PurchasePayload) {
    return request<Purchase>("/catalog/purchases", {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
  voidPurchase(id: string) {
    return request<Purchase>(`/catalog/purchases/${id}/void`, { method: "POST" })
  },
  listStages() {
    return request<FeedingStage[]>("/catalog/stages")
  },

  // --- Fórmulas (recetas) ---
  listRecipes() {
    return request<Recipe[]>("/recipes")
  },
  getRecipe(id: string) {
    return request<Recipe>(`/recipes/${id}`)
  },
  createRecipe(payload: RecipePayload) {
    return request<Recipe>("/recipes", {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
  updateRecipe(id: string, payload: Partial<RecipePayload>) {
    return request<Recipe>(`/recipes/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    })
  },
  listRecipeVersions(recipeId: string) {
    return request<RecipeVersion[]>(`/recipes/${recipeId}/versions`)
  },
  createRecipeVersion(recipeId: string, payload: RecipeVersionPayload) {
    return request<RecipeVersion>(`/recipes/${recipeId}/versions`, {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
  getRecipeCostEstimate(recipeId: string, versionId: string) {
    return request<RecipeCostEstimate>(`/recipes/${recipeId}/versions/${versionId}/cost-estimate`)
  },

  // --- Fabricación de concentrado ---
  listFeedProducts() {
    return request<FeedProduct[]>("/production/feed-products")
  },
  createFeedProduct(payload: { name: string }) {
    return request<FeedProduct>("/production/feed-products", {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
  listProductionBatches() {
    return request<ProductionBatch[]>("/production/batches")
  },
  getProductionBatch(id: string) {
    return request<ProductionBatch>(`/production/batches/${id}`)
  },
  createProductionBatch(payload: ProductionBatchPayload) {
    return request<ProductionBatch>("/production/batches", {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
  voidProductionBatch(id: string) {
    return request<ProductionBatch>(`/production/batches/${id}/void`, { method: "POST" })
  },

  // --- Programa de alimentación y etapas ---
  listFeedingPrograms() {
    return request<FeedingProgram[]>("/feeding-programs")
  },
  createFeedingProgram(payload: FeedingProgramPayload) {
    return request<FeedingProgram>("/feeding-programs", {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
  updateFeedingProgram(id: string, payload: Partial<FeedingProgramPayload>) {
    return request<FeedingProgram>(`/feeding-programs/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    })
  },
  activateFeedingProgram(id: string) {
    return request<FeedingProgram>(`/feeding-programs/${id}/activate`, { method: "POST" })
  },
  createFeedingStage(programId: string, payload: FeedingStagePayload) {
    return request<FeedingProgram>(`/feeding-programs/${programId}/stages`, {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
  updateFeedingStage(stageId: string, payload: Partial<FeedingStagePayload>) {
    return request<FeedingProgram>(`/feeding-stages/${stageId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    })
  },

  // --- Alimentación diaria ---
  listFeedingRecords(filters: FeedingRecordFilters = {}) {
    const params = new URLSearchParams()
    if (filters.animal_id) params.set("animal_id", filters.animal_id)
    if (filters.from_date) params.set("from_date", filters.from_date)
    if (filters.to_date) params.set("to_date", filters.to_date)
    if (filters.status) params.set("status", filters.status)
    params.set("page", String(filters.page ?? 1))
    params.set("page_size", String(filters.page_size ?? 20))
    return request<FeedingRecordListResponse>(`/feeding-records?${params.toString()}`)
  },
  getFeedingRecord(id: string) {
    return request<FeedingRecord>(`/feeding-records/${id}`)
  },
  createFeedingRecord(payload: FeedingRecordPayload) {
    return request<FeedingRecord>("/feeding-records", {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
  voidFeedingRecord(id: string, reason: string) {
    return request<FeedingRecord>(`/feeding-records/${id}/void`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    })
  },
  correctFeedingRecord(id: string, reason: string, record: FeedingRecordPayload) {
    return request<FeedingRecord>(`/feeding-records/${id}/correct`, {
      method: "POST",
      body: JSON.stringify({ reason, record }),
    })
  },
  getFeedingSummary(
    filters: { from_date?: string; to_date?: string; animal_id?: string; stage_id?: string } = {},
  ) {
    const params = new URLSearchParams()
    if (filters.from_date) params.set("from_date", filters.from_date)
    if (filters.to_date) params.set("to_date", filters.to_date)
    if (filters.animal_id) params.set("animal_id", filters.animal_id)
    if (filters.stage_id) params.set("stage_id", filters.stage_id)
    return request<FeedingSummary>(`/feeding/summary?${params.toString()}`)
  },
  getFeedingSuggestions(date: string, animalIds?: string[]) {
    const params = new URLSearchParams({ date })
    for (const id of animalIds ?? []) params.append("animal_ids", id)
    return request<FeedingSuggestion>(`/feeding/suggestions?${params.toString()}`)
  },

  // --- Gastos y categorías ---
  listExpenseCategories(includeInactive = true) {
    const params = new URLSearchParams()
    params.set("include_inactive", String(includeInactive))
    return request<ExpenseCategory[]>(`/expense-categories?${params.toString()}`)
  },
  createExpenseCategory(payload: ExpenseCategoryPayload) {
    return request<ExpenseCategory>("/expense-categories", {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
  updateExpenseCategory(id: string, payload: ExpenseCategoryPatch) {
    return request<ExpenseCategory>(`/expense-categories/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    })
  },
  listExpenses(filters: ExpenseFilters = {}) {
    const params = new URLSearchParams()
    if (filters.from_date) params.set("from_date", filters.from_date)
    if (filters.to_date) params.set("to_date", filters.to_date)
    if (filters.category_id) params.set("category_id", filters.category_id)
    if (filters.animal_id) params.set("animal_id", filters.animal_id)
    if (filters.status) params.set("status", filters.status)
    params.set("page", String(filters.page ?? 1))
    params.set("page_size", String(filters.page_size ?? 50))
    return request<ExpenseListResponse>(`/expenses?${params.toString()}`)
  },
  getExpense(id: string) {
    return request<Expense>(`/expenses/${id}`)
  },
  createExpense(payload: ExpensePayload) {
    return request<Expense>("/expenses", {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
  updateExpense(id: string, payload: ExpenseUpdatePayload) {
    return request<Expense>(`/expenses/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    })
  },
  voidExpense(id: string, reason: string) {
    return request<Expense>(`/expenses/${id}/void`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    })
  },
  getExpenseHistory(id: string) {
    return request<ExpenseHistoryEntry[]>(`/expenses/${id}/history`)
  },

  // --- Panel de indicadores ---
  getDashboardSummary(fromDate?: string, toDate?: string) {
    const params = new URLSearchParams()
    if (fromDate) params.set("from_date", fromDate)
    if (toDate) params.set("to_date", toDate)
    const query = params.toString()
    return request<DashboardSummary>(`/dashboard/summary${query ? `?${query}` : ""}`)
  },

  // --- Reportes ---
  getAnimalCostsReport(filters: AnimalCostsReportFilters = {}) {
    return request<AnimalCostsReport>(`/reports/animal-costs?${reportParams(filters).toString()}`)
  },
  getConsumptionDailyReport(filters: ReportFilters = {}) {
    return request<DailyConsumptionReport>(
      `/reports/consumption/daily?${reportParams(filters).toString()}`,
    )
  },
  getConsumptionByAnimalReport(filters: ReportFilters = {}) {
    return request<ConsumptionByAnimalReport>(
      `/reports/consumption/by-animal?${reportParams(filters).toString()}`,
    )
  },
  getConsumptionByStageReport(filters: ReportFilters = {}) {
    return request<ConsumptionByStageReport>(
      `/reports/consumption/by-stage?${reportParams(filters).toString()}`,
    )
  },
  getGroupConsumptionReport(filters: ReportFilters = {}) {
    return request<GroupConsumptionReport>(
      `/reports/consumption/group?${reportParams(filters).toString()}`,
    )
  },
  getProductionCostPerBagReport(filters: ReportFilters = {}) {
    return request<ProductionCostPerBagReport>(
      `/reports/production/cost-per-bag?${reportParams(filters).toString()}`,
    )
  },
  getIngredientCostsReport(filters: ReportFilters = {}) {
    return request<IngredientCostsReport>(
      `/reports/production/ingredient-costs?${reportParams(filters).toString()}`,
    )
  },
  getFeedingCostByAnimalReport(filters: ReportFilters = {}) {
    return request<FeedingCostByAnimalReport>(
      `/reports/feeding/cost-by-animal?${reportParams(filters).toString()}`,
    )
  },
  getCostByStageReport(filters: ReportFilters = {}) {
    return request<CostByStageReport>(
      `/reports/feeding/cost-by-stage?${reportParams(filters).toString()}`,
    )
  },
  getExpensesByCategoryReport(filters: ReportFilters = {}) {
    return request<ExpensesByCategoryReport>(
      `/reports/expenses/by-category?${reportParams(filters).toString()}`,
    )
  },
  getComparisonReport(filters: ReportFilters = {}) {
    return request<ComparisonReport>(`/reports/comparison?${reportParams(filters).toString()}`)
  },
  getHistoryReport(filters: HistoryFilters = {}) {
    const params = reportParams(filters)
    if (filters.entry_type) params.set("entry_type", filters.entry_type)
    params.set("page", String(filters.page ?? 1))
    params.set("page_size", String(filters.page_size ?? 20))
    return request<HistoryReport>(`/reports/history?${params.toString()}`)
  },
  getAnimalFeedingCosts(animalId: string, filters: { from_date?: string; to_date?: string } = {}) {
    const params = new URLSearchParams()
    if (filters.from_date) params.set("from_date", filters.from_date)
    if (filters.to_date) params.set("to_date", filters.to_date)
    return request<AnimalFeedingCosts>(`/animals/${animalId}/feeding-costs?${params.toString()}`)
  },
}

function reportParams(filters: ReportFilters) {
  const params = new URLSearchParams()
  if (filters.from_date) params.set("from_date", filters.from_date)
  if (filters.to_date) params.set("to_date", filters.to_date)
  if (filters.animal_id) params.set("animal_id", filters.animal_id)
  if (filters.stage_id) params.set("stage_id", filters.stage_id)
  if (filters.category_id) params.set("category_id", filters.category_id)
  return params
}

function filenameFromDisposition(disposition: string | null, fallback: string) {
  if (!disposition) return fallback
  const match = /filename="?([^";]+)"?/i.exec(disposition)
  return match?.[1] ?? fallback
}

/** Descarga un reporte en CSV (endpoint con format=csv) y lo guarda en el navegador. */
export async function downloadReportCsv(path: string, filters: ReportFilters & HistoryFilters) {
  const params = reportParams(filters)
  if (filters.entry_type) params.set("entry_type", filters.entry_type)
  params.set("format", "csv")

  const url = `${API_URL}${path}?${params.toString()}`
  let response = await fetch(url, { credentials: "include", headers: { Accept: "text/csv" } })
  if (response.status === 401) {
    const refreshed = await refreshAccessToken()
    if (refreshed) {
      response = await fetch(url, { credentials: "include", headers: { Accept: "text/csv" } })
    }
  }
  if (!response.ok) {
    throw new ApiError(response.status, await parseError(response))
  }

  const blob = await response.blob()
  const filename = filenameFromDisposition(
    response.headers.get("Content-Disposition"),
    "reporte.csv",
  )
  const objectUrl = URL.createObjectURL(blob)
  const link = document.createElement("a")
  link.href = objectUrl
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(objectUrl)
}

export function apiErrorMessage(error: unknown) {
  if (error instanceof ApiError) {
    if (error.details.length > 0 && error.details[0].message) {
      return error.details[0].message
    }
    return error.message
  }
  if (error instanceof Error) return error.message
  return "Ocurrió un error inesperado."
}
