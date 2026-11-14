import type {
  Animal,
  AnimalHistoryEntry,
  AnimalListFilters,
  AnimalListResponse,
  AnimalPayload,
  AnimalStatus,
  AuthUser,
} from "../types/animal"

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
