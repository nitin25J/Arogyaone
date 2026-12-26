import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowLeftRight,
  ArrowRight,
  Building2,
  Database,
  IndianRupee,
  MapPin,
  Pill,
  Sparkles,
  Stethoscope,
  Syringe,
  Wallet,
} from 'lucide-react';
import { useWorkspace } from '../context/WorkspaceContext';
import { formatCount, formatDate } from '../utils/format';
import { api, ApiError } from '../services/api';
import type { SourceItem } from '../types/api';
import { Badge } from '../components/ui/Badge';
import { ErrorBanner } from '../components/ui/ErrorBanner';
import { Modal } from '../components/ui/Modal';

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    metadata,
    metadataLoading,
    metadataError,
    refreshMetadata,
    preferences,
    preferencesLoading,
  } = useWorkspace();

  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [sources, setSources] = useState<SourceItem[]>([]);
  const [sourcesLoading, setSourcesLoading] = useState(false);
  const [sourcesError, setSourcesError] = useState<string | null>(null);

  const openSourcesModal = async () => {
    setSourcesOpen(true);
    if (sources.length > 0) return;
    setSourcesLoading(true);
    setSourcesError(null);
    try {
      const res = await api.getSources();
      setSources(res.items);
    } catch (err) {
      setSourcesError(
        err instanceof ApiError ? err.message : 'Failed to load sources.',
      );
    } finally {
      setSourcesLoading(false);
    }
  };

  const counts = metadata?.counts;
  const coverage = metadata?.coverage;
  const stateLabel = coverage?.hospital_states?.length
    ? coverage.hospital_states.join(', ')
    : null;

  const statCards = [
    {
      label: 'Hospitals',
      value: counts ? formatCount(counts.hospitals) : '—',
      note: coverage
        ? `${coverage.hospital_districts_count} districts · ${coverage.facilities_with_coordinates} with coords`
        : 'Empaneled facility records',
      icon: Building2,
    },
    {
      label: 'Doctors',
      value: counts ? formatCount(counts.professionals) : '—',
      note: 'ABDM practitioner registry (unlinked)',
      icon: Stethoscope,
    },
    {
      label: 'Diagnostic references',
      value: counts ? formatCount(counts.diagnostic_prices) : '—',
      note: 'Standard reference diagnostic rates',
      icon: Activity,
    },
    {
      label: 'CGHS procedures',
      value: counts ? formatCount(counts.procedure_prices) : '—',
      note: counts
        ? `${formatCount(counts.active_procedure_prices)} active · ${formatCount(
            counts.procedure_prices - counts.active_procedure_prices,
          )} deleted/cross-ref`
        : 'CGHS Bhopal reference rates',
      icon: Syringe,
    },
    {
      label: 'PMBI medicines',
      value: counts ? formatCount(counts.medicine_prices) : '—',
      note: counts
        ? `${formatCount(counts.zero_mrp_medicines)} entries with unpublished ₹0.00 MRP`
        : 'PMBI generic reference MRPs',
      icon: Pill,
    },
  ];

  const quickActions = [
    {
      to: '/find',
      title: 'Find healthcare',
      desc: 'Explore hospitals, doctors and reference catalogues.',
      icon: Building2,
    },
    {
      to: '/compare',
      title: 'Compare providers',
      desc: 'Compare 2 to 5 source-backed facility records side by side.',
      icon: ArrowLeftRight,
    },
    {
      to: '/estimator',
      title: 'Cost estimator',
      desc: 'Calculate separated CGHS, diagnostic and PMBI reference totals.',
      icon: IndianRupee,
    },
    {
      to: '/budget',
      title: 'Budget planner',
      desc: 'Build a personal expense plan saved to your workspace.',
      icon: Wallet,
    },
  ];

  return (
    <div className="space-y-7 animate-page-in">
      {metadataError && (
        <ErrorBanner
          title="Backend connection unavailable"
          message={metadataError}
          onRetry={refreshMetadata}
        />
      )}

      <section className="arogya-hero-bg rounded-2xl p-6 sm:p-8 text-white grid grid-cols-1 lg:grid-cols-[1.35fr_0.65fr] gap-6 relative overflow-hidden shadow-[0_12px_38px_rgba(20,55,72,0.12)]">
        <div className="relative z-10">
          <span className="text-[10px] font-extrabold tracking-[1.8px] text-[#9de6e1] uppercase">
            A CLEARER WAY TO EXPLORE CARE
          </span>
          <h1 className="text-3xl sm:text-[40px] font-bold tracking-[-1.4px] leading-[1.12] mt-2 mb-3 text-white">
            Care choices,
            <br />
            <em className="not-italic text-[#6ee7de]">made clearer.</em>
          </h1>
          <p className="text-xs sm:text-sm text-white/85 max-w-xl leading-relaxed m-0">
            Explore verified source records, understand reference prices and
            organise your next healthcare steps — without confusing estimates for
            confirmed hospital quotations.
          </p>
          <div className="flex flex-wrap items-center gap-3 mt-6">
            <button
              type="button"
              onClick={() => navigate('/find')}
              className="inline-flex items-center gap-2 rounded-lg bg-[#1673b9] hover:bg-[#0c5f9f] text-white px-4 py-2.5 text-xs font-bold transition cursor-pointer border border-white/15"
            >
              Explore healthcare <ArrowRight className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => navigate('/estimator')}
              className="inline-flex items-center gap-2 rounded-lg bg-white/12 hover:bg-white/20 text-white px-4 py-2.5 text-xs font-bold transition cursor-pointer border border-white/25"
            >
              Open cost estimator <IndianRupee className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        <div className="hidden lg:flex flex-col justify-end items-end relative z-10">
          <div className="bg-white/12 border border-white/20 backdrop-blur-sm rounded-xl p-4 w-full max-w-[260px]">
            <span className="text-[10px] font-bold tracking-wider uppercase text-[#b5ece8]">
              {stateLabel ? `${stateLabel} catalogue` : 'Facility catalogue'}
            </span>
            <strong className="block text-2xl font-extrabold text-white mt-1">
              {metadataLoading
                ? 'Loading…'
                : counts
                  ? `${formatCount(counts.hospitals)} facilities`
                  : 'Live API'}
            </strong>
            <span className="text-[11px] text-white/80 block mt-1">
              {counts
                ? `${formatCount(counts.sources)} verified dataset sources`
                : 'Connect backend to view live counts'}
            </span>
          </div>
        </div>
      </section>

      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <article
              key={card.label}
              className="bg-white border border-[#e1e9ec] rounded-[13px] p-4 shadow-[0_4px_18px_rgba(25,59,73,0.03)] hover:border-[#b7d6e2] transition"
            >
              <div className="flex items-center justify-between mb-3">
                <span className="w-8 h-8 rounded-lg bg-[#eaf5f8] text-[#1673b9] flex items-center justify-center">
                  <Icon className="w-4 h-4" />
                </span>
                <span className="text-[9px] font-extrabold tracking-[1.5px] text-[#1673b9]">
                  CATALOGUE
                </span>
              </div>
              <strong className="block text-2xl font-extrabold tracking-tight text-[#17332d]">
                {metadataLoading ? (
                  <span className="inline-block h-7 w-16 bg-[#eaf1f4] rounded animate-pulse" />
                ) : (
                  card.value
                )}
              </strong>
              <span className="block text-xs font-bold text-[#172b3a] mt-0.5">
                {card.label}
              </span>
              <small className="block text-[10px] text-[#75858c] mt-1 leading-snug">
                {card.note}
              </small>
            </article>
          );
        })}
      </section>

      <section>
        <div className="mb-3">
          <h2 className="text-lg font-bold text-[#17332d] m-0">
            What would you like to explore?
          </h2>
          <p className="text-xs text-[#75858c] m-0">
            Jump into one of Arogyaone’s healthcare information tools.
          </p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
          {quickActions.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.to}
                type="button"
                onClick={() => navigate(item.to)}
                className="text-left bg-white border border-[#e1e9ec] rounded-[13px] p-5 hover:border-[#10a6a3] hover:shadow-[0_10px_28px_rgba(20,55,72,0.07)] transition cursor-pointer group"
              >
                <span className="w-9 h-9 rounded-[10px] bg-[#eaf5f8] text-[#1673b9] group-hover:bg-[#1673b9] group-hover:text-white flex items-center justify-center transition mb-3">
                  <Icon className="w-4 h-4" />
                </span>
                <h3 className="text-sm font-bold text-[#172b3a] m-0">
                  {item.title}
                </h3>
                <p className="text-xs text-[#75858c] mt-1 m-0 leading-relaxed">
                  {item.desc}
                </p>
              </button>
            );
          })}
        </div>
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-[1.2fr_0.8fr] gap-4">
        <article className="bg-white border border-[#e1e9ec] rounded-[13px] p-6">
          <div className="flex items-start justify-between gap-4 mb-4">
            <div>
              <h2 className="text-base font-bold text-[#17332d] m-0">
                Your care starting point
              </h2>
              <p className="text-xs text-[#75858c] m-0 mt-0.5">
                {preferencesLoading
                  ? 'Loading your anonymous workspace preferences…'
                  : 'Persisted in your anonymous workspace.'}
              </p>
            </div>
            <button
              type="button"
              onClick={() => navigate('/profile')}
              className="text-xs font-bold text-[#1673b9] hover:underline cursor-pointer shrink-0"
            >
              Edit preferences →
            </button>
          </div>
          <div className="divide-y divide-[#edf1f2]">
            <div className="py-3 flex items-start gap-3">
              <span className="w-8 h-8 rounded-lg bg-[#f3f8f9] text-[#10a6a3] flex items-center justify-center shrink-0">
                <MapPin className="w-4 h-4" />
              </span>
              <div>
                <b className="block text-xs text-[#172b3a]">
                  Looking around ·{' '}
                  {preferences?.district ?? 'Not set yet'}
                  {preferences?.state || stateLabel
                    ? `, ${preferences?.state ?? stateLabel}`
                    : ''}
                </b>
                <small className="text-[11px] text-[#75858c]">
                  District-level discovery; exact facility coordinates are
                  unavailable.
                </small>
              </div>
            </div>
            <div className="py-3 flex items-start gap-3">
              <span className="w-8 h-8 rounded-lg bg-[#f3f8f9] text-[#1673b9] flex items-center justify-center shrink-0">
                <IndianRupee className="w-4 h-4" />
              </span>
              <div>
                <b className="block text-xs text-[#172b3a]">
                  Planning budget ·{' '}
                  {preferences?.budget_preference_label ?? 'Not set yet'}
                </b>
                <small className="text-[11px] text-[#75858c]">
                  {preferences?.budget_applies_to
                    ? `${preferences.budget_applies_to} · `
                    : ''}
                  A personal preference, not a guaranteed bill.
                </small>
              </div>
            </div>
            <div className="py-3 flex items-start gap-3">
              <span className="w-8 h-8 rounded-lg bg-[#f3f8f9] text-[#117d74] flex items-center justify-center shrink-0">
                <Sparkles className="w-4 h-4" />
              </span>
              <div>
                <b className="block text-xs text-[#172b3a]">
                  Priorities ·{' '}
                  {preferences?.priorities?.length
                    ? preferences.priorities.join(' · ')
                    : 'Not set yet'}
                </b>
                <small className="text-[11px] text-[#75858c]">
                  You can update these workspace preferences at any time.
                </small>
              </div>
            </div>
          </div>
        </article>

        <aside className="bg-white border border-[#e1e9ec] rounded-[13px] p-6 flex flex-col justify-between gap-4">
          <div>
            <span className="text-[10px] font-extrabold tracking-[1.6px] text-[#1673b9] uppercase">
              DATA TRANSPARENCY
            </span>
            <h2 className="text-lg font-bold text-[#17332d] mt-1.5 mb-2">
              Know what each price means.
            </h2>
            <p className="text-xs text-[#75858c] leading-relaxed m-0">
              CGHS procedure rates are government reference rates. PMBI values
              are national medicine MRPs. Diagnostic values are source reference
              rates. None should be presented as a particular hospital’s
              quotation.
            </p>
          </div>

          <div className="bg-[#f5f8fa] border border-[#e1e9ec] rounded-xl p-3.5 text-[11px] text-[#4f6872]">
            <b className="text-[#172b3a]">Location limitation:</b> the facility
            dataset provides district and state, but not verified street
            addresses or latitude / longitude.
          </div>

          <button
            type="button"
            onClick={openSourcesModal}
            className="inline-flex items-center justify-center gap-2 rounded-lg border border-[#dae5e8] bg-white hover:border-[#8cbacb] hover:text-[#1673b9] px-3.5 py-2 text-xs font-bold text-[#4f6872] transition cursor-pointer"
          >
            <Database className="w-3.5 h-3.5" />
            Inspect verified data sources
          </button>
        </aside>
      </section>

      <Modal
        open={sourcesOpen}
        onClose={() => setSourcesOpen(false)}
        title="Verified Dataset Sources"
        subtitle="Live provenance registry from GET /api/v1/sources"
      >
        {sourcesLoading ? (
          <p className="text-xs text-[#75858c]">Loading source provenance…</p>
        ) : sourcesError ? (
          <ErrorBanner message={sourcesError} onRetry={openSourcesModal} />
        ) : (
          <div className="space-y-3">
            {sources.map((src) => (
              <div
                key={src.source_id}
                className="border border-[#e1e9ec] rounded-xl p-4 bg-[#f9fbfc]"
              >
                <div className="flex items-start justify-between gap-2 flex-wrap">
                  <div>
                    <h3 className="text-xs font-bold text-[#172b3a] m-0">
                      {src.source_name}
                    </h3>
                    <span className="text-[10px] font-mono text-[#75858c]">
                      {src.source_id} · {src.source_type}
                    </span>
                  </div>
                  <Badge tone="teal">
                    {formatCount(src.record_count)} records
                  </Badge>
                </div>
                <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-[#4f6872]">
                  <span>Effective: {formatDate(src.effective_date)}</span>
                  <span>Collected: {formatDate(src.collection_date)}</span>
                  {src.pricing_scope && <span>Scope: {src.pricing_scope}</span>}
                </div>
              </div>
            ))}
          </div>
        )}
      </Modal>
    </div>
  );
};
