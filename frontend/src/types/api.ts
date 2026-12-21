export interface ApiErrorDetail {
  code: string;
  message: string;
  details?: unknown;
  request_id: string;
}

export interface ApiErrorEnvelope {
  error: ApiErrorDetail;
}

export interface PaginationMeta {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface ResponseMeta {
  source_ids: string[];
  notice: string | null;
}

export interface PaginatedResponse<T> {
  items: T[];
  pagination: PaginationMeta;
  meta: ResponseMeta;
}

export interface SourceSummary {
  source_id: string;
  source_name: string;
  original_url: string | null;
  collection_date: string | null;
  effective_date: string | null;
  source_type: string;
  pricing_scope: string | null;
}

export interface SourceItem extends SourceSummary {
  record_count: number;
  table_counts: Record<string, number>;
}

export interface SourceListResponse {
  items: SourceItem[];
  total_sources: number;
}

export interface HealthResponse {
  status: string;
  application: string;
  version: string;
  database: string;
}

export interface DatasetCounts {
  hospitals: number;
  professionals: number;
  medical_services: number;
  diagnostic_prices: number;
  procedure_prices: number;
  active_procedure_prices: number;
  medicine_prices: number;
  priced_medicines: number;
  zero_mrp_medicines: number;
  affiliations: number;
  accreditations: number;
  sources: number;
}

export interface DatasetCoverage {
  hospital_states: string[];
  hospital_districts_count: number;
  facilities_with_coordinates: number;
  affiliations_available: boolean;
  accreditations_available: boolean;
}

export interface MetadataSummaryResponse {
  counts: DatasetCounts;
  coverage: DatasetCoverage;
}

export interface FacilityLocationOut {
  address: string | null;
  locality: string | null;
  district: string;
  state: string;
  pin_code: string | null;
  latitude: number | null;
  longitude: number | null;
  has_coordinates: boolean;
}

export interface FacilityListItem {
  hospital_id: string;
  source_serial_no: number;
  hospital_name: string;
  hospital_type: string;
  empanelment_type: string;
  hospital_contact: string;
  application_status: string;
  current_specialities: string[];
  upgraded_specialities: string[];
  onboarded_convergence_scheme: boolean;
  location: FacilityLocationOut;
  source_id: string;
}

export interface FacilityDetail {
  hospital_id: string;
  source_serial_no: number;
  hospital_name: string;
  hospital_type: string;
  empanelment_type: string;
  hospital_contact: string;
  application_status: string;
  specialities_selected: string[];
  current_specialities: string[];
  upgraded_specialities: string[];
  onboarded_convergence_scheme: boolean;
  submitted_date: string | null;
  status_updated_date: string | null;
  location: FacilityLocationOut;
  accreditations: unknown[];
  accreditations_available: boolean;
  linked_professionals: unknown[];
  affiliations_available: boolean;
  source: SourceSummary;
}

export interface FacilityFacetsResponse {
  districts: string[];
  states: string[];
  hospital_types: string[];
  empanelment_types: string[];
  specialty_codes: string[];
}

export interface ProfessionalListItem {
  doctor_id: string;
  hp_id: string;
  registration_number: string;
  doctor_name: string;
  doctor_category: string;
  registering_council: string;
  registration_year: number | null;
  source_note: string | null;
  hospital_affiliations: unknown[];
  affiliations_available: boolean;
  source_id: string;
}

export interface ProfessionalDetail {
  doctor_id: string;
  hp_id: string;
  registration_number: string;
  doctor_name: string;
  doctor_category: string;
  registering_council: string;
  registration_year: number | null;
  source_note: string | null;
  hospital_affiliations: unknown[];
  affiliations_available: boolean;
  source: SourceSummary;
}

export interface EmbeddedDiagnosticPrice {
  diagnostic_id: string;
  price: number | null;
  currency: string | null;
  price_type: string;
  is_price_missing: boolean;
  price_status: string;
  remarks: string | null;
  effective_date: string | null;
}

export interface MedicalServiceListItem {
  service_id: string;
  service_type: string;
  category: string;
  service_name: string;
  patient_guide: string;
  diagnostic_price: EmbeddedDiagnosticPrice | null;
  source_id: string;
}

export interface MedicalServiceDetail {
  service_id: string;
  service_type: string;
  category: string;
  service_name: string;
  patient_guide: string;
  diagnostic_price: EmbeddedDiagnosticPrice | null;
  source: SourceSummary;
}

export type PricingScopeStatus = 'verified' | 'unknown_unavailable';

export interface DiagnosticPriceItem {
  diagnostic_id: string;
  service_id: string;
  service_name: string;
  service_type: string;
  category: string;
  patient_guide: string;
  price: number | null;
  currency: string | null;
  price_type: string;
  price_scope: string | null;
  pricing_scope_status: PricingScopeStatus;
  is_price_missing: boolean;
  price_status: string;
  remarks: string | null;
  effective_date: string | null;
  source_id: string;
}

export interface DiagnosticPriceDetail extends DiagnosticPriceItem {
  source: SourceSummary;
}

export interface ProcedurePriceItem {
  procedure_id: string;
  cghs_sr_no: number;
  procedure_name: string;
  section: string;
  non_nabh_rate: number | null;
  nabh_rate: number | null;
  currency: string | null;
  remarks: string | null;
  is_deleted_or_cross_ref: boolean;
  reference_classification: string;
  tariff_scope: string | null;
  pricing_scope_status: PricingScopeStatus;
  source_id: string;
}

export interface ProcedurePriceDetail extends ProcedurePriceItem {
  source: SourceSummary;
}

export interface MedicinePriceItem {
  drug_code: number;
  source_sr_no: number;
  generic_name: string;
  unit_size: string;
  mrp: number;
  currency: string | null;
  is_zero_mrp: boolean;
  mrp_status: string;
  mrp_notice: string | null;
  price_classification: string;
  pricing_scope: string | null;
  pricing_scope_status: PricingScopeStatus;
  source_id: string;
}

export interface MedicinePriceDetail extends MedicinePriceItem {
  source: SourceSummary;
}

export type SuggestionEntityType =
  | 'facility'
  | 'professional'
  | 'service'
  | 'procedure'
  | 'medicine';

export interface SearchSuggestionItem {
  entity_type: SuggestionEntityType;
  entity_id: string;
  label: string;
  subtitle: string | null;
  source_id: string;
  match_type: 'exact' | 'prefix' | 'substring' | 'fuzzy';
}

export interface SearchSuggestionsResponse {
  query: string;
  items: SearchSuggestionItem[];
  total: number;
}

export type EstimateItemType = 'diagnostic' | 'procedure' | 'medicine';
export type ProcedureRateBasis = 'nabh' | 'non_nabh' | 'both';

export interface CostEstimateItemRequest {
  item_type: EstimateItemType;
  item_id: string | number;
  quantity: number;
  procedure_rate_basis?: ProcedureRateBasis | null;
}

export interface CostEstimateRequest {
  items: CostEstimateItemRequest[];
}

export interface CostEstimateLineItem {
  item_type: EstimateItemType;
  item_id: string;
  description: string;
  unit_size: string | null;
  quantity: number;
  procedure_rate_basis: ProcedureRateBasis | null;
  source_unit_price: number | null;
  non_nabh_unit_rate: number | null;
  nabh_unit_rate: number | null;
  line_total: number | null;
  non_nabh_line_total: number | null;
  nabh_line_total: number | null;
  currency: string | null;
  availability_status: string;
  pricing_classification: string;
  pricing_scope: string | null;
  pricing_scope_status: PricingScopeStatus;
  source_id: string;
  source_name: string | null;
  source_metadata_status: 'available' | 'unavailable';
  warnings: string[];
}

export interface CostEstimateSubtotals {
  diagnostics_reference_total: number | null;
  diagnostics_reference_totals_by_currency: Record<string, number> | null;
  diagnostics_calculable_count: number;
  diagnostics_unavailable_count: number;
  procedures_non_nabh_reference_total: number | null;
  procedures_non_nabh_reference_totals_by_currency: Record<string, number> | null;
  procedures_non_nabh_calculable_count: number;
  procedures_nabh_reference_total: number | null;
  procedures_nabh_reference_totals_by_currency: Record<string, number> | null;
  procedures_nabh_calculable_count: number;
  procedures_unavailable_count: number;
  medicines_mrp_reference_total: number | null;
  medicines_mrp_reference_totals_by_currency: Record<string, number> | null;
  medicines_calculable_count: number;
  medicines_unavailable_count: number;
}

export interface CostEstimateResponse {
  estimate_id: string;
  currency: string | null;
  currency_status: 'single_currency' | 'mixed_currencies' | 'unavailable';
  rounding_policy: string;
  requested_items_count: number;
  items: CostEstimateLineItem[];
  subtotals: CostEstimateSubtotals;
  patient_payable_total: number | null;
  patient_payable_unavailable_reason: string;
  sources: SourceSummary[];
  warnings: string[];
  disclaimer: string;
}

export interface FacilityComparisonRequest {
  hospital_ids: string[];
}

export interface FacilityComparisonItem {
  hospital_id: string;
  source_serial_no: number;
  hospital_name: string;
  district: string;
  state: string;
  hospital_type: string;
  empanelment_type: string;
  hospital_contact: string;
  application_status: string;
  onboarded_convergence_scheme: boolean;
  submitted_date: string | null;
  status_updated_date: string | null;
  specialities_selected: string[];
  current_specialities: string[];
  upgraded_specialities: string[];
  has_upgraded_specialities: boolean;
  specialty_count: number;
  location: FacilityLocationOut;
  accreditations_count: number;
  accreditations_available: boolean;
  linked_professionals_count: number;
  affiliations_available: boolean;
  source_id: string;
}

export interface FacilityComparisonMatrix {
  facility_count: number;
  districts: string[];
  same_district: boolean;
  states: string[];
  hospital_types: string[];
  empanelment_types: string[];
  shared_specialty_codes: string[];
  unique_specialty_codes_by_hospital: Record<string, string[]>;
  ranking_applied: boolean;
}

export interface FacilityComparisonResponse {
  facilities: FacilityComparisonItem[];
  comparison_matrix: FacilityComparisonMatrix;
  unavailable_comparison_fields: string[];
  data_coverage_notices: string[];
  sources: SourceSummary[];
}

export interface AssistantChatRequest {
  message: string;
  language?: string | null;
}

export interface AssistantRecordReference {
  entity_type: string;
  entity_id: string;
  label: string;
  source_id: string | null;
  source_name: string | null;
  pricing_scope: string | null;
  notes: string[];
}

export interface AssistantToolExecution {
  tool_name: string;
  arguments: Record<string, unknown>;
  result_count: number;
  status: 'ok' | 'not_found' | 'validation_error';
}

export interface AssistantProviderMetadata {
  primary_model: string;
  model_used: string | null;
  fallback_model: string | null;
  fallback_used: boolean;
  fallback_reason: string | null;
  provider_status: 'ok' | 'fallback_succeeded' | 'not_invoked_clinical_boundary';
  provider_attempts: number;
}

export interface AssistantChatResponse {
  request_status: 'answered' | 'insufficient_evidence' | 'clinical_boundary_refusal';
  assistant_message: string;
  referenced_records: AssistantRecordReference[];
  sources: SourceSummary[];
  pricing_scopes: string[];
  unavailable_data_notices: string[];
  tool_operations: AssistantToolExecution[];
  provider_metadata: AssistantProviderMetadata | null;
  disclaimer: string;
}

export interface SpecialtyRecommendationRequest {
  symptoms: string[];
  language?: string;
  population_context?: 'adult' | 'pediatric' | 'maternal' | 'elderly' | 'unspecified';
}

export type WorkspaceStatus = 'active' | 'revoked' | 'expired';

export interface WorkspaceCreateResponse {
  workspace_id: string;
  workspace_token: string;
  workspace_status: WorkspaceStatus;
  created_at: string;
  expires_at: string;
  storage_notice: string;
}

export interface WorkspaceCurrentResponse {
  workspace_id: string;
  workspace_status: WorkspaceStatus;
  created_at: string;
  updated_at: string;
  last_accessed_at: string;
  expires_at: string;
  has_preferences: boolean;
  has_custom_budget: boolean;
  planned_expenses_count: number;
}

export interface WorkspaceRevokeResponse {
  workspace_id: string;
  workspace_status: 'revoked';
  message: string;
}

export type BudgetAppliesTo = 'One service' | 'Overall care';

export type ExpenseCategory =
  | 'Consultation'
  | 'Diagnostic test'
  | 'Travel'
  | 'Procedure'
  | 'Medicine'
  | 'Other';

export interface WorkspacePreferencesUpdateRequest {
  state?: string | null;
  district?: string | null;
  budget_preference_label?: string | null;
  budget_min?: number | null;
  budget_max?: number | null;
  budget_currency?: string | null;
  budget_applies_to?: BudgetAppliesTo | null;
  priorities: string[];
}

export interface WorkspacePreferencesResponse {
  configured: boolean;
  preference_id: string | null;
  state: string | null;
  district: string | null;
  budget_preference_label: string | null;
  budget_min: number | null;
  budget_max: number | null;
  budget_currency: string | null;
  budget_applies_to: BudgetAppliesTo | null;
  priorities: string[];
  created_at: string | null;
  updated_at: string | null;
  privacy_notice: string;
}

export interface BudgetUpdateRequest {
  budget_limit: number | null;
  currency?: string;
  budget_context?: string | null;
}

export interface PlannedExpenseCreateRequest {
  description: string;
  amount: number;
  currency?: string;
  category: ExpenseCategory;
}

export interface PlannedExpenseUpdateRequest {
  description?: string;
  amount?: number;
  currency?: string;
  category?: ExpenseCategory;
}

export interface PlannedExpenseOut {
  expense_id: string;
  description: string;
  amount: number;
  currency: string;
  category: ExpenseCategory;
  budget_id: string | null;
  created_at: string;
  updated_at: string;
}

export type BudgetCurrencyStatus = 'empty' | 'single_currency' | 'mixed_currencies';

export interface PlannedExpenseListResponse {
  items: PlannedExpenseOut[];
  total_count: number;
  currency_status: BudgetCurrencyStatus;
  allocated_amount: number | null;
  allocated_totals_by_currency: Record<string, number>;
}

export type BudgetSource =
  | 'custom_budget_plan'
  | 'preference_range_upper'
  | 'open_ended_preference'
  | 'not_configured';

export interface BudgetSummaryResponse {
  budget_id: string | null;
  budget_limit: number | null;
  budget_currency: string | null;
  budget_source: BudgetSource;
  budget_preference_label: string | null;
  budget_min: number | null;
  budget_max: number | null;
  budget_context: string | null;
  allocated_amount: number | null;
  allocated_totals_by_currency: Record<string, number>;
  currency_status: BudgetCurrencyStatus;
  remaining_amount: number | null;
  is_over_budget: boolean | null;
  over_budget_amount: number | null;
  utilization_pct: number | null;
  expenses_count: number;
  expenses: PlannedExpenseOut[];
  updated_at: string | null;
  disclaimer: string;
}

export interface ExpenseDeleteResponse {
  deleted: boolean;
  expense_id: string;
}

export type CarePlanStatus = 'in_progress' | 'completed';

export interface CarePlanCreateRequest {
  plan_name: string;
}

export interface CarePlanUpdateRequest {
  plan_name?: string;
  status?: CarePlanStatus;
}

export interface CarePlanOut {
  plan_id: string;
  plan_name: string;
  status: CarePlanStatus;
  created_at: string;
  updated_at: string;
}

export interface CarePlanListResponse {
  items: CarePlanOut[];
  total_count: number;
  completed_count: number;
  in_progress_count: number;
  disclaimer: string;
}

export interface CarePlanDeleteResponse {
  deleted: boolean;
  plan_id: string;
}
