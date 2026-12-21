import React, { useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { useWorkspace } from '../context/WorkspaceContext';
import { formatMoney, parseBudgetLimit } from '../utils/format';
import { PageHeader } from '../components/ui/PageHeader';
import { Badge } from '../components/ui/Badge';

const EXPENSE_TYPES = [
  'Consultation',
  'Diagnostic test',
  'Travel',
  'Procedure',
  'Medicine',
  'Other',
];

export const BudgetPage: React.FC = () => {
  const { profile, expenses, addExpense, removeExpense, toast } =
    useWorkspace();
  const [name, setName] = useState('');
  const [amount, setAmount] = useState('');
  const [type, setType] = useState('Consultation');

  const limit = parseBudgetLimit(profile.budget);
  const total = expenses.reduce((sum, x) => sum + x.amount, 0);
  const remaining = limit - total;
  const pct = Math.min(100, (total / Math.max(1, limit)) * 100);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const numeric = Number(amount);
    if (!name.trim() || !(numeric > 0)) {
      toast('Enter an expense name and a positive amount.', 'warning');
      return;
    }
    addExpense({ name: name.trim(), amount: numeric, type });
    setName('');
    setAmount('');
  };

  return (
    <div className="animate-page-in">
      <PageHeader
        eyebrow="PERSONAL PLANNING"
        title="Budget planner"
        description="Add your own expected expenses. Arogyaone does not assume a hospital quote."
        badge={<Badge tone="amber">Session-only · Frontend</Badge>}
      />

      <div className="grid grid-cols-1 lg:grid-cols-[0.8fr_1.2fr] gap-5 items-start">
        <div className="arogya-budget-gradient rounded-[13px] p-6 text-white shadow-[0_12px_32px_rgba(20,55,72,0.14)]">
          <span className="text-[10px] font-extrabold tracking-[1.6px] text-[#9de6e1] uppercase">
            YOUR PLANNING BUDGET
          </span>
          <strong className="block text-4xl font-extrabold tracking-tight mt-2 mb-1">
            {formatMoney(limit)}
          </strong>
          <small className="text-xs text-[#c6e5e7]">
            Based on your selected preference: {profile.budget}
          </small>

          <div className="h-2 rounded-full bg-white/20 overflow-hidden my-5">
            <div
              className="h-full bg-[#62d5c7] rounded-full transition-all duration-300"
              style={{ width: `${pct}%` }}
            />
          </div>

          <div className="flex justify-between text-xs text-[#e6f5f6]">
            <span>Allocated: {formatMoney(total)}</span>
            <span>
              {remaining >= 0 ? 'Remaining' : 'Over budget'}:{' '}
              {formatMoney(Math.abs(remaining))}
            </span>
          </div>
        </div>

        <section className="bg-white border border-[#e1e9ec] rounded-[13px] p-6">
          <h2 className="text-base font-bold text-[#17332d] m-0">
            Add a planned expense
          </h2>
          <form onSubmit={handleSubmit} className="mt-4 space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Consultation / test"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
              />
              <input
                type="number"
                min="1"
                step="any"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="Amount in ₹"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
              />
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <select
                value={type}
                onChange={(e) => setType(e.target.value)}
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
              >
                {EXPENSE_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#1673b9] hover:bg-[#0c5f9f] text-white px-4 py-2 text-xs font-bold transition cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" />
                Add expense
              </button>
            </div>
          </form>

          <div className="mt-6 pt-5 border-t border-[#edf1f2]">
            <h3 className="text-sm font-bold text-[#17332d] m-0">
              Planned items
            </h3>
            <p className="text-[11px] text-[#75858c] mt-0.5 mb-3">
              Saved only in this open browser session (not stored on server).
            </p>
            {expenses.length === 0 ? (
              <p className="text-xs text-[#75858c] m-0">
                No expenses added yet.
              </p>
            ) : (
              <div className="divide-y divide-[#edf1f2]">
                {expenses.map((item) => (
                  <div
                    key={item.id}
                    className="py-3 flex items-center justify-between gap-3 text-xs"
                  >
                    <div>
                      <span className="font-bold text-[#172b3a]">
                        {item.name}
                      </span>
                      <span className="text-[#75858c]"> · {item.type}</span>
                    </div>
                    <div className="flex items-center gap-3">
                      <b className="text-[#17332d]">
                        {formatMoney(item.amount)}
                      </b>
                      <button
                        type="button"
                        onClick={() => removeExpense(item.id)}
                        aria-label={`Remove ${item.name}`}
                        className="text-rose-600 hover:text-rose-800 cursor-pointer"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
};
