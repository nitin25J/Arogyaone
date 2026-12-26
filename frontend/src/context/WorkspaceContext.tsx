import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import { api, ApiError } from '../services/api';
import type {
  BudgetSummaryResponse,
  BudgetUpdateRequest,
  CarePlanCreateRequest,
  CarePlanListResponse,
  CarePlanOut,
  CarePlanUpdateRequest,
  EstimateItemType,
  FacilityFacetsResponse,
  HealthResponse,
  MetadataSummaryResponse,
  PlannedExpenseCreateRequest,
  PlannedExpenseOut,
  PlannedExpenseUpdateRequest,
  ProcedureRateBasis,
  WorkspaceCurrentResponse,
  WorkspacePreferencesResponse,
  WorkspacePreferencesUpdateRequest,
} from '../types/api';

export interface EstimatorCartItem {
  key: string;
  item_type: EstimateItemType;
  item_id: string | number;
  label: string;
  subtitle: string;
  quantity: number;
  procedure_rate_basis: ProcedureRateBasis | null;
}

export interface ChatMessageItem {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  timestamp: string;
  response?: import('../types/api').AssistantChatResponse;
  error?: string;
}

export interface ToastItem {
  id: string;
  message: string;
  tone: 'info' | 'success' | 'warning' | 'error';
}

interface WorkspaceContextValue {
  health: HealthResponse | null;
  healthError: string | null;
  metadata: MetadataSummaryResponse | null;
  metadataLoading: boolean;
  metadataError: string | null;
  facets: FacilityFacetsResponse | null;
  refreshMetadata: () => Promise<void>;

  workspace: WorkspaceCurrentResponse | null;
  workspaceLoading: boolean;
  workspaceError: string | null;
  preferences: WorkspacePreferencesResponse | null;
  preferencesLoading: boolean;
  preferencesError: string | null;
  preferencesSaving: boolean;
  budgetSummary: BudgetSummaryResponse | null;
  budgetLoading: boolean;
  budgetError: string | null;
  budgetSaving: boolean;
  refreshWorkspaceData: () => Promise<void>;
  savePreferences: (
    payload: WorkspacePreferencesUpdateRequest,
  ) => Promise<WorkspacePreferencesResponse>;
  saveCustomBudget: (
    payload: BudgetUpdateRequest,
  ) => Promise<BudgetSummaryResponse>;
  addExpense: (
    payload: PlannedExpenseCreateRequest,
  ) => Promise<PlannedExpenseOut>;
  updateExpense: (
    expenseId: string,
    payload: PlannedExpenseUpdateRequest,
  ) => Promise<PlannedExpenseOut>;
  removeExpense: (expenseId: string) => Promise<void>;
  revokeAndResetWorkspace: () => Promise<void>;

  compareIds: string[];
  toggleCompare: (hospitalId: string) => void;
  clearCompare: () => void;

  cartItems: EstimatorCartItem[];
  addToCart: (item: Omit<EstimatorCartItem, 'key'>) => void;
  updateCartQuantity: (key: string, quantity: number) => void;
  updateCartRateBasis: (key: string, basis: ProcedureRateBasis) => void;
  removeFromCart: (key: string) => void;
  clearCart: () => void;

  onboardingDone: boolean;
  humanVerified: boolean;
  setHumanVerified: (verified: boolean) => void;
  completeOnboarding: () => void;

  carePlansSummary: CarePlanListResponse | null;
  carePlansLoading: boolean;
  carePlansError: string | null;
  carePlansSaving: boolean;
  addPlan: (payload: CarePlanCreateRequest) => Promise<CarePlanOut>;
  updatePlan: (
    planId: string,
    payload: CarePlanUpdateRequest,
  ) => Promise<CarePlanOut>;
  removePlan: (planId: string) => Promise<void>;

  chatHistory: ChatMessageItem[];
  setChatHistory: React.Dispatch<React.SetStateAction<ChatMessageItem[]>>;

  toasts: ToastItem[];
  toast: (message: string, tone?: ToastItem['tone']) => void;
  dismissToast: (id: string) => void;
}

const WORKSPACE_TOKEN_STORAGE_KEY = 'arogyaone_workspace_token';

