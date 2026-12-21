import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import { api, ApiError } from '../services/api';
import type {
  EstimateItemType,
  FacilityFacetsResponse,
  HealthResponse,
  MetadataSummaryResponse,
  ProcedureRateBasis,
} from '../types/api';

export interface GuestProfile {
  district: string;
  budget: string;
  budgetType: string;
  priorities: string[];
  needs?: string[];
  state?: string;
}

export interface PlannedExpense {
  id: string;
  name: string;
  amount: number;
  type: string;
}

export interface CarePlanItem {
  id: string;
  name: string;
  done: boolean;
}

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

  compareIds: string[];
  toggleCompare: (hospitalId: string) => void;
  clearCompare: () => void;

  cartItems: EstimatorCartItem[];
  addToCart: (item: Omit<EstimatorCartItem, 'key'>) => void;
  updateCartQuantity: (key: string, quantity: number) => void;
  updateCartRateBasis: (key: string, basis: ProcedureRateBasis) => void;
  removeFromCart: (key: string) => void;
  clearCart: () => void;

  profile: GuestProfile;
  saveProfile: (next: GuestProfile) => void;

  onboardingDone: boolean;
  humanVerified: boolean;
  setHumanVerified: (verified: boolean) => void;
  completeOnboarding: () => void;

  expenses: PlannedExpense[];
  addExpense: (expense: Omit<PlannedExpense, 'id'>) => void;
  removeExpense: (id: string) => void;

  plans: CarePlanItem[];
  addPlan: (name: string) => void;
  togglePlan: (id: string) => void;
  removePlan: (id: string) => void;

  chatHistory: ChatMessageItem[];
  setChatHistory: React.Dispatch<React.SetStateAction<ChatMessageItem[]>>;

  toasts: ToastItem[];
  toast: (message: string, tone?: ToastItem['tone']) => void;
  dismissToast: (id: string) => void;
}

const DEFAULT_PROFILE: GuestProfile = {
  state: 'Madhya Pradesh',
  district: 'Bhopal',
  budget: '₹3,000 – ₹5,000',
  budgetType: 'One service',
  needs: ['doctor', 'diagnostics'],
  priorities: ['cost', 'clarity'],
};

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

  const [compareIds, setCompareIds] = useState<string[]>(() =>
    readSession('arogyaone_compare', []),
  );
  const [cartItems, setCartItems] = useState<EstimatorCartItem[]>(() =>
    readSession('arogyaone_cart', []),
  );
  const [profile, setProfile] = useState<GuestProfile>(() =>
    readSession('arogyaone_profile', DEFAULT_PROFILE),
  );
  const [onboardingDone, setOnboardingDone] = useState<boolean>(() =>
    readSession('arogyaone_onboarding_done', false),
  );
  const [humanVerified, setHumanVerifiedState] = useState<boolean>(() =>
    readSession('arogyaone_human_verified', false),
  );
  const [expenses, setExpenses] = useState<PlannedExpense[]>(() =>
    readSession('arogyaone_expenses', []),
  );
  const [plans, setPlans] = useState<CarePlanItem[]>(() =>
    readSession('arogyaone_plans', []),
  );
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
      }, 3200);
    },
    [],
  );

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
    void refreshMetadata();
  }, [refreshMetadata]);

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

  const saveProfile = useCallback(
    (next: GuestProfile) => {
      setProfile(next);
      writeSession('arogyaone_profile', next);
      toast('Preferences saved for this session.', 'success');
    },
    [toast],
  );

  const setHumanVerified = useCallback((verified: boolean) => {
    setHumanVerifiedState(verified);
    writeSession('arogyaone_human_verified', verified);
  }, []);

  const completeOnboarding = useCallback(() => {
    setOnboardingDone(true);
    writeSession('arogyaone_onboarding_done', true);
  }, []);

  const addExpense = useCallback(
    (expense: Omit<PlannedExpense, 'id'>) => {
      const item: PlannedExpense = {
        ...expense,
        id: `exp_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
      };
      setExpenses((prev) => {
        const next = [...prev, item];
        writeSession('arogyaone_expenses', next);
        return next;
      });
      toast('Planned expense added.', 'success');
    },
    [toast],
  );

  const removeExpense = useCallback((id: string) => {
    setExpenses((prev) => {
      const next = prev.filter((x) => x.id !== id);
      writeSession('arogyaone_expenses', next);
      return next;
    });
  }, []);

  const addPlan = useCallback(
    (name: string) => {
      const item: CarePlanItem = {
        id: `plan_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        name,
        done: false,
      };
      setPlans((prev) => {
        const next = [...prev, item];
        writeSession('arogyaone_plans', next);
        return next;
      });
      toast('Care plan item created.', 'success');
    },
    [toast],
  );

  const togglePlan = useCallback((id: string) => {
    setPlans((prev) => {
      const next = prev.map((x) => (x.id === id ? { ...x, done: !x.done } : x));
      writeSession('arogyaone_plans', next);
      return next;
    });
  }, []);

  const removePlan = useCallback((id: string) => {
    setPlans((prev) => {
      const next = prev.filter((x) => x.id !== id);
      writeSession('arogyaone_plans', next);
      return next;
    });
  }, []);

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      health,
      healthError,
      metadata,
      metadataLoading,
      metadataError,
      facets,
      refreshMetadata,
      compareIds,
      toggleCompare,
      clearCompare,
      cartItems,
      addToCart,
      updateCartQuantity,
      updateCartRateBasis,
      removeFromCart,
      clearCart,
      profile,
      saveProfile,
      onboardingDone,
      humanVerified,
      setHumanVerified,
      completeOnboarding,
      expenses,
      addExpense,
      removeExpense,
      plans,
      addPlan,
      togglePlan,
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
      compareIds,
      toggleCompare,
      clearCompare,
      cartItems,
      addToCart,
      updateCartQuantity,
      updateCartRateBasis,
      removeFromCart,
      clearCart,
      profile,
      saveProfile,
      onboardingDone,
      humanVerified,
      setHumanVerified,
      completeOnboarding,
      expenses,
      addExpense,
      removeExpense,
      plans,
      addPlan,
      togglePlan,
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
