import type {
  AssistantChatRequest,
  AssistantChatResponse,
  BudgetSummaryResponse,
  BudgetUpdateRequest,
  CarePlanCreateRequest,
  CarePlanDeleteResponse,
  CarePlanListResponse,
  CarePlanOut,
  CarePlanUpdateRequest,
  CostEstimateRequest,
  CostEstimateResponse,
  DiagnosticPriceDetail,
  DiagnosticPriceItem,
  ExpenseDeleteResponse,
  FacilityComparisonRequest,
  FacilityComparisonResponse,
  FacilityDetail,
  FacilityFacetsResponse,
  FacilityListItem,
  HealthResponse,
  MedicalServiceDetail,
  MedicalServiceListItem,
  MedicinePriceDetail,
  MedicinePriceItem,
  MetadataSummaryResponse,
  PaginatedResponse,
  PlannedExpenseCreateRequest,
  PlannedExpenseListResponse,
  PlannedExpenseOut,
  PlannedExpenseUpdateRequest,
  ProcedurePriceDetail,
  ProcedurePriceItem,
  ProfessionalDetail,
  ProfessionalListItem,
  ReportExtractionResponse,
  SearchSuggestionsResponse,
  SourceItem,
  SourceListResponse,
  SpecialtyRecommendationRequest,
  SuggestionEntityType,
  WorkspaceCreateResponse,
  WorkspaceCurrentResponse,
  WorkspacePreferencesResponse,
  WorkspacePreferencesUpdateRequest,
  WorkspaceRevokeResponse,
} from '../types/api';

const RAW_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000';
export const API_BASE_URL = RAW_BASE.replace(/\/+$/, '');

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;
  requestId: string | null;
  retryAfterSeconds: number | null;

  constructor(
    status: number,
    code: string,
    message: string,
    details: unknown = null,
    requestId: string | null = null,
    retryAfterSeconds: number | null = null,
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

function buildQuery(params: Record<string, unknown>): string {
  const sp = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue;
    if (Array.isArray(value)) {
      for (const item of value) {
        if (item !== undefined && item !== null && item !== '') {
          sp.append(key, String(item));
        }
      }
    } else {
      sp.set(key, String(value));
    }
  }
  const qs = sp.toString();
  return qs ? `?${qs}` : '';
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(init?.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError(
      0,
      'NETWORK_ERROR',
      `Unable to reach ArogyaOne API at ${API_BASE_URL}. Please ensure the backend server is running.`,
    );
  }

  let body: unknown = null;
  const contentType = response.headers.get('content-type') ?? '';
  if (contentType.includes('application/json')) {
    try {
      body = await response.json();
    } catch {
      body = null;
    }
  }

  if (!response.ok) {
    const errObj =
      body && typeof body === 'object' && 'error' in body
        ? (body as { error?: { code?: string; message?: string; details?: unknown; request_id?: string } }).error
        : undefined;
    const retryHeader = response.headers.get('Retry-After');
    const retryAfter = retryHeader ? Number(retryHeader) : null;
    throw new ApiError(
      response.status,
      errObj?.code ?? `HTTP_${response.status}`,
      errObj?.message ?? `Request failed with status ${response.status}`,
      errObj?.details ?? null,
      errObj?.request_id ?? response.headers.get('X-Request-ID'),
      Number.isFinite(retryAfter) ? retryAfter : null,
    );
  }

  return body as T;
}