function readSession<T>(key: string, fallback: T): T {
  try {
    const raw = sessionStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

function writeSession<T>(key: string, value: T): void {
  try {
    sessionStorage.setItem(key, JSON.stringify(value));
  } catch {
    // ignore storage quota errors
  }
}

function readStoredWorkspaceToken(): string | null {
  try {
    const raw = localStorage.getItem(WORKSPACE_TOKEN_STORAGE_KEY);
    return raw && raw.trim() ? raw.trim() : null;
  } catch {
    return null;
  }
}

function writeStoredWorkspaceToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(WORKSPACE_TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(WORKSPACE_TOKEN_STORAGE_KEY);
    }
  } catch {
    // ignore storage quota errors
  }
}

function removeLegacySessionKeys(): void {
  try {
    sessionStorage.removeItem('arogyaone_profile');
    sessionStorage.removeItem('arogyaone_expenses');
    sessionStorage.removeItem('arogyaone_plans');
  } catch {
    // ignore storage errors
  }
}

let inFlightBootstrap: Promise<{
  token: string;
  workspace: WorkspaceCurrentResponse;
}> | null = null;

async function ensureActiveWorkspace(): Promise<{
  token: string;
  workspace: WorkspaceCurrentResponse;
}> {
  if (inFlightBootstrap) {
    return inFlightBootstrap;
  }

  inFlightBootstrap = (async () => {
    const stored = readStoredWorkspaceToken();
    if (stored) {
      try {
        const current = await api.getCurrentWorkspace(stored);
        return { token: stored, workspace: current };
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          writeStoredWorkspaceToken(null);
        } else {
          throw err;
        }
      }
    }

    const created = await api.createWorkspace();
    writeStoredWorkspaceToken(created.workspace_token);
    const current = await api.getCurrentWorkspace(created.workspace_token);
    return { token: created.workspace_token, workspace: current };
  })();

  try {
    return await inFlightBootstrap;
  } finally {
    inFlightBootstrap = null;
  }
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

