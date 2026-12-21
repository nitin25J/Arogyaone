import React, { useState } from 'react';
import { CheckSquare, Plus, Trash2 } from 'lucide-react';
import { useWorkspace } from '../context/WorkspaceContext';
import { PageHeader } from '../components/ui/PageHeader';
import { Badge } from '../components/ui/Badge';
import { EmptyState } from '../components/ui/EmptyState';

export const PlansPage: React.FC = () => {
  const { plans, addPlan, togglePlan, removePlan, toast } = useWorkspace();
  const [name, setName] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      toast('Enter a plan name.', 'warning');
      return;
    }
    addPlan(name.trim());
    setName('');
  };

  return (
    <div className="animate-page-in">
      <PageHeader
        eyebrow="CARE ORGANISATION"
        title="My care plans"
        description="Create a simple checklist for the information and visits you want to organise."
        badge={<Badge tone="amber">Session-only · Frontend</Badge>}
      />

      <div className="bg-white border border-[#e1e9ec] rounded-[13px] p-6">
        <form onSubmit={handleSubmit} className="flex flex-wrap gap-3 mb-6">
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Plan name, e.g. Diagnostic follow-up"
            className="flex-1 min-w-[220px] border border-[#dae5e8] rounded-lg px-3.5 py-2 text-xs text-[#172b3a] bg-white"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#1673b9] hover:bg-[#0c5f9f] text-white px-4 py-2 text-xs font-bold transition cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            Create plan
          </button>
        </form>

        {plans.length === 0 ? (
          <EmptyState
            icon={<CheckSquare className="w-5 h-5" />}
            title="No saved plans yet"
            description="Create a plan above to organise your next healthcare steps in this browser session."
          />
        ) : (
          <div className="divide-y divide-[#edf1f2]">
            {plans.map((plan) => (
              <div
                key={plan.id}
                className="py-3.5 flex items-center gap-3 justify-between"
              >
                <label className="flex items-center gap-3 cursor-pointer flex-1 min-w-0">
                  <input
                    type="checkbox"
                    checked={plan.done}
                    onChange={() => togglePlan(plan.id)}
                    className="w-4 h-4 accent-[#10a6a3] cursor-pointer"
                  />
                  <div className="min-w-0">
                    <b
                      className={`block text-xs ${
                        plan.done
                          ? 'line-through text-[#8b999d]'
                          : 'text-[#172b3a]'
                      }`}
                    >
                      {plan.name}
                    </b>
                    <small className="block text-[10px] text-[#8b999e]">
                      {plan.done
                        ? 'Marked complete'
                        : 'In progress · Session-only plan'}
                    </small>
                  </div>
                </label>
                <button
                  type="button"
                  onClick={() => removePlan(plan.id)}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-rose-600 hover:text-rose-800 cursor-pointer"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  Remove
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
