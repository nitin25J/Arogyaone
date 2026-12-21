import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Check, Plus, Search, Trash2 } from 'lucide-react';
import { api, ApiError } from '../services/api';
import { useWorkspace } from '../context/WorkspaceContext';
import type {
  FacilityComparisonResponse,
  FacilityListItem,
} from '../types/api';
import { formatDate } from '../utils/format';
import { PageHeader } from '../components/ui/PageHeader';
import { Badge } from '../components/ui/Badge';
import { EmptyState } from '../components/ui/EmptyState';
import { ErrorBanner } from '../components/ui/ErrorBanner';
import { TableSkeleton } from '../components/ui/Skeleton';

export const ComparePage: React.FC = () => {
  const { facets, compareIds, toggleCompare, clearCompare } = useWorkspace();
  const [search, setSearch] = useState('');
  const [district, setDistrict] = useState('');
  const [candidates, setCandidates] = useState<FacilityListItem[]>([]);
  const [candidatesLoading, setCandidatesLoading] = useState(false);
  const [candidatesError, setCandidatesError] = useState<{
    message: string;
    requestId?: string | null;
  } | null>(null);

  const [comparison, setComparison] =
    useState<FacilityComparisonResponse | null>(null);
  const [comparing, setComparing] = useState(false);
  const [compareError, setCompareError] = useState<{
    message: string;
    requestId?: string | null;
  } | null>(null);
  const candidatesSeqRef = useRef(0);

  const fetchCandidates = useCallback(async () => {
    const seq = ++candidatesSeqRef.current;
    setCandidatesLoading(true);
    setCandidatesError(null);
    try {
      const res = await api.listFacilities({
        q: search || undefined,
        district: district || undefined,
        page: 1,
        page_size: 12,
      });
      if (seq === candidatesSeqRef.current) setCandidates(res.items);
    } catch (err) {
      if (seq === candidatesSeqRef.current) {
        setCandidates([]);
        setCandidatesError(
          err instanceof ApiError
            ? { message: err.message, requestId: err.requestId }
            : { message: 'Failed to search hospital facilities.' },
        );
      }
    } finally {
      if (seq === candidatesSeqRef.current) setCandidatesLoading(false);
    }
  }, [search, district]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void fetchCandidates();
    }, 220);
    return () => window.clearTimeout(t);
  }, [fetchCandidates]);

  useEffect(() => {
    if (compareIds.length < 2) {
      setComparison(null);
      setCompareError(null);
      return;
    }

    let cancelled = false;
    const runCompare = async () => {
      setComparing(true);
      setCompareError(null);
      try {
        const res = await api.compareFacilities({ hospital_ids: compareIds });
        if (!cancelled) setComparison(res);
      } catch (err) {
        if (!cancelled) {
          setCompareError(
            err instanceof ApiError
              ? { message: err.message, requestId: err.requestId }
              : { message: 'Failed to compare selected facilities.' },
          );
        }
      } finally {
        if (!cancelled) setComparing(false);
      }
    };

    void runCompare();
    return () => {
      cancelled = true;
    };
  }, [compareIds]);

  return (
    <div className="animate-page-in space-y-6">
      <PageHeader
        eyebrow="SIDE-BY-SIDE REVIEW"
        title="Compare providers"
        description="Select 2 to 5 empaneled facility records to compare verified PostgreSQL attributes without rankings."
        action={
          compareIds.length > 0 && (
            <button
              type="button"
              onClick={clearCompare}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#dae5e8] bg-white px-3 py-2 text-xs font-bold text-[#4f6872] hover:border-rose-300 hover:text-rose-700 transition cursor-pointer"
            >
              <Trash2 className="w-3.5 h-3.5" />
              Clear shortlist ({compareIds.length})
            </button>
          )
        }
      />

      <div className="bg-white border border-[#e1e9ec] rounded-[13px] p-5 space-y-4">
        <div className="flex flex-wrap gap-3">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="w-3.5 h-3.5 text-[#75858c] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search hospital name to add…"
              className="w-full border border-[#dae5e8] rounded-lg pl-8 pr-3 py-2 text-xs text-[#172b3a] bg-white"
            />
          </div>
          <select
            value={district}
            onChange={(e) => setDistrict(e.target.value)}
            className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
          >
            <option value="">All districts</option>
            {(facets?.districts ?? []).map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </div>

        {candidatesError ? (
          <ErrorBanner
            title="Unable to search facilities"
            message={candidatesError.message}
            requestId={candidatesError.requestId}
            onRetry={fetchCandidates}
          />
        ) : candidatesLoading ? (
          <p className="text-xs text-[#75858c]">Loading facility options…</p>
        ) : candidates.length === 0 ? (
          <EmptyState title="No matching facilities" />
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {candidates.map((h) => {
              const selected = compareIds.includes(h.hospital_id);
              return (
                <div
                  key={h.hospital_id}
                  className="border border-[#e1e9ec] rounded-xl p-3.5 flex items-center justify-between gap-3 bg-[#f9fbfc]"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-[#172b3a] truncate m-0">
                      {h.hospital_name}
                    </p>
                    <p className="text-[11px] text-[#75858c] truncate m-0">
                      {h.location.district} · {h.hospital_type}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => toggleCompare(h.hospital_id)}
                    className={`shrink-0 inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-[11px] font-bold cursor-pointer transition ${
                      selected
                        ? 'bg-[#eaf5f8] border-[#10a6a3] text-[#117d74]'
                        : 'bg-white border-[#dae5e8] text-[#4f6872] hover:border-[#8cbacb]'
                    }`}
                  >
                    {selected ? (
                      <>
                        <Check className="w-3 h-3" /> Selected
                      </>
                    ) : (
                      <>
                        <Plus className="w-3 h-3" /> Add
                      </>
                    )}
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {compareError && (
        <ErrorBanner
          message={compareError.message}
          requestId={compareError.requestId}
        />
      )}

      {comparing && <TableSkeleton rows={6} cols={compareIds.length + 1} />}

      {!comparing && compareIds.length < 2 && (
        <EmptyState
          title="Add at least 2 facilities to compare"
          description="Select 2 to 5 facilities above (or from Find healthcare) to view the verified comparison matrix."
        />
      )}

      {!comparing && comparison && (
        <div className="space-y-4">
          <div className="bg-white border border-[#e1e9ec] rounded-[13px] overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full border-collapse min-w-[680px] text-left">
                <thead>
                  <tr className="bg-[#f9fbfc] border-b border-[#edf1f2]">
                    <th className="px-4 py-3 text-[10px] uppercase tracking-wider text-[#8b999d] w-48">
                      Verified Field
                    </th>
                    {comparison.facilities.map((f) => (
                      <th
                        key={f.hospital_id}
                        className="px-4 py-3 text-xs font-bold text-[#172b3a]"
                      >
                        <div>{f.hospital_name}</div>
                        <button
                          type="button"
                          onClick={() => toggleCompare(f.hospital_id)}
                          className="text-[10px] font-semibold text-rose-600 hover:underline mt-0.5 cursor-pointer"
                        >
                          Remove
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#edf1f2] text-xs">
                  <tr>
                    <th className="px-4 py-3 text-[11px] font-bold text-[#75858c] bg-[#f9fbfc]">
                      District / State
                    </th>
                    {comparison.facilities.map((f) => (
                      <td key={f.hospital_id} className="px-4 py-3">
                        {f.district}, {f.state}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <th className="px-4 py-3 text-[11px] font-bold text-[#75858c] bg-[#f9fbfc]">
                      Facility Type
                    </th>
                    {comparison.facilities.map((f) => (
                      <td key={f.hospital_id} className="px-4 py-3">
                        <Badge tone="blue">{f.hospital_type}</Badge>
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <th className="px-4 py-3 text-[11px] font-bold text-[#75858c] bg-[#f9fbfc]">
                      Empanelment
                    </th>
                    {comparison.facilities.map((f) => (
                      <td key={f.hospital_id} className="px-4 py-3">
                        <Badge tone="teal">{f.empanelment_type}</Badge>
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <th className="px-4 py-3 text-[11px] font-bold text-[#75858c] bg-[#f9fbfc]">
                      Application Status
                    </th>
                    {comparison.facilities.map((f) => (
                      <td key={f.hospital_id} className="px-4 py-3">
                        {f.application_status}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <th className="px-4 py-3 text-[11px] font-bold text-[#75858c] bg-[#f9fbfc]">
                      Specialty Codes
                    </th>
                    {comparison.facilities.map((f) => (
                      <td key={f.hospital_id} className="px-4 py-3">
                        <div className="flex flex-wrap gap-1">
                          {f.current_specialities.map((c) => (
                            <Badge key={c}>{c}</Badge>
                          ))}
                        </div>
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <th className="px-4 py-3 text-[11px] font-bold text-[#75858c] bg-[#f9fbfc]">
                      Unique Specialties
                    </th>
                    {comparison.facilities.map((f) => {
                      const uniq =
                        comparison.comparison_matrix
                          .unique_specialty_codes_by_hospital[f.hospital_id] ?? [];
                      return (
                        <td key={f.hospital_id} className="px-4 py-3">
                          {uniq.length ? (
                            <div className="flex flex-wrap gap-1">
                              {uniq.map((c) => (
                                <Badge key={c} tone="teal">
                                  {c}
                                </Badge>
                              ))}
                            </div>
                          ) : (
                            <span className="text-[#8b999d]">None</span>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-white border border-[#e1e9ec] rounded-[13px] p-4 text-xs">
              <h3 className="text-xs font-bold text-[#17332d] m-0 mb-2">
                Shared Specialty Codes
              </h3>
              {comparison.comparison_matrix.shared_specialty_codes.length ? (
                <div className="flex flex-wrap gap-1.5">
                  {comparison.comparison_matrix.shared_specialty_codes.map((c) => (
                    <Badge key={c} tone="teal">
                      {c}
                    </Badge>
                  ))}
                </div>
              ) : (
                <p className="text-[#75858c] m-0">
                  No shared specialty codes across all selected facilities.
                </p>
              )}
            </div>

            <div className="bg-[#f5f8fa] border border-[#e1e9ec] rounded-[13px] p-4 text-xs text-[#4f6872]">
              <h3 className="text-xs font-bold text-[#17332d] m-0 mb-2">
                Data Coverage Notices
              </h3>
              <ul className="m-0 pl-4 space-y-1">
                {comparison.data_coverage_notices.map((n, idx) => (
                  <li key={idx}>{n}</li>
                ))}
              </ul>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-white border border-[#e1e9ec] rounded-[13px] p-4 text-xs">
              <h3 className="text-xs font-bold text-[#17332d] m-0 mb-2">
                Unavailable Comparison Fields
              </h3>
              {comparison.unavailable_comparison_fields.length ? (
                <div className="flex flex-wrap gap-1.5">
                  {comparison.unavailable_comparison_fields.map((field) => (
                    <Badge key={field} tone="amber">
                      {field}
                    </Badge>
                  ))}
                </div>
              ) : (
                <p className="text-[#75858c] m-0">None reported.</p>
              )}
            </div>

            <div className="bg-white border border-[#e1e9ec] rounded-[13px] p-4 text-xs">
              <h3 className="text-xs font-bold text-[#17332d] m-0 mb-2">
                Verified Sources
              </h3>
              {comparison.sources.length ? (
                <ul className="m-0 pl-0 list-none space-y-2">
                  {comparison.sources.map((src) => (
                    <li
                      key={src.source_id}
                      className="flex items-start justify-between gap-2 border-b border-[#edf1f2] last:border-0 pb-2 last:pb-0"
                    >
                      <div>
                        <b className="text-[#172b3a] block">{src.source_name}</b>
                        <span className="text-[10px] font-mono text-[#75858c]">
                          {src.source_id} · {src.source_type}
                        </span>
                      </div>
                      <span className="text-[10px] text-[#75858c] shrink-0">
                        Effective: {formatDate(src.effective_date)}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-[#75858c] m-0">No source metadata listed.</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