export const WorkspaceProvider: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [metadata, setMetadata] = useState<MetadataSummaryResponse | null>(null);
  const [metadataLoading, setMetadataLoading] = useState(true);
  const [metadataError, setMetadataError] = useState<string | null>(null);
  const [facets, setFacets] = useState<FacilityFacetsResponse | null>(null);

  const tokenRef = useRef<string | null>(readStoredWorkspaceToken());
  const [workspace, setWorkspace] = useState<WorkspaceCurrentResponse | null>(null);
  const [workspaceLoading, setWorkspaceLoading] = useState(true);
  const [workspaceError, setWorkspaceError] = useState<string | null>(null);
  const [preferences, setPreferences] =
    useState<WorkspacePreferencesResponse | null>(null);
  const [preferencesLoading, setPreferencesLoading] = useState(true);
  const [preferencesError, setPreferencesError] = useState<string | null>(null);
  const [preferencesSaving, setPreferencesSaving] = useState(false);
  const [budgetSummary, setBudgetSummary] =
    useState<BudgetSummaryResponse | null>(null);
  const [budgetLoading, setBudgetLoading] = useState(true);
  const [budgetError, setBudgetError] = useState<string | null>(null);
  const [budgetSaving, setBudgetSaving] = useState(false);

  const [compareIds, setCompareIds] = useState<string[]>(() =>
    readSession('arogyaone_compare', []),
  );
  const [cartItems, setCartItems] = useState<EstimatorCartItem[]>(() =>
    readSession('arogyaone_cart', []),
  );
  const [onboardingDone, setOnboardingDone] = useState<boolean>(() =>
    readSession('arogyaone_onboarding_done', false),
  );
  const [humanVerified, setHumanVerifiedState] = useState<boolean>(() =>
    readSession('arogyaone_human_verified', false),
  );
  const [carePlansSummary, setCarePlansSummary] =
    useState<CarePlanListResponse | null>(null);
  const [carePlansLoading, setCarePlansLoading] = useState(true);
  const [carePlansError, setCarePlansError] = useState<string | null>(null);
  const [carePlansSaving, setCarePlansSaving] = useState(false);
  const [chatHistory, setChatHistory] = useState<ChatMessageItem[]>([]);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const toast = useCallback(
    (message: string, tone: ToastItem['tone'] = 'info') => {
      const id = `toast_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev, { id, message, tone }]);
      window.setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 3600);
    },
    [],
  );

  const loadWorkspacePayload = useCallback(async (activeToken: string) => {
    setPreferencesLoading(true);
    setBudgetLoading(true);
    setCarePlansLoading(true);
    setPreferencesError(null);
    setBudgetError(null);
    setCarePlansError(null);

    const [wsRes, prefRes, budgetRes, plansRes] = await Promise.allSettled([
      api.getCurrentWorkspace(activeToken),
      api.getPreferences(activeToken),
      api.getBudget(activeToken),
      api.listCarePlans(activeToken),
    ]);

    if (wsRes.status === 'fulfilled') {
      setWorkspace(wsRes.value);
    }

    if (prefRes.status === 'fulfilled') {
      setPreferences(prefRes.value);
    } else {
      const err = prefRes.reason;
      setPreferencesError(
        err instanceof ApiError ? err.message : 'Failed to load saved preferences.',
      );
    }

    if (budgetRes.status === 'fulfilled') {
      setBudgetSummary(budgetRes.value);
    } else {
      const err = budgetRes.reason;
      setBudgetError(
        err instanceof ApiError ? err.message : 'Failed to load budget summary.',
      );
    }

    if (plansRes.status === 'fulfilled') {
      setCarePlansSummary(plansRes.value);
    } else {
      const err = plansRes.reason;
      setCarePlansError(
        err instanceof ApiError ? err.message : 'Failed to load care plans.',
      );
    }

    setPreferencesLoading(false);
    setBudgetLoading(false);
    setCarePlansLoading(false);
  }, []);

  const refreshWorkspaceData = useCallback(async () => {
    setWorkspaceLoading(true);
    setWorkspaceError(null);
    try {
      const { token, workspace: current } = await ensureActiveWorkspace();
      tokenRef.current = token;
      setWorkspace(current);
      setWorkspaceLoading(false);
      await loadWorkspacePayload(token);
    } catch (err) {
      setWorkspaceLoading(false);
      setPreferencesLoading(false);
      setBudgetLoading(false);
      setCarePlansLoading(false);
      setWorkspaceError(
        err instanceof ApiError
          ? err.message
          : 'Unable to initialize your anonymous workspace.',
      );
    }
  }, [loadWorkspacePayload]);

  const requireActiveToken = useCallback(async (): Promise<string> => {
    if (tokenRef.current) {
      return tokenRef.current;
    }
    const { token, workspace: current } = await ensureActiveWorkspace();
    tokenRef.current = token;
    setWorkspace(current);
    return token;
  }, []);

  const refreshMetadata = useCallback(async () => {
    setMetadataLoading(true);
    setMetadataError(null);
    setHealthError(null);

    const [healthRes, metaRes, facetsRes] = await Promise.allSettled([
      api.getHealth(),
      api.getMetadataSummary(),
      api.getFacilityFacets(),
    ]);

    if (healthRes.status === 'fulfilled') {
      setHealth(healthRes.value);
    } else {
      const err = healthRes.reason;
      setHealthError(
        err instanceof ApiError ? err.message : 'Backend health check failed.',
      );
    }

    if (metaRes.status === 'fulfilled') {
      setMetadata(metaRes.value);
    } else {
      const err = metaRes.reason;
      setMetadataError(
        err instanceof ApiError
          ? err.message
          : 'Failed to load dataset summary.',
      );
    }

    if (facetsRes.status === 'fulfilled') {
      setFacets(facetsRes.value);
    }

    setMetadataLoading(false);
  }, []);

  useEffect(() => {
    removeLegacySessionKeys();
    void refreshMetadata();
    void refreshWorkspaceData();
  }, [refreshMetadata, refreshWorkspaceData]);

  const savePreferences = useCallback(
    async (
      payload: WorkspacePreferencesUpdateRequest,
    ): Promise<WorkspacePreferencesResponse> => {
      setPreferencesSaving(true);
      setPreferencesError(null);
      try {
        const token = await requireActiveToken();
        const saved = await api.updatePreferences(token, payload);
        setPreferences(saved);
        const [wsRes, budgetRes] = await Promise.allSettled([
          api.getCurrentWorkspace(token),
          api.getBudget(token),
        ]);
        if (wsRes.status === 'fulfilled') {
          setWorkspace(wsRes.value);
        }
        if (budgetRes.status === 'fulfilled') {
          setBudgetSummary(budgetRes.value);
          setBudgetError(null);
        }
        toast('Preferences saved to your workspace.', 'success');
        return saved;
      } catch (err) {
        const message =
          err instanceof ApiError ? err.message : 'Failed to save preferences.';
        setPreferencesError(message);
        toast(message, 'error');
        throw err;
      } finally {
        setPreferencesSaving(false);
      }
    },
    [requireActiveToken, toast],
  );

  const saveCustomBudget = useCallback(
    async (payload: BudgetUpdateRequest): Promise<BudgetSummaryResponse> => {
      setBudgetSaving(true);
      setBudgetError(null);
      try {
        const token = await requireActiveToken();
        const nextBudget = await api.updateBudget(token, payload);
        setBudgetSummary(nextBudget);
        const ws = await api.getCurrentWorkspace(token);
        setWorkspace(ws);
        toast(
          payload.budget_limit === null
            ? 'Custom budget limit cleared; using preference setting.'
            : 'Custom planning budget saved.',
          'success',
        );
        return nextBudget;
      } catch (err) {
        const message =
          err instanceof ApiError ? err.message : 'Failed to update budget limit.';
        setBudgetError(message);
        toast(message, 'error');
        throw err;
      } finally {
        setBudgetSaving(false);
      }
    },
    [requireActiveToken, toast],
  );

  const addExpense = useCallback(
    async (payload: PlannedExpenseCreateRequest): Promise<PlannedExpenseOut> => {
      setBudgetSaving(true);
      setBudgetError(null);
      try {
        const token = await requireActiveToken();
        const created = await api.createBudgetExpense(token, payload);
        const [nextBudget, nextWs] = await Promise.all([
          api.getBudget(token),
          api.getCurrentWorkspace(token),
        ]);
        setBudgetSummary(nextBudget);
        setWorkspace(nextWs);
        toast('Planned expense saved.', 'success');
        return created;
      } catch (err) {
        const message =
          err instanceof ApiError ? err.message : 'Failed to add planned expense.';
        setBudgetError(message);
        toast(message, 'error');
        throw err;
      } finally {
        setBudgetSaving(false);
      }
    },
    [requireActiveToken, toast],
  );

  const updateExpense = useCallback(
    async (
      expenseId: string,
      payload: PlannedExpenseUpdateRequest,
    ): Promise<PlannedExpenseOut> => {
      setBudgetSaving(true);
      setBudgetError(null);
      try {
        const token = await requireActiveToken();
        const updated = await api.updateBudgetExpense(token, expenseId, payload);
        const nextBudget = await api.getBudget(token);
        setBudgetSummary(nextBudget);
        toast('Planned expense updated.', 'success');
        return updated;
      } catch (err) {
        const message =
          err instanceof ApiError ? err.message : 'Failed to update expense.';
        setBudgetError(message);
        toast(message, 'error');
        throw err;
      } finally {
        setBudgetSaving(false);
      }
    },
    [requireActiveToken, toast],
  );

  const removeExpense = useCallback(
    async (expenseId: string): Promise<void> => {
      setBudgetSaving(true);
      setBudgetError(null);
      try {
        const token = await requireActiveToken();
        await api.deleteBudgetExpense(token, expenseId);
        const [nextBudget, nextWs] = await Promise.all([
          api.getBudget(token),
          api.getCurrentWorkspace(token),
        ]);
        setBudgetSummary(nextBudget);
        setWorkspace(nextWs);
        toast('Planned expense deleted.', 'info');
      } catch (err) {
        const message =
          err instanceof ApiError ? err.message : 'Failed to delete expense.';
        setBudgetError(message);
        toast(message, 'error');
        throw err;
      } finally {
        setBudgetSaving(false);
      }
    },
    [requireActiveToken, toast],
  );

  const revokeAndResetWorkspace = useCallback(async () => {
    setWorkspaceLoading(true);
    setWorkspaceError(null);
    setPreferencesError(null);
    setBudgetError(null);
    setCarePlansError(null);
    try {
      const existingToken = tokenRef.current;
      if (existingToken) {
        try {
          await api.revokeCurrentWorkspace(existingToken);
        } catch (err) {
          if (!(err instanceof ApiError && err.status === 401)) {
            throw err;
          }
        }
      }
      writeStoredWorkspaceToken(null);
      tokenRef.current = null;
      inFlightBootstrap = null;
      const created = await api.createWorkspace();
      writeStoredWorkspaceToken(created.workspace_token);
      tokenRef.current = created.workspace_token;
      setWorkspaceLoading(false);
      await loadWorkspacePayload(created.workspace_token);
      toast('Previous workspace revoked. A fresh anonymous workspace is ready.', 'success');
    } catch (err) {
      setWorkspaceLoading(false);
      const message =
        err instanceof ApiError ? err.message : 'Failed to reset workspace.';
      setWorkspaceError(message);
      toast(message, 'error');
      throw err;
    }
  }, [loadWorkspacePayload, toast]);

  const toggleCompare = useCallback(
    (hospitalId: string) => {
      setCompareIds((prev) => {
        if (prev.includes(hospitalId)) {
          const next = prev.filter((id) => id !== hospitalId);
          writeSession('arogyaone_compare', next);
          toast('Removed facility from comparison.', 'info');
          return next;
        }
        if (prev.length >= 5) {
          toast('You can compare up to 5 facilities at once.', 'warning');
          return prev;
        }
        const next = [...prev, hospitalId];
        writeSession('arogyaone_compare', next);
        toast('Added facility to comparison.', 'success');
        return next;
      });
    },
    [toast],
  );

  const clearCompare = useCallback(() => {
    setCompareIds([]);
    writeSession('arogyaone_compare', []);
  }, []);

  const addToCart = useCallback(
    (item: Omit<EstimatorCartItem, 'key'>) => {
      const key = `${item.item_type}:${item.item_id}`;
      setCartItems((prev) => {
        const existing = prev.find((x) => x.key === key);
        let next: EstimatorCartItem[];
        if (existing) {
          next = prev.map((x) =>
            x.key === key
              ? { ...x, quantity: Math.min(1000, x.quantity + item.quantity) }
              : x,
          );
        } else {
          if (prev.length >= 50) {
            toast('Cost estimate supports up to 50 items.', 'warning');
            return prev;
          }
          next = [...prev, { ...item, key }];
        }
        writeSession('arogyaone_cart', next);
        toast(`Added "${item.label}" to cost estimate.`, 'success');
        return next;
      });
    },
    [toast],
  );

  const updateCartQuantity = useCallback((key: string, quantity: number) => {
    const safeQty = Math.max(1, Math.min(1000, quantity));
    setCartItems((prev) => {
      const next = prev.map((x) => (x.key === key ? { ...x, quantity: safeQty } : x));
      writeSession('arogyaone_cart', next);
      return next;
    });
  }, []);

  const updateCartRateBasis = useCallback(
    (key: string, basis: ProcedureRateBasis) => {
      setCartItems((prev) => {
        const next = prev.map((x) =>
          x.key === key ? { ...x, procedure_rate_basis: basis } : x,
        );
        writeSession('arogyaone_cart', next);
        return next;
      });
    },
    [],
  );

  const removeFromCart = useCallback((key: string) => {
    setCartItems((prev) => {
      const next = prev.filter((x) => x.key !== key);
      writeSession('arogyaone_cart', next);
      return next;
    });
  }, []);

  const clearCart = useCallback(() => {
    setCartItems([]);
    writeSession('arogyaone_cart', []);
  }, []);

  const setHumanVerified = useCallback((verified: boolean) => {
    setHumanVerifiedState(verified);
    writeSession('arogyaone_human_verified', verified);
  }, []);

  const completeOnboarding = useCallback(() => {
    setOnboardingDone(true);
    writeSession('arogyaone_onboarding_done', true);
  }, []);

  const addPlan = useCallback(
    async (payload: CarePlanCreateRequest): Promise<CarePlanOut> => {
      setCarePlansSaving(true);
      setCarePlansError(null);
      try {
        const token = await requireActiveToken();
        const created = await api.createCarePlan(token, payload);
        const nextList = await api.listCarePlans(token);
        setCarePlansSummary(nextList);
        toast('Care plan saved to your workspace.', 'success');
        return created;
      } catch (err) {
        const message =
          err instanceof ApiError ? err.message : 'Failed to create care plan.';
        setCarePlansError(message);
        toast(message, 'error');
        throw err;
      } finally {
        setCarePlansSaving(false);
      }
    },
    [requireActiveToken, toast],
  );

  const updatePlan = useCallback(
    async (
      planId: string,
      payload: CarePlanUpdateRequest,
    ): Promise<CarePlanOut> => {
      setCarePlansSaving(true);
      setCarePlansError(null);
      try {
        const token = await requireActiveToken();
        const updated = await api.updateCarePlan(token, planId, payload);
        const nextList = await api.listCarePlans(token);
        setCarePlansSummary(nextList);
        toast('Care plan updated.', 'success');
        return updated;
      } catch (err) {
        const message =
          err instanceof ApiError ? err.message : 'Failed to update care plan.';
        setCarePlansError(message);
        toast(message, 'error');
        throw err;
      } finally {
        setCarePlansSaving(false);
      }
    },
    [requireActiveToken, toast],
  );

  const removePlan = useCallback(
    async (planId: string): Promise<void> => {
      setCarePlansSaving(true);
      setCarePlansError(null);
      try {
        const token = await requireActiveToken();
        await api.deleteCarePlan(token, planId);
        const nextList = await api.listCarePlans(token);
        setCarePlansSummary(nextList);
        toast('Care plan deleted.', 'info');
      } catch (err) {
        const message =
          err instanceof ApiError ? err.message : 'Failed to delete care plan.';
        setCarePlansError(message);
        toast(message, 'error');
        throw err;
      } finally {
        setCarePlansSaving(false);
      }
    },
    [requireActiveToken, toast],
  );

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      health,
      healthError,
      metadata,
      metadataLoading,
      metadataError,
      facets,
      refreshMetadata,
      workspace,
      workspaceLoading,
      workspaceError,
      preferences,
      preferencesLoading,
      preferencesError,
      preferencesSaving,
      budgetSummary,
      budgetLoading,
      budgetError,
      budgetSaving,
      refreshWorkspaceData,
      savePreferences,
      saveCustomBudget,
      addExpense,
      updateExpense,
      removeExpense,
      revokeAndResetWorkspace,
      compareIds,
      toggleCompare,
      clearCompare,
      cartItems,
      addToCart,
      updateCartQuantity,
      updateCartRateBasis,
      removeFromCart,
      clearCart,
      onboardingDone,
      humanVerified,
      setHumanVerified,
      completeOnboarding,
      carePlansSummary,
      carePlansLoading,
      carePlansError,
      carePlansSaving,
      addPlan,
      updatePlan,
      removePlan,
      chatHistory,
      setChatHistory,
      toasts,
      toast,
      dismissToast,
    }),
    [
      health,
      healthError,
      metadata,
      metadataLoading,
      metadataError,
      facets,
      refreshMetadata,
      workspace,
      workspaceLoading,
      workspaceError,
      preferences,
      preferencesLoading,
      preferencesError,
      preferencesSaving,
      budgetSummary,
      budgetLoading,
      budgetError,
      budgetSaving,
      refreshWorkspaceData,
      savePreferences,
      saveCustomBudget,
      addExpense,
      updateExpense,
      removeExpense,
      revokeAndResetWorkspace,
      compareIds,
      toggleCompare,
      clearCompare,
      cartItems,
      addToCart,
      updateCartQuantity,
      updateCartRateBasis,
      removeFromCart,
      clearCart,
      onboardingDone,
      humanVerified,
      setHumanVerified,
      completeOnboarding,
      carePlansSummary,
      carePlansLoading,
      carePlansError,
      carePlansSaving,
      addPlan,
      updatePlan,
      removePlan,
      chatHistory,
      toasts,
      toast,
      dismissToast,
    ],
  );

  return (
    <WorkspaceContext.Provider value={value}>
      {children}
    </WorkspaceContext.Provider>
  );
};

export function useWorkspace(): WorkspaceContextValue {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) {
    throw new Error('useWorkspace must be used within WorkspaceProvider');
  }
  return ctx;
}