export const api = {
  getLiveness: () =>
    apiFetch<{ status: string; service?: string }>('/health/live'),

  getHealth: () => apiFetch<HealthResponse>('/health'),

  getMetadataSummary: () => apiFetch<MetadataSummaryResponse>('/api/v1/meta/summary'),

  getSources: (q?: string) =>
    apiFetch<SourceListResponse>(`/api/v1/sources${buildQuery({ q })}`),

  getSourceDetail: (sourceId: string) =>
    apiFetch<SourceItem>(`/api/v1/sources/${encodeURIComponent(sourceId)}`),

  getFacilityFacets: () =>
    apiFetch<FacilityFacetsResponse>('/api/v1/facilities/facets'),

  listFacilities: (params: {
    q?: string;
    district?: string;
    state?: string;
    hospital_type?: string;
    empanelment_type?: string;
    specialty_code?: string[];
    has_upgrades?: boolean;
    sort_by?: 'relevance' | 'hospital_name' | 'district' | 'source_serial_no';
    sort_order?: 'asc' | 'desc';
    page?: number;
    page_size?: number;
  }) => apiFetch<PaginatedResponse<FacilityListItem>>(`/api/v1/facilities${buildQuery(params)}`),

  getFacilityDetail: (hospitalId: string) =>
    apiFetch<FacilityDetail>(`/api/v1/facilities/${encodeURIComponent(hospitalId)}`),

  listProfessionals: (params: {
    q?: string;
    category?: string;
    registering_council?: string;
    registration_year_min?: number;
    registration_year_max?: number;
    sort_by?: 'relevance' | 'doctor_name' | 'registration_year';
    sort_order?: 'asc' | 'desc';
    page?: number;
    page_size?: number;
  }) =>
    apiFetch<PaginatedResponse<ProfessionalListItem>>(
      `/api/v1/professionals${buildQuery(params)}`,
    ),

  getProfessionalDetail: (doctorId: string) =>
    apiFetch<ProfessionalDetail>(`/api/v1/professionals/${encodeURIComponent(doctorId)}`),

  listServices: (params: {
    q?: string;
    service_type?: string;
    category?: string;
    sort_by?: 'relevance' | 'service_id' | 'service_name';
    sort_order?: 'asc' | 'desc';
    page?: number;
    page_size?: number;
  }) => apiFetch<PaginatedResponse<MedicalServiceListItem>>(`/api/v1/services${buildQuery(params)}`),

  getServiceDetail: (serviceId: string) =>
    apiFetch<MedicalServiceDetail>(`/api/v1/services/${encodeURIComponent(serviceId)}`),

  listDiagnosticPrices: (params: {
    q?: string;
    service_type?: string;
    category?: string;
    price_min?: number;
    price_max?: number;
    exclude_missing_price?: boolean;
    sort_by?: 'relevance' | 'diagnostic_id' | 'price' | 'service_name';
    sort_order?: 'asc' | 'desc';
    page?: number;
    page_size?: number;
  }) =>
    apiFetch<PaginatedResponse<DiagnosticPriceItem>>(
      `/api/v1/diagnostic-prices${buildQuery(params)}`,
    ),

  getDiagnosticPriceDetail: (diagnosticId: string) =>
    apiFetch<DiagnosticPriceDetail>(
      `/api/v1/diagnostic-prices/${encodeURIComponent(diagnosticId)}`,
    ),

  listProcedurePrices: (params: {
    q?: string;
    section?: string;
    include_deleted?: boolean;
    non_nabh_max?: number;
    nabh_max?: number;
    sort_by?: 'relevance' | 'cghs_sr_no' | 'non_nabh_rate' | 'nabh_rate' | 'procedure_name';
    sort_order?: 'asc' | 'desc';
    page?: number;
    page_size?: number;
  }) =>
    apiFetch<PaginatedResponse<ProcedurePriceItem>>(
      `/api/v1/procedure-prices${buildQuery(params)}`,
    ),

  getProcedurePriceDetail: (procedureId: string) =>
    apiFetch<ProcedurePriceDetail>(
      `/api/v1/procedure-prices/${encodeURIComponent(procedureId)}`,
    ),

  listMedicines: (params: {
    q?: string;
    exclude_zero_mrp?: boolean;
    mrp_min?: number;
    mrp_max?: number;
    sort_by?: 'relevance' | 'source_sr_no' | 'mrp' | 'generic_name' | 'drug_code';
    sort_order?: 'asc' | 'desc';
    page?: number;
    page_size?: number;
  }) => apiFetch<PaginatedResponse<MedicinePriceItem>>(`/api/v1/medicines${buildQuery(params)}`),

  getMedicineDetail: (drugCode: number) =>
    apiFetch<MedicinePriceDetail>(`/api/v1/medicines/${drugCode}`),

  getSearchSuggestions: (params: {
    q: string;
    entity_type?: SuggestionEntityType[];
    limit?: number;
  }) => apiFetch<SearchSuggestionsResponse>(`/api/v1/search/suggestions${buildQuery(params)}`),

  createCostEstimate: (payload: CostEstimateRequest) =>
    apiFetch<CostEstimateResponse>('/api/v1/cost-estimates', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  compareFacilities: (payload: FacilityComparisonRequest) =>
    apiFetch<FacilityComparisonResponse>('/api/v1/comparisons/facilities', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  chatAssistant: (payload: AssistantChatRequest) =>
    apiFetch<AssistantChatResponse>('/api/v1/assistant/chat', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  recommendSpecialties: (payload: SpecialtyRecommendationRequest) =>
    apiFetch<unknown>('/api/v1/navigation/specialty-recommendations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  extractMedicalReport: (
    formData: FormData,
    options?: {
      signal?: AbortSignal;
      workspaceToken?: string | null;
      onUploadProgress?: (percent: number) => void;
    },
  ) =>
    apiUpload<ReportExtractionResponse>('/api/v1/reports/extract', formData, options),

  createWorkspace: () =>
    apiFetch<WorkspaceCreateResponse>('/api/v1/workspaces', {
      method: 'POST',
    }),

  getCurrentWorkspace: (workspaceToken: string) =>
    apiFetch<WorkspaceCurrentResponse>('/api/v1/workspaces/current', {
      headers: { 'X-Workspace-Token': workspaceToken },
    }),

  revokeCurrentWorkspace: (workspaceToken: string) =>
    apiFetch<WorkspaceRevokeResponse>('/api/v1/workspaces/current/revoke', {
      method: 'POST',
      headers: { 'X-Workspace-Token': workspaceToken },
    }),

  getPreferences: (workspaceToken: string) =>
    apiFetch<WorkspacePreferencesResponse>('/api/v1/preferences', {
      headers: { 'X-Workspace-Token': workspaceToken },
    }),

  updatePreferences: (
    workspaceToken: string,
    payload: WorkspacePreferencesUpdateRequest,
  ) =>
    apiFetch<WorkspacePreferencesResponse>('/api/v1/preferences', {
      method: 'PUT',
      headers: { 'X-Workspace-Token': workspaceToken },
      body: JSON.stringify(payload),
    }),

  getBudget: (workspaceToken: string) =>
    apiFetch<BudgetSummaryResponse>('/api/v1/budget', {
      headers: { 'X-Workspace-Token': workspaceToken },
    }),

  updateBudget: (workspaceToken: string, payload: BudgetUpdateRequest) =>
    apiFetch<BudgetSummaryResponse>('/api/v1/budget', {
      method: 'PUT',
      headers: { 'X-Workspace-Token': workspaceToken },
      body: JSON.stringify(payload),
    }),

  listBudgetExpenses: (workspaceToken: string) =>
    apiFetch<PlannedExpenseListResponse>('/api/v1/budget/expenses', {
      headers: { 'X-Workspace-Token': workspaceToken },
    }),

  createBudgetExpense: (
    workspaceToken: string,
    payload: PlannedExpenseCreateRequest,
  ) =>
    apiFetch<PlannedExpenseOut>('/api/v1/budget/expenses', {
      method: 'POST',
      headers: { 'X-Workspace-Token': workspaceToken },
      body: JSON.stringify(payload),
    }),

  updateBudgetExpense: (
    workspaceToken: string,
    expenseId: string,
    payload: PlannedExpenseUpdateRequest,
  ) =>
    apiFetch<PlannedExpenseOut>(
      `/api/v1/budget/expenses/${encodeURIComponent(expenseId)}`,
      {
        method: 'PATCH',
        headers: { 'X-Workspace-Token': workspaceToken },
        body: JSON.stringify(payload),
      },
    ),

  deleteBudgetExpense: (workspaceToken: string, expenseId: string) =>
    apiFetch<ExpenseDeleteResponse>(
      `/api/v1/budget/expenses/${encodeURIComponent(expenseId)}`,
      {
        method: 'DELETE',
        headers: { 'X-Workspace-Token': workspaceToken },
      },
    ),

  listCarePlans: (workspaceToken: string) =>
    apiFetch<CarePlanListResponse>('/api/v1/care-plans', {
      headers: { 'X-Workspace-Token': workspaceToken },
    }),

  createCarePlan: (workspaceToken: string, payload: CarePlanCreateRequest) =>
    apiFetch<CarePlanOut>('/api/v1/care-plans', {
      method: 'POST',
      headers: { 'X-Workspace-Token': workspaceToken },
      body: JSON.stringify(payload),
    }),

  getCarePlan: (workspaceToken: string, planId: string) =>
    apiFetch<CarePlanOut>(`/api/v1/care-plans/${encodeURIComponent(planId)}`, {
      headers: { 'X-Workspace-Token': workspaceToken },
    }),

  updateCarePlan: (
    workspaceToken: string,
    planId: string,
    payload: CarePlanUpdateRequest,
  ) =>
    apiFetch<CarePlanOut>(`/api/v1/care-plans/${encodeURIComponent(planId)}`, {
      method: 'PATCH',
      headers: { 'X-Workspace-Token': workspaceToken },
      body: JSON.stringify(payload),
    }),

  deleteCarePlan: (workspaceToken: string, planId: string) =>
    apiFetch<CarePlanDeleteResponse>(
      `/api/v1/care-plans/${encodeURIComponent(planId)}`,
      {
        method: 'DELETE',
        headers: { 'X-Workspace-Token': workspaceToken },
      },
    ),
};

function parseApiErrorBody(
  status: number,
  body: unknown,
  retryAfterHeader: string | null,
  requestIdHeader: string | null,
): ApiError {
  const errObj =
    body && typeof body === 'object' && 'error' in body
      ? (body as {
          error?: {
            code?: string;
            message?: string;
            details?: unknown;
            request_id?: string;
          };
        }).error
      : undefined;
  const retryAfter = retryAfterHeader ? Number(retryAfterHeader) : null;
  return new ApiError(
    status,
    errObj?.code ?? `HTTP_${status}`,
    errObj?.message ?? `Request failed with status ${status}`,
    errObj?.details ?? null,
    errObj?.request_id ?? requestIdHeader,
    Number.isFinite(retryAfter) ? retryAfter : null,
  );
}

export function apiUpload<T>(
  path: string,
  formData: FormData,
  options?: {
    signal?: AbortSignal;
    workspaceToken?: string | null;
    onUploadProgress?: (percent: number) => void;
  },
): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', url);
    xhr.timeout = 120_000;

    if (options?.workspaceToken) {
      xhr.setRequestHeader('X-Workspace-Token', options.workspaceToken);
    }

    const onAbort = () => {
      xhr.abort();
    };
    if (options?.signal) {
      if (options.signal.aborted) {
        reject(new ApiError(0, 'REQUEST_CANCELLED', 'Report upload was cancelled.'));
        return;
      }
      options.signal.addEventListener('abort', onAbort, { once: true });
    }

    const cleanup = () => {
      if (options?.signal) {
        options.signal.removeEventListener('abort', onAbort);
      }
    };

    xhr.upload.onprogress = (evt) => {
      if (evt.lengthComputable && evt.total > 0 && options?.onUploadProgress) {
        const pct = Math.min(100, Math.round((evt.loaded / evt.total) * 100));
        options.onUploadProgress(pct);
      }
    };

    xhr.onerror = () => {
      cleanup();
      reject(
        new ApiError(
          0,
          'NETWORK_ERROR',
          `Unable to reach ArogyaOne API at ${API_BASE_URL}. Please ensure the backend server is running.`,
        ),
      );
    };

    xhr.ontimeout = () => {
      cleanup();
      reject(
        new ApiError(
          0,
          'REQUEST_TIMEOUT',
          'Report processing timed out. Scanned multi-page PDFs may take longer; please retry.',
        ),
      );
    };

    xhr.onabort = () => {
      cleanup();
      reject(new ApiError(0, 'REQUEST_CANCELLED', 'Report upload was cancelled.'));
    };

    xhr.onload = () => {
      cleanup();
      let parsed: unknown = null;
      const contentType = xhr.getResponseHeader('content-type') ?? '';
      if (contentType.includes('application/json') && xhr.responseText) {
        try {
          parsed = JSON.parse(xhr.responseText);
        } catch {
          parsed = null;
        }
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(parsed as T);
        return;
      }

      reject(
        parseApiErrorBody(
          xhr.status,
          parsed,
          xhr.getResponseHeader('Retry-After'),
          xhr.getResponseHeader('X-Request-ID'),
        ),
      );
    };

    xhr.send(formData);
  });
}
