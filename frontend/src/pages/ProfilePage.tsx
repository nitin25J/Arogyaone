import React, { useState } from 'react';
import { Save } from 'lucide-react';
import { useWorkspace } from '../context/WorkspaceContext';
import { PageHeader } from '../components/ui/PageHeader';
import { Badge } from '../components/ui/Badge';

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
  const { profile, facets, metadata, metadataLoading, saveProfile } =
    useWorkspace();
  const [district, setDistrict] = useState(profile.district);
  const [budget, setBudget] = useState(profile.budget);
  const [budgetType, setBudgetType] = useState(profile.budgetType);
  const [priorities, setPriorities] = useState<string[]>(profile.priorities);

  const districtOptions = facets?.districts ?? [];
  const districtsAvailable = districtOptions.length > 0;
  const stateDisplay = metadata?.coverage.hospital_states?.length
    ? metadata.coverage.hospital_states.join(', ')
    : metadataLoading
      ? 'Loading…'
      : 'Unavailable';

  const togglePriority = (id: string) => {
    setPriorities((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );
  };

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    saveProfile({ district, budget, budgetType, priorities });
  };

  return (
    <div className="animate-page-in">
      <PageHeader
        eyebrow="GUEST SETTINGS"
        title="Preferences & privacy"
        description="Update your care preferences for this browser session."
        badge={<Badge tone="amber">Session-only · Frontend</Badge>}
      />

      <form
        onSubmit={handleSave}
        className="bg-white border border-[#e1e9ec] rounded-[13px] p-6 space-y-5"
      >
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-[11px] font-bold text-[#7c8e94] mb-1.5">
              State
            </label>
            <input
              value={stateDisplay}
              disabled
              className="w-full border border-[#e1e9ec] rounded-lg px-3 py-2 text-xs text-[#75858c] bg-[#f5f8fa]"
            />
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
                className="w-full border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
              >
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
              className="w-full border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
            >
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
              onChange={(e) => setBudgetType(e.target.value)}
              className="w-full border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
            >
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
                  onClick={() => togglePriority(opt.id)}
                  className={`rounded-full px-3 py-1.5 text-xs font-semibold border transition cursor-pointer ${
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

        <div className="pt-2">
          <button
            type="submit"
            className="inline-flex items-center gap-2 rounded-lg bg-[#1673b9] hover:bg-[#0c5f9f] text-white px-4 py-2 text-xs font-bold transition cursor-pointer"
          >
            <Save className="w-3.5 h-3.5" />
            Save preferences
          </button>
        </div>

        <div className="bg-[#f5f8fa] border border-[#e1e9ec] rounded-xl p-4 text-xs text-[#4f6872]">
          <b className="text-[#172b3a]">Privacy:</b> Preferences, budget entries,
          and care plans are stored only in your browser session. The backend
          API is stateless and requires no user account or authentication.
        </div>
      </form>
    </div>
  );
};
