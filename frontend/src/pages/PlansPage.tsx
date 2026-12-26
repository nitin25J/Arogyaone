import React, { useState } from 'react';
import {
  Check,
  CheckSquare,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
  X,
} from 'lucide-react';
import { useWorkspace } from '../context/WorkspaceContext';
import type { CarePlanOut } from '../types/api';
import { formatDateTime } from '../utils/format';
import { PageHeader } from '../components/ui/PageHeader';
import { Badge } from '../components/ui/Badge';
import { EmptyState } from '../components/ui/EmptyState';
import { ErrorBanner } from '../components/ui/ErrorBanner';

export const PlansPage: React.FC = () => {
  const {
    workspaceLoading,
    workspaceError,
    carePlansSummary,
    carePlansLoading,
    carePlansError,
    carePlansSaving,
    addPlan,
    updatePlan,
    removePlan,
    refreshWorkspaceData,
    toast,
  } = useWorkspace();

  const [name, setName] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState('');
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const isLoading = workspaceLoading || carePlansLoading;
  const plans = carePlansSummary?.items ?? [];
  const totalCount = carePlansSummary?.total_count ?? 0;
  const completedCount = carePlansSummary?.completed_count ?? 0;
  const inProgressCount = carePlansSummary?.in_progress_count ?? 0;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    const trimmed = name.trim();
    if (!trimmed) {
      toast('Enter a plan name.', 'warning');
      setFormError('Plan name is required.');
      return;
    }
    try {
      await addPlan({ plan_name: trimmed });
      setName('');
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : 'Unable to save care plan.',
      );
    }
  };

  const handleToggle = async (plan: CarePlanOut) => {
    setFormError(null);
    const nextStatus =
      plan.status === 'completed' ? 'in_progress' : 'completed';
    try {
      await updatePlan(plan.plan_id, { status: nextStatus });
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : 'Unable to update care plan.',
      );
    }
  };

  const startEdit = (plan: CarePlanOut) => {
    setEditingId(plan.plan_id);
    setEditName(plan.plan_name);
    setConfirmDeleteId(null);
    setFormError(null);
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditName('');
  };

  const handleSaveEdit = async (planId: string) => {
    const trimmed = editName.trim();
    if (!trimmed) {
      toast('Plan name cannot be empty.', 'warning');
      return;
    }
    setFormError(null);
    try {
      await updatePlan(planId, { plan_name: trimmed });
      setEditingId(null);
      setEditName('');
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : 'Unable to rename care plan.',
      );
    }
  };

  const handleConfirmDelete = async (planId: string) => {
    setFormError(null);
    try {
      await removePlan(planId);
      setConfirmDeleteId(null);
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : 'Unable to delete care plan.',
      );
    }
  };

  return (
    <div className="animate-page-in">
      <PageHeader
        eyebrow="CARE ORGANISATION"
        title="My care plans"
        description="Create a simple checklist for the information and visits you want to organise."
        badge={<Badge tone="teal">Persisted · Anonymous workspace</Badge>}
      />

      {(workspaceError || carePlansError || formError) && (
        <div className="mb-4">
          <ErrorBanner
            message={
              formError ??
              workspaceError ??
              carePlansError ??
              'Unable to load care plans.'
            }
            onRetry={
              workspaceError || carePlansError
                ? () => void refreshWorkspaceData()
                : undefined
            }
          />
        </div>
      )}

      <div className="bg-white border border-[#e1e9ec] rounded-[13px] p-6 space-y-5">
        <form onSubmit={handleSubmit} className="flex flex-wrap gap-3">
          <input
            type="text"
            value={name}
            maxLength={200}
            disabled={carePlansSaving || isLoading || Boolean(workspaceError)}
            onChange={(e) => {
              setName(e.target.value);
              if (formError) setFormError(null);
            }}
            placeholder="Plan name, e.g. Diagnostic follow-up"
            className="flex-1 min-w-[220px] border border-[#dae5e8] rounded-lg px-3.5 py-2 text-xs text-[#172b3a] bg-white disabled:bg-[#f5f8fa]"
          />
          <button
            type="submit"
            disabled={carePlansSaving || isLoading || Boolean(workspaceError)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#1673b9] hover:bg-[#0c5f9f] text-white px-4 py-2 text-xs font-bold transition cursor-pointer disabled:opacity-60"
          >
            <Plus className="w-3.5 h-3.5" />
            {carePlansSaving ? 'Saving…' : 'Create plan'}
          </button>
        </form>

        {!isLoading && totalCount > 0 && (
          <div className="flex flex-wrap items-center gap-3 text-[11px] text-[#4f6872]">
            <span>
              Total: <b className="text-[#172b3a]">{totalCount}</b>
            </span>
            <span>·</span>
            <span>
              In progress: <b className="text-[#1673b9]">{inProgressCount}</b>
            </span>
            <span>·</span>
            <span>
              Completed: <b className="text-[#117d74]">{completedCount}</b>
            </span>
          </div>
        )}

        {isLoading ? (
          <div className="flex items-center gap-2 text-xs text-[#75858c] py-4">
            <RefreshCw className="w-3.5 h-3.5 animate-spin" />
            Loading saved care plans…
          </div>
        ) : plans.length === 0 ? (
          <EmptyState
            icon={<CheckSquare className="w-5 h-5" />}
            title="No saved plans yet"
            description="Create a plan above to organise your next healthcare steps in your anonymous workspace."
          />
        ) : (
          <div className="divide-y divide-[#edf1f2]">
            {plans.map((plan) => {
              const isCompleted = plan.status === 'completed';
              const isEditing = editingId === plan.plan_id;
              const isConfirmingDelete = confirmDeleteId === plan.plan_id;

              return (
                <div
                  key={plan.plan_id}
                  className="py-3.5"
                >
                  {isEditing ? (
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        type="text"
                        value={editName}
                        maxLength={200}
                        aria-label="Edit plan name"
                        disabled={carePlansSaving}
                        onChange={(e) => setEditName(e.target.value)}
                        className="flex-1 min-w-[200px] border border-[#dae5e8] rounded-lg px-3 py-1.5 text-xs text-[#172b3a] bg-white"
                      />
                      <button
                        type="button"
                        disabled={carePlansSaving}
                        onClick={() => void handleSaveEdit(plan.plan_id)}
                        className="inline-flex items-center gap-1 rounded-md bg-[#10a6a3] hover:bg-[#0d8d8a] text-white px-2.5 py-1.5 text-[11px] font-bold cursor-pointer disabled:opacity-60"
                      >
                        <Check className="w-3 h-3" />
                        Save
                      </button>
                      <button
                        type="button"
                        disabled={carePlansSaving}
                        onClick={cancelEdit}
                        className="inline-flex items-center gap-1 rounded-md border border-[#dae5e8] text-[#4f6872] px-2.5 py-1.5 text-[11px] font-semibold cursor-pointer"
                      >
                        <X className="w-3 h-3" />
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <div className="flex flex-wrap items-center gap-3 justify-between">
                      <label className="flex items-center gap-3 cursor-pointer flex-1 min-w-0">
                        <input
                          type="checkbox"
                          checked={isCompleted}
                          disabled={carePlansSaving}
                          onChange={() => void handleToggle(plan)}
                          className="w-4 h-4 accent-[#10a6a3] cursor-pointer disabled:opacity-60"
                        />
                        <div className="min-w-0">
                          <b
                            className={`block text-xs ${
                              isCompleted
                                ? 'line-through text-[#8b999d]'
                                : 'text-[#172b3a]'
                            }`}
                          >
                            {plan.plan_name}
                          </b>
                          <small className="block text-[10px] text-[#8b999e]">
                            {isCompleted ? 'Completed' : 'In progress'} · Saved{' '}
                            {formatDateTime(plan.updated_at)}
                          </small>
                        </div>
                      </label>

                      {isConfirmingDelete ? (
                        <div className="flex items-center gap-2 shrink-0">
                          <span className="text-[11px] text-rose-700 font-semibold">
                            Delete plan?
                          </span>
                          <button
                            type="button"
                            disabled={carePlansSaving}
                            onClick={() => void handleConfirmDelete(plan.plan_id)}
                            className="rounded-md bg-rose-600 hover:bg-rose-700 text-white px-2.5 py-1 text-[11px] font-bold cursor-pointer disabled:opacity-60"
                          >
                            Confirm
                          </button>
                          <button
                            type="button"
                            disabled={carePlansSaving}
                            onClick={() => setConfirmDeleteId(null)}
                            className="rounded-md border border-[#dae5e8] text-[#4f6872] px-2.5 py-1 text-[11px] font-semibold cursor-pointer"
                          >
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <div className="flex items-center gap-3 shrink-0">
                          <button
                            type="button"
                            disabled={carePlansSaving}
                            onClick={() => startEdit(plan)}
                            aria-label={`Edit ${plan.plan_name}`}
                            className="inline-flex items-center gap-1 text-xs font-semibold text-[#1673b9] hover:text-[#0c5f9f] cursor-pointer disabled:opacity-50"
                          >
                            <Pencil className="w-3.5 h-3.5" />
                            Edit
                          </button>
                          <button
                            type="button"
                            disabled={carePlansSaving}
                            onClick={() => {
                              setConfirmDeleteId(plan.plan_id);
                              setEditingId(null);
                            }}
                            aria-label={`Remove ${plan.plan_name}`}
                            className="inline-flex items-center gap-1 text-xs font-semibold text-rose-600 hover:text-rose-800 cursor-pointer disabled:opacity-50"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                            Remove
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}

        <div className="bg-[#f5f8fa] border border-[#e1e9ec] rounded-xl p-3.5 text-[11px] text-[#4f6872]">
          <b className="text-[#172b3a]">Note:</b>{' '}
          {carePlansSummary?.disclaimer ??
            'Care plans are personal organizational checklists created by the user. They are not clinical diagnoses, treatment recommendations, or confirmed hospital bookings.'}{' '}
          Plans are saved under your anonymous workspace; clearing browser storage
          prevents recovery of this workspace.
        </div>
      </div>
    </div>
  );
};
