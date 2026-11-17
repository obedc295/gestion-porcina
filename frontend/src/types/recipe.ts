export interface RecipeLine {
  ingredient_id: string
  ingredient_name: string | null
  quantity_kg: string
  sort_order: number
  notes: string | null
}

export interface RecipeVersion {
  id: string
  recipe_id: string
  version_number: number
  valid_from: string
  valid_to: string | null
  status: "draft" | "active" | "archived"
  notes: string | null
  created_by: string
  lines: RecipeLine[]
  lines_total_kg: string
  weight_difference_kg: string
  weight_warning: boolean
  created_at: string
}

export interface Recipe {
  id: string
  name: string
  stage_id: string | null
  description: string | null
  batch_basis_kg: string
  target_batch_weight_kg: string
  is_active: boolean
  created_at: string
  updated_at: string
  active_version: RecipeVersion | null
  latest_version_number: number
  lines_total_kg: string
  weight_difference_kg: string
  weight_warning: boolean
}

export interface RecipeLinePayload {
  ingredient_id: string
  quantity_kg: string
  notes?: string | null
}

export interface RecipePayload {
  name: string
  stage_id: string | null
  description: string | null
  batch_basis_kg: string
  target_batch_weight_kg: string
  is_active: boolean
  initial_lines: RecipeLinePayload[]
}

export interface RecipeVersionPayload {
  valid_from: string
  notes: string | null
  lines: RecipeLinePayload[]
  activate: boolean
}

export interface RecipeCostLine {
  ingredient_id: string
  ingredient_name: string
  quantity_kg: string
  unit_cost_per_kg: string
  line_cost: string
  share_percent: string
}

export interface RecipeCostEstimate {
  recipe_id: string
  recipe_name: string
  version_id: string
  version_number: number
  target_batch_weight_kg: string
  lines_total_kg: string
  lines: RecipeCostLine[]
  ingredient_cost_total: string
  computed_at: string
}
