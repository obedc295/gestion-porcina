export interface ReportDataFlags {
  rows_without_stage: number
  rows_without_cost: number
}

export interface ReportPeriod {
  from_date: string | null
  to_date: string | null
}

export interface ReportFilters {
  from_date?: string
  to_date?: string
  animal_id?: string
  stage_id?: string
  category_id?: string
}

export type HistoryEntryType = "feeding" | "purchase" | "expense"

export interface HistoryFilters extends ReportFilters {
  entry_type?: HistoryEntryType
  page?: number
  page_size?: number
}

// --- 1. Consumo diario -------------------------------------------------------

export interface DailyConsumptionRow {
  feeding_date: string
  delivered_kg: string
  leftover_kg: string
  consumed_kg: string
  cost_hnl: string
  missing_cost_allocations: number
}

export interface DailyConsumptionTotals {
  delivered_kg: string
  leftover_kg: string
  consumed_kg: string
  cost_hnl: string
  missing_cost_allocations: number
}

export interface DailyConsumptionReport extends ReportPeriod {
  items: DailyConsumptionRow[]
  totals: DailyConsumptionTotals
  data_flags: ReportDataFlags
  notes: string[]
}

// --- 2. Consumo por cerdo ----------------------------------------------------

export interface ConsumptionAnimalRow {
  animal_id: string
  animal_code: string
  delivered_kg: string
  consumed_kg: string
  cost_hnl: string
  feeding_days: number
  missing_cost_allocations: number
}

export interface ConsumptionAnimalTotals {
  delivered_kg: string
  consumed_kg: string
  cost_hnl: string
  animal_count: number
}

export interface ConsumptionByAnimalReport extends ReportPeriod {
  items: ConsumptionAnimalRow[]
  totals: ConsumptionAnimalTotals
  data_flags: ReportDataFlags
  notes: string[]
}

// --- 3. Consumo por etapa ----------------------------------------------------

export interface ConsumptionStageRow {
  stage_id: string | null
  stage_name: string | null
  animal_count: number
  consumed_kg: string
  cost_hnl: string
}

export interface ConsumptionStageTotals {
  consumed_kg: string
  cost_hnl: string
  stage_count: number
}

export interface ConsumptionByStageReport extends ReportPeriod {
  items: ConsumptionStageRow[]
  totals: ConsumptionStageTotals
  data_flags: ReportDataFlags
  notes: string[]
}

// --- 4. Consumo del grupo ----------------------------------------------------

export interface GroupConsumptionTotals {
  delivered_kg: string
  leftover_kg: string
  consumed_kg: string
  cost_hnl: string
  record_count: number
  animal_count: number
  feeding_day_count: number
  missing_cost_allocations: number
}

export interface GroupConsumptionReport extends ReportPeriod {
  totals: GroupConsumptionTotals
  data_flags: ReportDataFlags
  notes: string[]
}

// --- 5. Costo de fabricación por saco de 100 lb ------------------------------

export interface ProductionCostPerBagRow {
  batch_id: string
  batch_code: string
  produced_at: string
  feed_product_name: string | null
  actual_quantity_kg: string
  bag_size_kg: string
  bag_count: number
  ingredient_cost_hnl: string
  overhead_hnl: string
  total_cost_hnl: string
  cost_per_kg: string
  cost_per_100lb_bag: string
}

export interface ProductionCostPerBagTotals {
  batch_count: number
  actual_quantity_kg: string
  total_cost_hnl: string
  weighted_avg_cost_per_100lb_bag_hnl: string | null
}

export interface ProductionCostPerBagReport extends ReportPeriod {
  items: ProductionCostPerBagRow[]
  totals: ProductionCostPerBagTotals
  notes: string[]
}

// --- 6. Costo de ingredientes ------------------------------------------------

export interface IngredientCostRow {
  ingredient_id: string
  ingredient_name: string
  quantity_kg: string
  cost_hnl: string
  avg_unit_cost_hnl_per_kg: string | null
}

export interface IngredientCostTotals {
  batch_count: number
  quantity_kg: string
  cost_hnl: string
}

export interface IngredientCostsReport extends ReportPeriod {
  items: IngredientCostRow[]
  totals: IngredientCostTotals
  notes: string[]
}

// --- 7. Costo de alimentación por cerdo --------------------------------------

