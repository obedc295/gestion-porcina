export type AnimalStatus = "active" | "sold" | "deceased" | "transferred" | "inactive"

export type ProductionPurpose = "fattening" | "breeding_female" | "breeding_male" | "other"

export interface Animal {
  id: string
  code: string
  name: string | null
  sex: string | null
  birth_date: string | null
  birth_date_is_estimated: boolean
  age_days: number | null
  origin: string | null
  production_purpose: ProductionPurpose
  status: AnimalStatus
  entry_date: string | null
  exit_date: string | null
  notes: string | null
  created_at: string
  updated_at: string
}

export interface AnimalListResponse {
  items: Animal[]
  total: number
  page: number
  page_size: number
}

export interface AnimalPayload {
  code: string
  name?: string | null
  sex?: string | null
  birth_date?: string | null
  birth_date_is_estimated: boolean
  origin?: string | null
  production_purpose: ProductionPurpose
  status: AnimalStatus
  entry_date?: string | null
  exit_date?: string | null
  notes?: string | null
}

export interface AnimalHistoryEntry {
  id: string
  action: string
  before_data: Record<string, unknown> | null
  after_data: Record<string, unknown> | null
  created_at: string
  username: string | null
}

export interface AuthUser {
  id: string
  username: string
  is_active: boolean
  last_login_at: string | null
  created_at: string
}

export interface AnimalListFilters {
  q?: string
  status?: AnimalStatus | ""
  production_purpose?: ProductionPurpose | ""
  page: number
  page_size?: number
}
