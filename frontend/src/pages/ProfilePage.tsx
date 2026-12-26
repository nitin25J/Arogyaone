import React, { useEffect, useState } from 'react';
import { RefreshCw, RotateCcw, Save } from 'lucide-react';
import { useWorkspace } from '../context/WorkspaceContext';
import type { BudgetAppliesTo } from '../types/api';
import { formatDateTime } from '../utils/format';
import { PageHeader } from '../components/ui/PageHeader';
import { Badge } from '../components/ui/Badge';
import { ErrorBanner } from '../components/ui/ErrorBanner';

const BUDGET_OPTIONS = [
  'Under ₹1,000',
  '₹1,000 – ₹3,000',
  '₹3,000 – ₹5,000',
  '₹5,000 – ₹10,000',
  '₹10,000 – ₹25,000',
  'Above ₹25,000',
  'Not sure yet',
];

const PRIORITY_OPTIONS = [
  { id: 'cost', label: 'Keep costs low' },
  { id: 'clarity', label: 'Clear price information' },
  { id: 'public', label: 'Public facilities' },
  { id: 'nearby', label: 'Stay nearby' },
  { id: 'empanelment', label: 'PMJAY / CGHS empanelment' },
];

export const ProfilePage: React.FC = () => {
  const {
    workspace,
    workspaceLoading,
    workspaceError,
    preferences,
    preferencesLoading,
    preferencesError,
    preferencesSaving,
    facets,
    metadata,
    metadataLoading,
    savePreferences,
    refreshWorkspaceData,
    revokeAndResetWorkspace,
  } = useWorkspace();

  const [selectedState, setSelectedState] = useState<string>('');
  const [district, setDistrict] = useState<string>('');
  const [budget, setBudget] = useState<string>('');
  const [budgetType, setBudgetType] = useState<BudgetAppliesTo | ''>('');
  const [priorities, setPriorities] = useState<string[]>([]);
  const [formError, setFormError] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);
  const [resetting, setResetting] = useState(false);

  useEffect(() => {
    if (!preferences) return;
    setSelectedState(preferences.state ?? '');
    setDistrict(preferences.district ?? '');
    setBudget(preferences.budget_preference_label ?? '');
    setBudgetType(preferences.budget_applies_to ?? '');
    setPriorities(preferences.priorities ?? []);
  }, [preferences]);

  const districtOptions = facets?.districts ?? [];
  const stateOptions = metadata?.coverage.hospital_states ?? [];
  const districtsAvailable = districtOptions.length > 0;
  const statesAvailable = stateOptions.length > 0;
  const isBusy = workspaceLoading || preferencesLoading;

  const togglePriority = (id: string) => {
    setPriorities((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    try {
      await savePreferences({
        state: selectedState || null,
        district: district || null,
        budget_preference_label: budget || null,
        budget_applies_to: budgetType || null,
        priorities,
      });
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : 'Unable to save preferences.',
      );
    }
  };

  const handleConfirmReset = async () => {
    setResetting(true);
    setFormError(null);
    try {
      await revokeAndResetWorkspace();
      setConfirmReset(false);
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : 'Unable to reset workspace.',
      );
    } finally {
      setResetting(false);
    }
  };

  return (
    <div className="animate-page-in">
      <PageHeader
        eyebrow="ANONYMOUS WORKSPACE SETTINGS"
        title="Preferences & privacy"
        description="Save your district, budget preference, and care priorities to your anonymous workspace."
        badge={<Badge tone="teal">Persisted · Anonymous workspace</Badge>}
      />

      {(workspaceError || preferencesError || formError) && (
        <div className="mb-4">
          <ErrorBanner
            message={formError ?? workspaceError ?? preferencesError ?? 'Unable to load workspace.'}
            onRetry={
              workspaceError || preferencesError
                ? () => void refreshWorkspaceData()
                : undefined
            }
          />
        </div>
      )}

      <form
        onSubmit={handleSave}
        className="bg-white border border-[#e1e9ec] rounded-[13px] p-6 space-y-5"
      >
        {isBusy ? (
          <div className="flex items-center gap-2 text-xs text-[#75858c] py-2">
            <RefreshCw className="w-3.5 h-3.5 animate-spin" />
            Loading saved workspace preferences…
          </div>
        ) : (
          <>
            {preferences && !preferences.configured && (
              <div className="bg-[#f5f8fa] border border-[#e1e9ec] rounded-xl px-4 py-3 text-xs text-[#4f6872]">
                No preferences have been saved yet. Choose any fields below and
                save to link them with your Budget Planner.
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label
                  htmlFor="profileState"
                  className="block text-[11px] font-bold text-[#7c8e94] mb-1.5"
                >
                  State
                </label>
                {metadataLoading ? (
                  <select
                    id="profileState"
                    disabled
                    className="w-full border border-[#e1e9ec] rounded-lg px-3 py-2 text-xs text-[#75858c] bg-[#f5f8fa]"
                  >
                    <option>Loading states…</option>
                  </select>
                ) : !statesAvailable ? (
                  <select
                    id="profileState"
                    disabled
                    className="w-full border border-[#e1e9ec] rounded-lg px-3 py-2 text-xs text-[#75858c] bg-[#f5f8fa]"
                  >
                    <option>States unavailable (API offline)</option>
                  </select>
                ) : (
                  <select
                    id="profileState"
                    value={selectedState}
                    onChange={(e) => setSelectedState(e.target.value)}
                    disabled={preferencesSaving || resetting}
                    className="w-full border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
                  >
                    <option value="">Not selected</option>
                    {stateOptions.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                )}
              </div>

              <div>
                <label
                  htmlFor="profileDistrict"
                  className="block text-[11px] font-bold text-[#7c8e94] mb-1.5"
                >
                  District
                </label>
                {metadataLoading ? (
                  <select
                    id="profileDistrict"
                    disabled
                    className="w-full border border-[#e1e9ec] rounded-lg px-3 py-2 text-xs text-[#75858c] bg-[#f5f8fa]"
                  >
                    <option>Loading districts…</option>
                  </select>
                ) : !districtsAvailable ? (
                  <select
                    id="profileDistrict"
                    disabled
                    className="w-full border border-[#e1e9ec] rounded-lg px-3 py-2 text-xs text-[#75858c] bg-[#f5f8fa]"
                  >
                    <option>Districts unavailable (API offline)</option>
                  </select>
                ) : (
                  <select
                    id="profileDistrict"
                    value={district}
                    onChange={(e) => setDistrict(e.target.value)}
                    disabled={preferencesSaving || resetting}
                    className="w-full border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
                  >
                    <option value="">Not selected</option>
                    {districtOptions.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                )}
              </div>

              <div>
                <label
                  htmlFor="profileBudget"
                  className="block text-[11px] font-bold text-[#7c8e94] mb-1.5"
                >
                  Budget preference
                </label>
                <select
                  id="profileBudget"
                  value={budget}
                  onChange={(e) => setBudget(e.target.value)}
                  disabled={preferencesSaving || resetting}
                  className="w-full border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
                >
                  <option value="">Not selected</option>
                  {BUDGET_OPTIONS.map((b) => (
                    <option key={b} value={b}>
                      {b}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="profileScope"
                  className="block text-[11px] font-bold text-[#7c8e94] mb-1.5"
                >
                  Budget applies to
                </label>
                <select
                  id="profileScope"
                  value={budgetType}
                  onChange={(e) =>
                    setBudgetType(e.target.value as BudgetAppliesTo | '')
                  }
                  disabled={preferencesSaving || resetting}
                  className="w-full border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
                >
                  <option value="">Not selected</option>
                  <option value="One service">One service</option>
                  <option value="Overall care">Overall care</option>
                </select>
              </div>
            </div>

            <div>
              <span className="block text-[11px] font-bold text-[#7c8e94] mb-2">
                Priorities
              </span>
              <div className="flex flex-wrap gap-2">
                {PRIORITY_OPTIONS.map((opt) => {
                  const active = priorities.includes(opt.id);
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      disabled={preferencesSaving || resetting}
                      onClick={() => togglePriority(opt.id)}
                      className={`rounded-full px-3 py-1.5 text-xs font-semibold border transition cursor-pointer disabled:opacity-60 ${
                        active
                          ? 'bg-[#eaf5f8] border-[#10a6a3] text-[#117d74]'
                          : 'bg-white border-[#dae5e8] text-[#4f6872]'
                      }`}
                    >
                      {opt.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="pt-2 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <button
                  type="submit"
                  disabled={preferencesSaving || resetting || Boolean(workspaceError)}
                  className="inline-flex items-center gap-2 rounded-lg bg-[#1673b9] hover:bg-[#0c5f9f] text-white px-4 py-2 text-xs font-bold transition cursor-pointer disabled:opacity-60"
                >
                  <Save className="w-3.5 h-3.5" />
                  {preferencesSaving ? 'Saving…' : 'Save preferences'}
                </button>
                {preferences?.updated_at && (
                  <span className="text-[11px] text-[#75858c]">
                    Last saved: {formatDateTime(preferences.updated_at)}
                  </span>
                )}
              </div>

              {!confirmReset ? (
                <button
                  type="button"
                  disabled={resetting || preferencesSaving}
                  onClick={() => setConfirmReset(true)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 text-rose-700 hover:bg-rose-50 px-3 py-1.5 text-xs font-semibold transition cursor-pointer disabled:opacity-60"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  Revoke &amp; reset workspace
                </button>
              ) : (
                <div className="flex items-center gap-2">
                  <span className="text-[11px] text-rose-700 font-semibold">
                    Revoke saved workspace and start blank?
                  </span>
                  <button
                    type="button"
                    disabled={resetting}
                    onClick={() => void handleConfirmReset()}
                    className="rounded-lg bg-rose-600 hover:bg-rose-700 text-white px-3 py-1.5 text-[11px] font-bold cursor-pointer disabled:opacity-60"
                  >
                    {resetting ? 'Resetting…' : 'Confirm revoke'}
                  </button>
                  <button
                    type="button"
                    disabled={resetting}
                    onClick={() => setConfirmReset(false)}
                    className="rounded-lg border border-[#dae5e8] text-[#4f6872] px-3 py-1.5 text-[11px] font-semibold cursor-pointer"
                  >
                    Cancel
                  </button>
                </div>
              )}
            </div>
          </>
        )}

        <div className="bg-[#f5f8fa] border border-[#e1e9ec] rounded-xl p-4 text-xs text-[#4f6872] space-y-1.5">
          <p className="m-0">
            <b className="text-[#172b3a]">Privacy:</b>{' '}
            {preferences?.privacy_notice ??
              'Preferences and planned expenses are stored in the backend under your anonymous workspace ID protected by a hashed X-Workspace-Token (no login account or JWT). Clearing your browser storage prevents recovery of this anonymous workspace.'}
          </p>
          {workspace && (
            <p className="m-0 text-[11px] text-[#75858c]">
              Workspace ID: <code className="text-[#172b3a]">{workspace.workspace_id}</code> ·
              Status: {workspace.workspace_status} · Expenses saved: {workspace.planned_expenses_count}
            </p>
          )}
        </div>
      </form>
    </div>
  );
};
