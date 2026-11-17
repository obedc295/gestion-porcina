import type { ProductionPurpose } from "./animal"

export interface FeedingStage {
  id: string
  program_id: string
  name: string
  sort_order: number
  start_age_day: number
  end_age_day: number
  daily_ration_kg_per_animal: string
  ration_type: string
  production_purpose: ProductionPurpose | null
  recipe_id: string | null
  is_active: boolean
}

export interface FeedingProgram {
  id: string
  name: string
  description: string | null
  effective_from: string
  effective_to: string | null
  is_active: boolean
  stages: FeedingStage[]
  created_at: string
  updated_at: string
}

export interface FeedingProgramPayload {
  name: string
  description?: string | null
  effective_from: string
  effective_to?: string | null
}

export interface FeedingStagePayload {
  name: string
  sort_order: number
  start_age_day: number
  end_age_day: number
  daily_ration_kg_per_animal: string
  production_purpose?: ProductionPurpose | null
  recipe_id?: string | null
  is_active?: boolean
}

export type FeedingRecordMode = "group" | "individual"
export type FeedingRecordStatus = "posted" | "voided"

export interface FeedingRecordAnimal {
  animal_id: string
  animal_code: string
  delivered_share_kg: string
  leftover_share_kg: string
  consumed_share_kg: string
  cost_snapshot: string | null
  allocation_method: string
  stage_id: string | null
  stage_name: string | null
  recipe_version_id_snapshot: string | null
}

export interface FeedingRecord {
  id: string
  feeding_date: string
  feed_product_id: string
  feed_product_name: string | null
  production_batch_id: string | null
  record_mode: FeedingRecordMode
  quantity_delivered_kg: string
  leftover_kg: string
  quantity_consumed_kg: string
  unit_cost_per_kg_snapshot: string | null
  status: FeedingRecordStatus
  voided_at: string | null
  voided_by: string | null
  void_reason: string | null
  corrects_record_id: string | null
  idempotency_key: string | null
  notes: string | null
  created_by: string
  created_at: string
  updated_at: string
  animals: FeedingRecordAnimal[]
}

export interface FeedingRecordListResponse {
  page: number
  page_size: number
  total: number
  items: FeedingRecord[]
  from_date: string | null
  to_date: string | null
}

export interface FeedingRecordAnimalInput {
  animal_id: string
  delivered_kg?: string
  leftover_kg?: string
}

export interface FeedingRecordPayload {
  feeding_date: string
  feed_product_id: string
  production_batch_id?: string | null
  record_mode: FeedingRecordMode
  quantity_delivered_kg?: string
  leftover_kg?: string
  animals: FeedingRecordAnimalInput[]
  notes?: string | null
  idempotency_key?: string | null
}

export interface FeedingRecordFilters {
  animal_id?: string
  from_date?: string
  to_date?: string
  status?: FeedingRecordStatus
  page?: number
  page_size?: number
}

export interface FeedingSummaryAnimal {
  animal_id: string
  animal_code: string
  consumed_kg: string
  cost_hnl: string
}

export interface FeedingSummaryStage {
  stage_id: string | null
  stage_name: string | null
  consumed_kg: string
  cost_hnl: string
}

export interface FeedingSummary {
  from_date: string | null
  to_date: string | null
  group_total_kg: string
  group_total_cost_hnl: string
  by_animal: FeedingSummaryAnimal[]
  by_stage: FeedingSummaryStage[]
}

export interface FeedingSuggestionAnimal {
  animal_id: string
  animal_code: string
  age_days: number | null
  birth_date_is_estimated: boolean
  stage_id: string | null
  stage_name: string | null
  planned_ration_kg_per_animal: string | null
  stage_source: "assignment" | "age" | "none"
}

export interface FeedingSuggestion {
  date: string
  animals: FeedingSuggestionAnimal[]
}