export interface FeedingCostAnimalRow {
  animal_id: string
  animal_code: string
  consumed_kg: string
  cost_hnl: string
  missing_cost_allocations: number
}

export interface FeedingCostAnimalTotals {
  consumed_kg: string
  cost_hnl: string
  animal_count: number
}

export interface FeedingCostByAnimalReport extends ReportPeriod {
  items: FeedingCostAnimalRow[]
  totals: FeedingCostAnimalTotals
  data_flags: ReportDataFlags
  notes: string[]
}

// --- 8. Costo por etapa ------------------------------------------------------

export interface CostStageRow {
  stage_id: string | null
  stage_name: string | null
  animal_count: number
  consumed_kg: string
  cost_hnl: string
}

export interface CostStageTotals {
  consumed_kg: string
  cost_hnl: string
  stage_count: number
}

export interface CostByStageReport extends ReportPeriod {
  items: CostStageRow[]
  totals: CostStageTotals
  data_flags: ReportDataFlags
  notes: string[]
}

// --- 9. Costo acumulado por cerdo (reporte de costos) ------------------------

export interface AnimalCostRow {
  animal_id: string
  animal_code: string
  feeding_cost_hnl: string
  direct_expense_hnl: string
  shared_expense_hnl: string
  total_hnl: string
}

export interface StageCostRow {
  stage_id: string | null
  stage_name: string | null
  feeding_cost_hnl: string
}

export interface GroupCostTotals {
  feeding_cost_hnl: string
  expenses_direct_animal_hnl: string
  expenses_shared_farm_hnl: string
  expenses_inventory_related_hnl: string
  expenses_production_overhead_hnl: string
  expenses_total_hnl: string
  animal_assigned_total_hnl: string
  undistributed_total_hnl: string
  total_hnl: string
  shared_pending_distribution: boolean
}

export interface AnimalCostsReport extends ReportPeriod {
  by_animal: AnimalCostRow[]
  by_stage: StageCostRow[]
  group: GroupCostTotals
  data_flags: ReportDataFlags
  notes: string[]
}

export interface AnimalCostsReportFilters {
  from_date?: string
  to_date?: string
  animal_id?: string
  stage_id?: string
}

// --- 10. Gastos por categoría y período --------------------------------------

export interface ExpenseCategoryTotalRow {
  category_id: string
  category_name: string
  cost_behavior: string
  expense_count: number
  total_hnl: string
}

export interface ExpenseMonthTotalRow {
  month: string
  expense_count: number
  total_hnl: string
}

export interface ExpensesByCategoryTotals {
  expense_count: number
  total_hnl: string
}

export interface ExpensesByCategoryReport extends ReportPeriod {
  items: ExpenseCategoryTotalRow[]
  by_month: ExpenseMonthTotalRow[]
  totals: ExpensesByCategoryTotals
  notes: string[]
}

// --- 11. Comparaciones entre cerdos y grupos ---------------------------------

export interface ComparisonAnimalRow {
  animal_id: string
  animal_code: string
  consumed_kg: string
  feeding_cost_hnl: string
  direct_expense_hnl: string
  shared_expense_hnl: string
  total_cost_hnl: string
  diff_vs_average_hnl: string
  percent_of_group_total: string | null
}

export interface ComparisonGroup {
  animal_count: number
  animals_assigned_total_hnl: string
  undistributed_hnl: string
  total_hnl: string
  average_per_animal_hnl: string
}

export interface ComparisonReport extends ReportPeriod {
  rows: ComparisonAnimalRow[]
  group: ComparisonGroup
  data_flags: ReportDataFlags
  notes: string[]
}

// --- 12. Historial de alimentación, compras y gastos -------------------------

export interface HistoryEntry {
  entry_date: string
  entry_type: HistoryEntryType
  reference: string | null
  detail: string | null
  quantity_kg: string | null
  amount_hnl: string | null
  status: string
  entity_id: string
}

export interface HistoryTypeTotals {
  count: number
  amount_hnl: string
}

export interface HistoryTotals {
  feeding: HistoryTypeTotals
  purchase: HistoryTypeTotals
  expense: HistoryTypeTotals
}

export interface HistoryReport extends ReportPeriod {
  page: number
  page_size: number
  total: number
  items: HistoryEntry[]
  totals: HistoryTotals
  data_flags: ReportDataFlags
  notes: string[]
}
