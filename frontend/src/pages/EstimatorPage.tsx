import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Calculator, Plus, Search, Trash2 } from 'lucide-react';
import { api, ApiError } from '../services/api';
import { useWorkspace } from '../context/WorkspaceContext';
import type {
  CostEstimateLineItem,
  CostEstimateResponse,
  DiagnosticPriceItem,
  EstimateItemType,
  MedicinePriceItem,
  ProcedurePriceItem,
  ProcedureRateBasis,
} from '../types/api';
import { formatDate, formatMoney } from '../utils/format';
import { PageHeader } from '../components/ui/PageHeader';
import { Badge } from '../components/ui/Badge';
import { EmptyState } from '../components/ui/EmptyState';
import { ErrorBanner } from '../components/ui/ErrorBanner';

type PickerTab = 'diagnostic' | 'procedure' | 'medicine';

export const EstimatorPage: React.FC = () => {
  const {
    cartItems,
    addToCart,
    updateCartQuantity,
    updateCartRateBasis,
    removeFromCart,
    clearCart,
  } = useWorkspace();

  const [tab, setTab] = useState<PickerTab>('diagnostic');
  const [query, setQuery] = useState('');
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<{
    message: string;
    requestId?: string | null;
  } | null>(null);
  const [diagnostics, setDiagnostics] = useState<DiagnosticPriceItem[]>([]);
  const [procedures, setProcedures] = useState<ProcedurePriceItem[]>([]);
  const [medicines, setMedicines] = useState<MedicinePriceItem[]>([]);
  const fetchSeqRef = useRef(0);

  const [estimate, setEstimate] = useState<CostEstimateResponse | null>(null);
  const [calculating, setCalculating] = useState(false);
  const [calcError, setCalcError] = useState<{
    message: string;
    requestId?: string | null;
  } | null>(null);

  const fetchCatalogue = useCallback(async () => {
    const seq = ++fetchSeqRef.current;
    setSearching(true);
    setSearchError(null);
    try {
      if (tab === 'diagnostic') {
        const res = await api.listDiagnosticPrices({
          q: query || undefined,
          page: 1,
          page_size: 12,
        });
        if (seq === fetchSeqRef.current) setDiagnostics(res.items);
      } else if (tab === 'procedure') {
        const res = await api.listProcedurePrices({
          q: query || undefined,
          include_deleted: false,
          page: 1,
          page_size: 12,
        });
        if (seq === fetchSeqRef.current) setProcedures(res.items);
      } else {
        const res = await api.listMedicines({
          q: query || undefined,
          page: 1,
          page_size: 12,
        });
        if (seq === fetchSeqRef.current) setMedicines(res.items);
      }
    } catch (err) {
      if (seq === fetchSeqRef.current) {
        setSearchError(
          err instanceof ApiError
            ? { message: err.message, requestId: err.requestId }
            : { message: 'Failed to load reference catalogue items.' },
        );
      }
    } finally {
      if (seq === fetchSeqRef.current) setSearching(false);
    }
  }, [tab, query]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void fetchCatalogue();
    }, 240);

    return () => window.clearTimeout(t);
  }, [fetchCatalogue]);

  const handleCalculate = async () => {
    if (cartItems.length === 0) return;
    setCalculating(true);
    setCalcError(null);
    try {
      const res = await api.createCostEstimate({
        items: cartItems.map((item) => ({
          item_type: item.item_type as EstimateItemType,
          item_id: item.item_id,
          quantity: item.quantity,
          ...(item.item_type === 'procedure'
            ? { procedure_rate_basis: item.procedure_rate_basis ?? 'both' }
            : {}),
        })),
      });
      setEstimate(res);
    } catch (err) {
      setCalcError(
        err instanceof ApiError
          ? { message: err.message, requestId: err.requestId }
          : { message: 'Failed to compute cost estimate.' },
      );
    } finally {
      setCalculating(false);
    }
  };

  return (
    <div className="animate-page-in space-y-6">
      <PageHeader
        eyebrow="REFERENCE CATALOGUES"
        title="Cost estimator"
        description="Build an itemized reference estimate via POST /api/v1/cost-estimates. Distinct pricing sources are kept separate."
      />

      <div className="grid grid-cols-1 xl:grid-cols-[1.1fr_0.9fr] gap-5 items-start">
        <section className="bg-white border border-[#e1e9ec] rounded-[13px] p-5 space-y-4">
          <div className="flex flex-wrap gap-2 border-b border-[#edf1f2] pb-3">
            {[
              { id: 'diagnostic' as PickerTab, label: 'Diagnostics' },
              { id: 'procedure' as PickerTab, label: 'CGHS Procedures' },
              { id: 'medicine' as PickerTab, label: 'PMBI Medicines' },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`px-3.5 py-2 rounded-lg text-xs font-bold transition cursor-pointer ${
                  tab === t.id
                    ? 'bg-[#eaf5f8] text-[#0c5f9f]'
                    : 'text-[#59717a] hover:bg-[#f5f8fa]'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[#75858c] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search catalogue items to add…"
              className="w-full border border-[#dae5e8] rounded-lg pl-8 pr-3 py-2 text-xs text-[#172b3a] bg-white"
            />
          </div>

          {searchError ? (
            <ErrorBanner
              title="Unable to search catalogue"
              message={searchError.message}
              requestId={searchError.requestId}
              onRetry={fetchCatalogue}
            />
          ) : searching ? (
            <p className="text-xs text-[#75858c]">Searching catalogue…</p>
          ) : (
            <div className="divide-y divide-[#edf1f2] max-h-[420px] overflow-y-auto pr-1">
              {tab === 'diagnostic' &&
                diagnostics.map((d) => (
                  <div
                    key={d.diagnostic_id}
                    className="py-3 flex items-center justify-between gap-3 text-xs"
                  >
                    <div className="min-w-0">
                      <b className="text-[#172b3a] block truncate">
                        {d.service_name}
                      </b>
                      <span className="text-[11px] text-[#75858c]">
                        {d.service_type} ·{' '}
                        {d.is_price_missing
                          ? 'Price not listed'
                          : formatMoney(d.price, d.currency ?? 'INR')}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() =>
                        addToCart({
                          item_type: 'diagnostic',
                          item_id: d.diagnostic_id,
                          label: d.service_name,
                          subtitle: `${d.service_type} · ${d.category}`,
                          quantity: 1,
                          procedure_rate_basis: null,
                        })
                      }
                      className="shrink-0 inline-flex items-center gap-1 rounded-lg border border-[#dae5e8] px-2.5 py-1.5 text-[11px] font-bold text-[#1673b9] hover:border-[#1673b9] cursor-pointer"
                    >
                      <Plus className="w-3 h-3" /> Add
                    </button>
                  </div>
                ))}

              {tab === 'procedure' &&
                procedures.map((p) => (
                  <div
                    key={p.procedure_id}
                    className="py-3 flex items-center justify-between gap-3 text-xs"
                  >
                    <div className="min-w-0">
                      <b className="text-[#172b3a] block truncate">
                        {p.procedure_name}
                      </b>
                      <span className="text-[11px] text-[#75858c]">
                        Non-NABH: {formatMoney(p.non_nabh_rate)} · NABH:{' '}
                        {formatMoney(p.nabh_rate)}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() =>
                        addToCart({
                          item_type: 'procedure',
                          item_id: p.procedure_id,
                          label: p.procedure_name,
                          subtitle: p.section,
                          quantity: 1,
                          procedure_rate_basis: 'both',
                        })
                      }
                      className="shrink-0 inline-flex items-center gap-1 rounded-lg border border-[#dae5e8] px-2.5 py-1.5 text-[11px] font-bold text-[#1673b9] hover:border-[#1673b9] cursor-pointer"
                    >
                      <Plus className="w-3 h-3" /> Add
                    </button>
                  </div>
                ))}

              {tab === 'medicine' &&
                medicines.map((m) => (
                  <div
                    key={m.drug_code}
                    className="py-3 flex items-center justify-between gap-3 text-xs"
                  >
                    <div className="min-w-0">
                      <b className="text-[#172b3a] block truncate">
                        {m.generic_name}
                      </b>
                      <span className="text-[11px] text-[#75858c]">
                        {m.unit_size} ·{' '}
                        {m.is_zero_mrp
                          ? 'MRP not published (₹0.00)'
                          : formatMoney(m.mrp, m.currency ?? 'INR')}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() =>
                        addToCart({
                          item_type: 'medicine',
                          item_id: m.drug_code,
                          label: m.generic_name,
                          subtitle: m.unit_size,
                          quantity: 1,
                          procedure_rate_basis: null,
                        })
                      }
                      className="shrink-0 inline-flex items-center gap-1 rounded-lg border border-[#dae5e8] px-2.5 py-1.5 text-[11px] font-bold text-[#1673b9] hover:border-[#1673b9] cursor-pointer"
                    >
                      <Plus className="w-3 h-3" /> Add
                    </button>
                  </div>
                ))}
            </div>
          )}
        </section>

        <section className="space-y-4">
          <div className="bg-white border border-[#e1e9ec] rounded-[13px] p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-[#17332d] m-0">
                Selected items ({cartItems.length}/50)
              </h2>
              {cartItems.length > 0 && (
                <button
                  type="button"
                  onClick={() => {
                    clearCart();
                    setEstimate(null);
                  }}
                  className="text-xs font-semibold text-rose-600 hover:underline cursor-pointer"
                >
                  Clear all
                </button>
              )}
            </div>

            {cartItems.length === 0 ? (
              <EmptyState
                title="No items in estimate"
                description="Add diagnostic tests, CGHS procedures, or PMBI medicines from the left panel."
              />
            ) : (
              <div className="divide-y divide-[#edf1f2]">
                {cartItems.map((item) => (
                  <div
                    key={item.key}
                    className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1.5">
                        <Badge tone="blue" className="uppercase text-[9px]">
                          {item.item_type}
                        </Badge>
                        <b className="text-[#172b3a] truncate">{item.label}</b>
                      </div>
                      <span className="text-[10px] text-[#75858c] block truncate mt-0.5">
                        {item.subtitle}
                      </span>
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                      {item.item_type === 'procedure' && (
                        <select
                          value={item.procedure_rate_basis ?? 'both'}
                          onChange={(e) =>
                            updateCartRateBasis(
                              item.key,
                              e.target.value as ProcedureRateBasis,
                            )
                          }
                          className="border border-[#dae5e8] rounded-md px-2 py-1 text-[11px] bg-white"
                        >
                          <option value="both">Both rates</option>
                          <option value="non_nabh">Non-NABH</option>
                          <option value="nabh">NABH</option>
                        </select>
                      )}
                      <input
                        type="number"
                        min={1}
                        max={1000}
                        value={item.quantity}
                        onChange={(e) =>
                          updateCartQuantity(item.key, Number(e.target.value) || 1)
                        }
                        className="w-16 border border-[#dae5e8] rounded-md px-2 py-1 text-xs text-center"
                      />
                      <button
                        type="button"
                        onClick={() => removeFromCart(item.key)}
                        aria-label={`Remove ${item.label}`}
                        className="text-rose-600 hover:text-rose-800 cursor-pointer p-1"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <button
              type="button"
              disabled={cartItems.length === 0 || calculating}
              onClick={handleCalculate}
              className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-[#1673b9] hover:bg-[#0c5f9f] disabled:opacity-45 text-white px-4 py-2.5 text-xs font-bold transition cursor-pointer"
            >
              <Calculator className="w-4 h-4" />
              {calculating ? 'Computing estimate…' : 'Calculate reference estimate'}
            </button>
          </div>

          {calcError && (
            <ErrorBanner
              message={calcError.message}
              requestId={calcError.requestId}
            />
          )}

          {estimate && (
            <div className="arogya-card-gradient rounded-[13px] p-5 text-white space-y-4">
              <div>
                <span className="text-[10px] font-extrabold tracking-[1.6px] text-[#9de6e1] uppercase">
                  SEPARATED REFERENCE SUBTOTALS
                </span>
                <p className="text-xs text-white/80 mt-1 m-0">
                  {estimate.patient_payable_unavailable_reason}
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <div className="bg-white/10 border border-white/20 rounded-lg p-3">
                  <span className="text-[10px] text-[#c2e2e5] block">
                    Diagnostics Reference
                  </span>
                  <strong className="text-lg">
                    {estimate.subtotals.diagnostics_reference_totals_by_currency &&
                    Object.keys(
                      estimate.subtotals.diagnostics_reference_totals_by_currency,
                    ).length > 1
                      ? Object.entries(
                          estimate.subtotals
                            .diagnostics_reference_totals_by_currency,
                        )
                          .map(([c, v]) => formatMoney(v, c))
                          .join(' · ')
                      : formatMoney(
                          estimate.subtotals.diagnostics_reference_total,
                          estimate.currency ?? 'INR',
                        )}
                  </strong>
                </div>
                <div className="bg-white/10 border border-white/20 rounded-lg p-3">
                  <span className="text-[10px] text-[#c2e2e5] block">
                    PMBI Medicines MRP
                  </span>
                  <strong className="text-lg">
                    {estimate.subtotals.medicines_mrp_reference_totals_by_currency &&
                    Object.keys(
                      estimate.subtotals.medicines_mrp_reference_totals_by_currency,
                    ).length > 1
                      ? Object.entries(
                          estimate.subtotals
                            .medicines_mrp_reference_totals_by_currency,
                        )
                          .map(([c, v]) => formatMoney(v, c))
                          .join(' · ')
                      : formatMoney(
                          estimate.subtotals.medicines_mrp_reference_total,
                          estimate.currency ?? 'INR',
                        )}
                  </strong>
                </div>
                <div className="bg-white/10 border border-white/20 rounded-lg p-3">
                  <span className="text-[10px] text-[#c2e2e5] block">
                    CGHS Non-NABH
                  </span>
                  <strong className="text-lg">
                    {estimate.subtotals
                      .procedures_non_nabh_reference_totals_by_currency &&
                    Object.keys(
                      estimate.subtotals
                        .procedures_non_nabh_reference_totals_by_currency,
                    ).length > 1
                      ? Object.entries(
                          estimate.subtotals
                            .procedures_non_nabh_reference_totals_by_currency,
                        )
                          .map(([c, v]) => formatMoney(v, c))
                          .join(' · ')
                      : formatMoney(
                          estimate.subtotals.procedures_non_nabh_reference_total,
                          estimate.currency ?? 'INR',
                        )}
                  </strong>
                </div>
                <div className="bg-white/10 border border-white/20 rounded-lg p-3">
                  <span className="text-[10px] text-[#c2e2e5] block">
                    CGHS NABH
                  </span>
                  <strong className="text-lg">
                    {estimate.subtotals
                      .procedures_nabh_reference_totals_by_currency &&
                    Object.keys(
                      estimate.subtotals
                        .procedures_nabh_reference_totals_by_currency,
                    ).length > 1
                      ? Object.entries(
                          estimate.subtotals
                            .procedures_nabh_reference_totals_by_currency,
                        )
                          .map(([c, v]) => formatMoney(v, c))
                          .join(' · ')
                      : formatMoney(
                          estimate.subtotals.procedures_nabh_reference_total,
                          estimate.currency ?? 'INR',
                        )}
                  </strong>
                </div>
              </div>

              {estimate.warnings.length > 0 && (
                <div className="bg-amber-500/20 border border-amber-300/40 rounded-lg p-3 text-[11px] text-amber-100 space-y-1">
                  {estimate.warnings.map((w, i) => (
                    <div key={i}>• {w}</div>
                  ))}
                </div>
              )}

              <p className="text-[11px] text-white/80 m-0 leading-relaxed border-t border-white/15 pt-3">
                {estimate.disclaimer}
              </p>
            </div>
          )}

          {estimate && estimate.items.length > 0 && (
            <div className="bg-white border border-[#e1e9ec] rounded-[13px] p-5 space-y-4">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-[#17332d] m-0">
                  Itemized Breakdown ({estimate.items.length})
                </h3>
                <Badge tone="blue">{estimate.currency_status}</Badge>
              </div>

              <div className="divide-y divide-[#edf1f2]">
                {estimate.items.map((line: CostEstimateLineItem) => {
                  const isAvailable = line.availability_status === 'available';
                  return (
                    <div
                      key={`${line.item_type}-${line.item_id}`}
                      className="py-3 space-y-1.5 text-xs"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <Badge tone="blue" className="uppercase text-[9px]">
                              {line.item_type}
                            </Badge>
                            <b className="text-[#172b3a]">{line.description}</b>
                          </div>
                          <div className="text-[11px] text-[#75858c] mt-0.5">
                            Qty: {line.quantity}
                            {line.unit_size ? ` · ${line.unit_size}` : ''} ·{' '}
                            {line.pricing_classification}
                          </div>
                        </div>

                        <div className="text-right shrink-0">
                          {line.item_type === 'procedure' ? (
                            <div className="space-y-0.5 text-[11px]">
                              {line.non_nabh_line_total !== null && (
                                <div className="font-bold text-[#172b3a]">
                                  Non-NABH:{' '}
                                  {formatMoney(
                                    line.non_nabh_line_total,
                                    line.currency ?? 'INR',
                                  )}
                                </div>
                              )}
                              {line.nabh_line_total !== null && (
                                <div className="font-bold text-[#172b3a]">
                                  NABH:{' '}
                                  {formatMoney(
                                    line.nabh_line_total,
                                    line.currency ?? 'INR',
                                  )}
                                </div>
                              )}
                              {line.non_nabh_line_total === null &&
                                line.nabh_line_total === null && (
                                  <Badge tone="amber">Rate unavailable</Badge>
                                )}
                            </div>
                          ) : line.line_total !== null && isAvailable ? (
                            <strong className="text-[#17332d]">
                              {formatMoney(
                                line.line_total,
                                line.currency ?? 'INR',
                              )}
                            </strong>
                          ) : (
                            <Badge tone="amber">Price unavailable</Badge>
                          )}
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge tone={isAvailable ? 'teal' : 'amber'}>
                          {line.availability_status}
                        </Badge>
                        <Badge>
                          Scope:{' '}
                          {line.pricing_scope ?? line.pricing_scope_status}
                        </Badge>
                        <Badge>{line.source_id}</Badge>
                      </div>

                      {line.warnings.length > 0 && (
                        <div className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5">
                          {line.warnings.join(' · ')}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>

              {estimate.sources.length > 0 && (
                <div className="pt-3 border-t border-[#edf1f2]">
                  <h4 className="text-xs font-bold text-[#17332d] m-0 mb-2">
                    Verified Sources
                  </h4>
                  <ul className="m-0 pl-0 list-none space-y-1.5 text-[11px] text-[#4f6872]">
                    {estimate.sources.map((src) => (
                      <li
                        key={src.source_id}
                        className="flex flex-wrap items-center justify-between gap-2"
                      >
                        <span>
                          <b className="text-[#172b3a]">{src.source_name}</b> (
                          <span className="font-mono">{src.source_id}</span>)
                        </span>
                        <span className="text-[#75858c]">
                          Effective: {formatDate(src.effective_date)}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
