export interface FeedProduct {
  id: string
  name: string
  stage_id: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface ProductionBatchLine {
  id: string
  ingredient_id: string
  ingredient_name_snapshot: string
  quantity_kg: string
  unit_cost_per_kg_snapshot: string
  line_cost: string
  share_percent: string
}

export interface ProductionBatch {
  id: string
  batch_code: string
  produced_at: string
  feed_product_id: string
  feed_product_name: string | null
  recipe_version_id: string
  recipe_id: string | null
  recipe_name: string | null
  version_number: number | null
  target_quantity_kg: string
  actual_quantity_kg: string
  bag_size_kg: string
  bag_count: number
  ingredient_cost_total: string
  manufacturing_overhead_total: string
  total_cost: string
  cost_per_kg: string
  cost_per_100lb_bag: string
  status: "posted" | "voided"
  notes: string | null
  idempotency_key: string | null
  created_by: string
  lines: ProductionBatchLine[]
  created_at: string
}

export interface ProductionBatchPayload {
  produced_at: string
  feed_product_id: string
  recipe_version_id: string
  actual_quantity_kg: string
  target_quantity_kg: string | null
  manufacturing_overhead_total: string
  notes: string | null
  idempotency_key: string
}
