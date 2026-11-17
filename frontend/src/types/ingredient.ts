export interface Ingredient {
  id: string
  name: string
  category: string | null
  base_unit: string
  reorder_level_kg: string | null
  is_active: boolean
  notes: string | null
  created_at: string
  updated_at: string
  current_stock_kg: string
  unit_cost_hnl: string
}

export interface IngredientPayload {
  name: string
  category: string | null
  reorder_level_kg: string | null
  is_active: boolean
  notes: string | null
}

export interface Supplier {
  id: string
  name: string
  phone: string | null
  email: string | null
  notes: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface SupplierPayload {
  name: string
  phone?: string | null
  email?: string | null
  notes?: string | null
}

export type PurchaseUnit = "kg" | "lb"

export interface PurchaseLine {
  id: string
  ingredient_id: string
  ingredient_name: string | null
  quantity_original: string
  unit_original: PurchaseUnit
  quantity_kg: string
  unit_price_original: string
  line_total: string
  landed_cost_per_kg: string
}

export interface Purchase {
  id: string
  purchase_date: string
  supplier_id: string | null
  supplier_name: string | null
  reference: string | null
  status: "posted" | "voided"
  subtotal: string
  additional_cost: string
  total_cost: string
  notes: string | null
  idempotency_key: string | null
  created_by: string
  lines: PurchaseLine[]
  created_at: string
}

export interface PurchaseLinePayload {
  ingredient_id: string
  quantity_original: string
  unit_original: PurchaseUnit
  unit_price_original: string
}

export interface PurchasePayload {
  purchase_date: string
  supplier_id: string | null
  reference: string | null
  additional_cost: string
  notes: string | null
  idempotency_key: string
  lines: PurchaseLinePayload[]
}

export interface PriceHistoryEntry {
  purchase_id: string
  purchase_date: string
  supplier_name: string | null
  reference: string | null
  quantity_original: string
  unit_original: PurchaseUnit
  quantity_kg: string
  unit_price_original: string
  line_total: string
  landed_cost_per_kg: string
  status: string
}

export interface FeedingStage {
  id: string
  program_id: string
  name: string
  sort_order: number
  start_age_day: number
  end_age_day: number
  is_active: boolean
}
