export interface DashboardStageCount {
  stage_id: string | null
  stage_name: string | null
  animal_count: number
}

export interface DashboardFeedProductStock {
  id: string
  name: string
  stock_kg: string
}

export interface DashboardIngredientBelowReorder {
  id: string
  name: string
  current_stock_kg: string
  reorder_level_kg: string
}

export interface DashboardSummary {
  from_date: string | null
  to_date: string | null
  active_animals: number
  animals_by_stage: DashboardStageCount[]
  feed_products: DashboardFeedProductStock[]
  feed_stock_total_kg: string
  ingredients_below_reorder: DashboardIngredientBelowReorder[]
  feeding_consumed_kg: string
  feeding_cost_hnl: string
  feeding_record_count: number
  expenses_total_hnl: string
  expense_count: number
}
