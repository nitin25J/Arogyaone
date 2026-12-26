import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Check, Pencil, Plus, RefreshCw, Trash2, X } from 'lucide-react';
import { useWorkspace } from '../context/WorkspaceContext';
import type { ExpenseCategory } from '../types/api';
import { formatDateTime, formatMoney } from '../utils/format';
import { PageHeader } from '../components/ui/PageHeader';
import { Badge } from '../components/ui/Badge';
import { ErrorBanner } from '../components/ui/ErrorBanner';

const EXPENSE_TYPES: ExpenseCategory[] = [
  'Consultation',
  'Diagnostic test',
  'Travel',
  'Procedure',
  'Medicine',
  'Other',
];

export const BudgetPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    workspaceLoading,
    workspaceError,
    budgetSummary,
    budgetLoading,
    budgetError,
    budgetSaving,
    saveCustomBudget,
    addExpense,
    updateExpense,
    removeExpense,
    refreshWorkspaceData,
    toast,
  } = useWorkspace();

  const [description, setDescription] = useState('');
  const [amount, setAmount] = useState('');
  const [category, setCategory] = useState<ExpenseCategory>('Consultation');

  const [customLimitInput, setCustomLimitInput] = useState('');
  const [showCustomForm, setShowCustomForm] = useState(false);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editDescription, setEditDescription] = useState('');
  const [editAmount, setEditAmount] = useState('');
  const [editCategory, setEditCategory] = useState<ExpenseCategory>('Consultation');

  const isLoading = workspaceLoading || budgetLoading;
  const currency = budgetSummary?.budget_currency ?? 'INR';
  const budgetLimit = budgetSummary?.budget_limit ?? null;
  const allocatedAmount = budgetSummary?.allocated_amount ?? null;
  const remainingAmount = budgetSummary?.remaining_amount ?? null;
  const isOverBudget = budgetSummary?.is_over_budget === true;
  const overBudgetAmount = budgetSummary?.over_budget_amount ?? 0;
  const utilizationPct = budgetSummary?.utilization_pct ?? null;
  const barWidthPct = utilizationPct !== null ? Math.min(100, Math.max(0, utilizationPct)) : 0;
  const expenses = budgetSummary?.expenses ?? [];
  const mixedCurrencyEntries = Object.entries(
    budgetSummary?.allocated_totals_by_currency ?? {},
  );

  const handleAddSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = description.trim();
    const numeric = Number(amount);
    if (!trimmed || !(numeric > 0)) {
      toast('Enter an expense description and a positive amount.', 'warning');
      return;
    }
    try {
      await addExpense({
        description: trimmed,
        amount: numeric,
        currency: 'INR',
        category,
      });
      setDescription('');
      setAmount('');
    } catch {
      // handled in context error + toast
    }
  };

  const startEdit = (item: (typeof expenses)[number]) => {
    setEditingId(item.expense_id);
    setEditDescription(item.description);
    setEditAmount(String(item.amount));
    setEditCategory(item.category);
  };

  const cancelEdit = () => {
    setEditingId(null);
  };

  const handleSaveEdit = async (expenseId: string) => {
    const trimmed = editDescription.trim();
    const numeric = Number(editAmount);
    if (!trimmed || !(numeric > 0)) {
      toast('Enter a non-empty description and a positive amount.', 'warning');
      return;
    }
    try {
      await updateExpense(expenseId, {
        description: trimmed,
        amount: numeric,
        category: editCategory,
      });
      setEditingId(null);
    } catch {
      // handled in context error + toast
    }
  };

  const handleSaveCustomLimit = async (e: React.FormEvent) => {
    e.preventDefault();
    const numeric = Number(customLimitInput);
    if (!(numeric > 0)) {
      toast('Enter a positive custom budget limit.', 'warning');
      return;
    }
    try {
      await saveCustomBudget({
        budget_limit: numeric,
        currency: 'INR',
        budget_context: budgetSummary?.budget_context ?? null,
      });
      setCustomLimitInput('');
      setShowCustomForm(false);
    } catch {
      // handled in context error + toast
    }
  };

  const handleClearCustomLimit = async () => {
    try {
      await saveCustomBudget({
        budget_limit: null,
        currency: budgetSummary?.budget_currency ?? 'INR',
        budget_context: budgetSummary?.budget_context ?? null,
      });
    } catch {
      // handled in context error + toast
    }
  };

  const renderSourceCaption = () => {
    if (!budgetSummary) return 'Loading budget configuration…';
    switch (budgetSummary.budget_source) {
      case 'custom_budget_plan':
        return budgetSummary.budget_preference_label
          ? `Custom planning limit (overrides preference: ${budgetSummary.budget_preference_label})`
          : 'Custom planning limit saved in your workspace';
      case 'preference_range_upper':
        return `Upper bound of saved preference: ${budgetSummary.budget_preference_label}`;
      case 'open_ended_preference':
        return `Open-ended preference (${budgetSummary.budget_preference_label}): no upper limit assumed`;
      default:
        return 'No planning budget configured yet — set one in Preferences or below';
    }
  };

  return (
    <div className="animate-page-in">
      <PageHeader
        eyebrow="PERSONAL PLANNING"
        title="Budget planner"
        description="Track your own planned healthcare expenses with server-side persistence. Arogyaone does not assume a hospital quote."
        badge={<Badge tone="teal">Persisted · Anonymous workspace</Badge>}
      />

      {(workspaceError || budgetError) && (
        <div className="mb-4">
          <ErrorBanner
            message={workspaceError ?? budgetError ?? 'Unable to load budget planner.'}
            onRetry={() => void refreshWorkspaceData()}
          />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-[0.85fr_1.15fr] gap-5 items-start">
        <div className="space-y-4">
          <div className="arogya-budget-gradient rounded-[13px] p-6 text-white shadow-[0_12px_32px_rgba(20,55,72,0.14)]">
            <span className="text-[10px] font-extrabold tracking-[1.6px] text-[#9de6e1] uppercase">
              YOUR PLANNING BUDGET
            </span>

            {isLoading ? (
              <div className="flex items-center gap-2 text-sm text-[#c6e5e7] py-4">
                <RefreshCw className="w-4 h-4 animate-spin" />
                Loading budget summary…
              </div>
            ) : (
              <>
                <strong className="block text-4xl font-extrabold tracking-tight mt-2 mb-1">
                  {budgetLimit !== null
                    ? formatMoney(budgetLimit, currency)
                    : budgetSummary?.budget_source === 'open_ended_preference'
                      ? 'No upper limit'
                      : 'Not set'}
                </strong>
                <small className="block text-xs text-[#c6e5e7]">
                  {renderSourceCaption()}
                </small>

                {budgetLimit !== null && (
                  <div className="h-2 rounded-full bg-white/20 overflow-hidden my-5">
                    <div
                      className={`h-full rounded-full transition-all duration-300 ${
                        isOverBudget ? 'bg-rose-300' : 'bg-[#62d5c7]'
                      }`}
                      style={{ width: `${barWidthPct}%` }}
                    />
                  </div>
                )}

                {budgetSummary?.currency_status === 'mixed_currencies' ? (
                  <div className="mt-4 space-y-1 text-xs text-[#e6f5f6]">
                    <p className="m-0 font-semibold text-amber-200">
                      Mixed currencies detected — totals are shown separately:
                    </p>
                    {mixedCurrencyEntries.map(([curr, total]) => (
                      <div key={curr} className="flex justify-between">
                        <span>Allocated ({curr})</span>
                        <b>{formatMoney(total, curr)}</b>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="mt-4 flex flex-wrap justify-between gap-2 text-xs text-[#e6f5f6]">
                    <span>
                      Allocated:{' '}
                      {allocatedAmount !== null
                        ? formatMoney(allocatedAmount, currency)
                        : '—'}
                    </span>
                    <span>
                      {remainingAmount === null
                        ? 'Remaining: Not calculable'
                        : isOverBudget
                          ? `Over budget by ${formatMoney(overBudgetAmount, currency)} (${formatMoney(remainingAmount, currency)})`
                          : `Remaining: ${formatMoney(remainingAmount, currency)}`}
                    </span>
                  </div>
                )}

                {utilizationPct !== null && (
                  <p className="mt-2 mb-0 text-[11px] text-[#c6e5e7]">
                    Utilization: {utilizationPct.toFixed(1)}%
                  </p>
                )}

                <div className="mt-5 pt-4 border-t border-white/15 flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => navigate('/profile')}
                    className="rounded-lg bg-white/15 hover:bg-white/25 text-white px-3 py-1.5 text-[11px] font-semibold transition cursor-pointer"
                  >
                    Edit preference →
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowCustomForm((prev) => !prev)}
                    className="rounded-lg bg-white/15 hover:bg-white/25 text-white px-3 py-1.5 text-[11px] font-semibold transition cursor-pointer"
                  >
                    {showCustomForm ? 'Close custom limit' : 'Set custom limit'}
                  </button>
                  {budgetSummary?.budget_source === 'custom_budget_plan' && (
                    <button
                      type="button"
                      disabled={budgetSaving}
                      onClick={() => void handleClearCustomLimit()}
                      className="rounded-lg bg-white/10 hover:bg-white/20 text-[#e6f5f6] px-3 py-1.5 text-[11px] font-semibold transition cursor-pointer disabled:opacity-60"
                    >
                      Revert to preference
                    </button>
                  )}
                </div>

                {showCustomForm && (
                  <form
                    onSubmit={handleSaveCustomLimit}
                    className="mt-4 flex flex-wrap items-center gap-2"
                  >
                    <input
                      type="number"
                      min="1"
                      step="0.01"
                      value={customLimitInput}
                      onChange={(e) => setCustomLimitInput(e.target.value)}
                      placeholder="Custom limit in ₹"
                      className="flex-1 min-w-[140px] rounded-lg px-3 py-1.5 text-xs text-[#172b3a] bg-white border border-transparent"
                    />
                    <button
                      type="submit"
                      disabled={budgetSaving}
                      className="rounded-lg bg-[#62d5c7] hover:bg-[#4ec5b7] text-[#143748] px-3 py-1.5 text-xs font-bold transition cursor-pointer disabled:opacity-60"
                    >
                      {budgetSaving ? 'Saving…' : 'Save limit'}
                    </button>
                  </form>
                )}
              </>
            )}
          </div>

          <div className="bg-[#f5f8fa] border border-[#e1e9ec] rounded-[13px] p-4 text-[11px] text-[#4f6872] space-y-1">
            <p className="m-0">
              <b className="text-[#172b3a]">Disclaimer:</b>{' '}
              {budgetSummary?.disclaimer ??
                'Planned expenses and budget limits are personal planning estimates entered by the user. They are not hospital quotations, verified clinical prices, or insurance approvals.'}
            </p>
            {budgetSummary?.updated_at && (
              <p className="m-0 text-[#75858c]">
                Last updated: {formatDateTime(budgetSummary.updated_at)}
              </p>
            )}
          </div>
        </div>

        <section className="bg-white border border-[#e1e9ec] rounded-[13px] p-6">
          <h2 className="text-base font-bold text-[#17332d] m-0">
            Add a planned expense
          </h2>
          <form onSubmit={handleAddSubmit} className="mt-4 space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <input
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="e.g. Consultation / test"
                disabled={budgetSaving || isLoading || Boolean(workspaceError)}
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white disabled:bg-[#f5f8fa]"
              />
              <input
                type="number"
                min="0.01"
                step="0.01"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="Amount in ₹"
                disabled={budgetSaving || isLoading || Boolean(workspaceError)}
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white disabled:bg-[#f5f8fa]"
              />
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as ExpenseCategory)}
                disabled={budgetSaving || isLoading || Boolean(workspaceError)}
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white disabled:bg-[#f5f8fa]"
              >
                {EXPENSE_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                disabled={budgetSaving || isLoading || Boolean(workspaceError)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#1673b9] hover:bg-[#0c5f9f] text-white px-4 py-2 text-xs font-bold transition cursor-pointer disabled:opacity-60"
              >
                <Plus className="w-3.5 h-3.5" />
                {budgetSaving ? 'Saving…' : 'Add expense'}
              </button>
            </div>
          </form>

          <div className="mt-6 pt-5 border-t border-[#edf1f2]">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-bold text-[#17332d] m-0">
                Planned items ({expenses.length})
              </h3>
            </div>
            <p className="text-[11px] text-[#75858c] mt-0.5 mb-3">
              Saved in your anonymous workspace on the backend server.
            </p>

            {isLoading ? (
              <p className="text-xs text-[#75858c] m-0">Loading expenses…</p>
            ) : expenses.length === 0 ? (
              <p className="text-xs text-[#75858c] m-0">
                No planned expenses saved yet.
              </p>
            ) : (
              <div className="divide-y divide-[#edf1f2]">
                {expenses.map((item) => {
                  const isEditing = editingId === item.expense_id;
                  return (
                    <div
                      key={item.expense_id}
                      className="py-3 text-xs"
                    >
                      {isEditing ? (
                        <div className="space-y-2">
                          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                            <input
                              type="text"
                              value={editDescription}
                              onChange={(e) => setEditDescription(e.target.value)}
                              aria-label="Edit expense description"
                              className="border border-[#dae5e8] rounded-lg px-2.5 py-1.5 text-xs text-[#172b3a] bg-white"
                            />
                            <input
                              type="number"
                              min="0.01"
                              step="0.01"
                              value={editAmount}
                              onChange={(e) => setEditAmount(e.target.value)}
                              aria-label="Edit expense amount"
                              className="border border-[#dae5e8] rounded-lg px-2.5 py-1.5 text-xs text-[#172b3a] bg-white"
                            />
                            <select
                              value={editCategory}
                              onChange={(e) =>
                                setEditCategory(e.target.value as ExpenseCategory)
                              }
                              aria-label="Edit expense category"
                              className="border border-[#dae5e8] rounded-lg px-2.5 py-1.5 text-xs text-[#172b3a] bg-white"
                            >
                              {EXPENSE_TYPES.map((t) => (
                                <option key={t} value={t}>
                                  {t}
                                </option>
                              ))}
                            </select>
                          </div>
                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              disabled={budgetSaving}
                              onClick={() => void handleSaveEdit(item.expense_id)}
                              className="inline-flex items-center gap-1 rounded-md bg-[#10a6a3] hover:bg-[#0d8d8a] text-white px-2.5 py-1 text-[11px] font-bold cursor-pointer disabled:opacity-60"
                            >
                              <Check className="w-3 h-3" />
                              Save
                            </button>
                            <button
                              type="button"
                              disabled={budgetSaving}
                              onClick={cancelEdit}
                              className="inline-flex items-center gap-1 rounded-md border border-[#dae5e8] text-[#4f6872] px-2.5 py-1 text-[11px] font-semibold cursor-pointer"
                            >
                              <X className="w-3 h-3" />
                              Cancel
                            </button>
                          </div>
                        </div>
                      ) : (
                        <div className="flex items-center justify-between gap-3">
                          <div>
                            <span className="font-bold text-[#172b3a]">
                              {item.description}
                            </span>
                            <span className="text-[#75858c]">
                              {' '}
                              · {item.category}
                            </span>
                          </div>
                          <div className="flex items-center gap-3 shrink-0">
                            <b className="text-[#17332d]">
                              {formatMoney(item.amount, item.currency)}
                            </b>
                            <button
                              type="button"
                              disabled={budgetSaving}
                              onClick={() => startEdit(item)}
                              aria-label={`Edit ${item.description}`}
                              className="text-[#1673b9] hover:text-[#0c5f9f] cursor-pointer disabled:opacity-50"
                            >
                              <Pencil className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              disabled={budgetSaving}
                              onClick={() => void removeExpense(item.expense_id)}
                              aria-label={`Remove ${item.description}`}
                              className="text-rose-600 hover:text-rose-800 cursor-pointer disabled:opacity-50"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
};
