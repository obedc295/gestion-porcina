import type { StageCostRow } from "./report"

export type CostBehavior =
  "direct_animal" | "shared_farm" | "inventory_related" | "production_overhead"

export type ExpenseStatus = "posted" | "voided"

export type AllocationMethod = "direct" | "equal_animals" | "by_feed_consumption" | "manual"

export const COST_BEHAVIOR_LABELS: Record<CostBehavior, string> = {
  direct_animal: "Directo al animal",
  shared_farm: "Compartido de granja",
  inventory_related: "Relacionado con inventario",
  production_overhead: "Indirecto de producción",
}

export interface ExpenseCategory {
  id: string
  name: string
  cost_behavior: CostBehavior
  is_active: boolean
  expense_count: number
}

export interface ExpenseCategoryPayload {
  name: string
  cost_behavior: CostBehavior
}

export interface ExpenseCategoryPatch {
  name?: string
  cost_behavior?: CostBehavior
  is_active?: boolean
}

export interface ExpenseAllocation {
  animal_id: string
  animal_code: string | null
  allocated_amount: string
  allocation_basis_snapshot: Record<string, unknown> | null
}

export interface Expense {
  id: string
  expense_date: string
  category_id: string
  category_name: string
  cost_behavior: CostBehavior
  description: string
  amount: string
  animal_id: string | null
  animal_code: string | null
  allocation_method: AllocationMethod | null
  status: ExpenseStatus
  voided_at: string | null
  voided_by: string | null
  void_reason: string | null
  reference: string | null
  idempotency_key: string | null
  created_by: string
  created_at: string
  updated_at: string
  allocations: ExpenseAllocation[]
}

export interface ExpensePayload {
  expense_date: string
  category_id: string
  description: string
  amount: string
  animal_id?: string | null
  reference?: string | null
  idempotency_key?: string | null
}

export interface ExpenseUpdatePayload {
  expense_date?: string
  category_id?: string
  description?: string
  amount?: string
  animal_id?: string | null
  reference?: string | null
}

export interface ExpenseFilters {
  from_date?: string
  to_date?: string
  category_id?: string
  animal_id?: string
  status?: ExpenseStatus
  page?: number
  page_size?: number
}

export interface ExpenseListResponse {
  page: number
  page_size: number
  total: number
  items: Expense[]
  from_date: string | null
  to_date: string | null
}

export interface ExpenseHistoryEntry {
  id: string
  action: string
  user_id: string | null
  before_data: Record<string, unknown> | null
  after_data: Record<string, unknown> | null
  created_at: string
}

export interface AnimalFeedingCostItem {
  record_id: string
  feeding_date: string
  feed_product_name: string | null
  consumed_share_kg: string
  unit_cost_per_kg: string | null
  cost_snapshot: string
  stage_id: string | null
  stage_name: string | null
}

export interface AnimalFeedingCosts {
  animal_id: string
  animal_code: string
  from_date: string | null
  to_date: string | null
  total_consumed_kg: string
  total_cost_hnl: string
  items: AnimalFeedingCostItem[]
  by_stage: StageCostRow[]
}
