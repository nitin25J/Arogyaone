import React, { useState } from 'react';
import {
  ChevronDown,
  ChevronRight,
  FileSearch,
  Info,
  ShieldCheck,
} from 'lucide-react';
import { Badge } from '../ui/Badge';
import type {
  ClinicalEvaluatedObservation,
  ReportExtractionResponse,
} from '../../types/api';

interface ReportResultsViewProps {
  result: ReportExtractionResponse;
  fileName: string;
}

type StatusTone = 'neutral' | 'blue' | 'teal' | 'amber' | 'red';

function getDiagnosticTone(severity: 'info' | 'warning' | 'error'): StatusTone {
  if (severity === 'error') return 'red';
  if (severity === 'warning') return 'amber';
  return 'blue';
}

function formatDisplayUnit(unit: string | null | undefined): string {
  if (!unit) return '—';
  return unit
    .replace(/\/uL\b/gi, '/µL')
    .replace(/mL\/min\/1\.73m2/gi, 'mL/min/1.73m²');
}

const ObservationDetailRow: React.FC<{ item: ClinicalEvaluatedObservation }> = ({
  item,
}) => {
  const [expanded, setExpanded] = useState(false);

  return (
    <>
      <tr
        onClick={() => setExpanded((prev) => !prev)}
        className="border-b border-[#e1e9ec] hover:bg-[#f8fbfc] transition cursor-pointer"
      >
        <td className="px-3 py-3 text-xs font-semibold text-[#172b3a]">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                setExpanded((prev) => !prev);
              }}
              aria-expanded={expanded}
              aria-label={`Toggle details for ${item.canonical_biomarker ?? item.original_label}`}
              className="shrink-0 p-1 rounded border border-[#d5e2e6] bg-white hover:bg-[#e8f0f2] text-[#17332d] cursor-pointer"
            >
              {expanded ? (
                <ChevronDown className="w-4 h-4" />
              ) : (
                <ChevronRight className="w-4 h-4" />
              )}
            </button>
            <div>
              <div>{item.canonical_biomarker ?? item.original_label}</div>
              {item.canonical_biomarker &&
                item.canonical_biomarker.toLowerCase() !==
                  item.original_label.toLowerCase() && (
                  <div className="text-[10px] text-[#75858c] font-normal">
                    Report label: {item.original_label}
                  </div>
                )}
            </div>
          </div>
        </td>
        <td className="px-3 py-3 text-xs text-[#172b3a] font-mono">
          {item.original_value}
        </td>
        <td className="px-3 py-3 text-xs text-[#4f6872]">
          {formatDisplayUnit(item.original_unit)}
        </td>
        <td className="px-3 py-3 text-xs text-[#4f6872]">
          {item.original_reference_range ?? '—'}
        </td>
        <td className="px-3 py-3 text-xs text-[#172b3a] font-mono">
          {item.normalized_value !== null ? item.normalized_value : '—'}
        </td>
        <td className="px-3 py-3 text-xs text-[#4f6872]">
          {formatDisplayUnit(item.normalized_unit)}
        </td>
        <td className="px-3 py-3 text-xs text-[#4f6872]">
          {item.medipulse_reference_range ? (
            item.medipulse_reference_range
          ) : item.report_range_comparison ? (
            <Badge
              tone={
                item.report_range_comparison.comparison_status ===
                'WITHIN_REPORTED_RANGE'
                  ? 'blue'
                  : item.report_range_comparison.comparison_status ===
                      'BELOW_REPORTED_RANGE' ||
                    item.report_range_comparison.comparison_status ===
                      'ABOVE_REPORTED_RANGE'
                    ? 'amber'
                    : 'neutral'
              }
            >
              {item.report_range_comparison.comparison_status.replace(/_/g, ' ')}
            </Badge>
          ) : (
            '—'
          )}
        </td>
        <td className="px-3 py-3 text-xs text-[#4f6872] font-mono">
          {Math.round(item.ocr_confidence * 100)}%
        </td>
      </tr>

      {expanded && (
        <tr className="bg-[#f8fbfc] border-b border-[#e1e9ec]">
          <td colSpan={8} className="px-4 py-3 text-xs text-[#4f6872]">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="space-y-1">
                <div className="text-[11px] font-bold text-[#17332d]">
                  Clinical Explanation
                </div>
                <p className="m-0 leading-relaxed">
                  {item.clinical_explanation ??
                    'No clinical explanation returned for this observation.'}
                </p>
                {item.report_range_comparison && (
                  <div className="pt-2 space-y-1">
                    <div className="text-[11px] font-bold text-[#17332d]">
                      Report-Specific Range Comparison
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge
                        tone={
                          item.report_range_comparison.comparison_status ===
                          'WITHIN_REPORTED_RANGE'
                            ? 'blue'
                            : item.report_range_comparison.comparison_status ===
                                'BELOW_REPORTED_RANGE' ||
                              item.report_range_comparison.comparison_status ===
                                'ABOVE_REPORTED_RANGE'
                              ? 'amber'
                              : 'neutral'
                        }
                      >
                        {item.report_range_comparison.comparison_status.replace(
                          /_/g,
                          ' ',
                        )}
                      </Badge>
                    </div>
                    <div className="text-[10px] text-[#75858c]">
                      {item.report_range_comparison.provenance}
                    </div>
                  </div>
                )}
                {item.warnings.length > 0 && (
                  <ul className="m-0 pl-4 text-amber-800 space-y-0.5 pt-1">
                    {item.warnings.map((w, idx) => (
                      <li key={idx}>{w}</li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="space-y-1">
                <div className="text-[11px] font-bold text-[#17332d]">
                  Unit Conversion Audit
                </div>
                {item.conversion_audit ? (
                  <dl className="m-0 space-y-0.5 text-[11px]">
                    <div>
                      <span className="font-semibold">Original:</span>{' '}
                      {item.conversion_audit.original_value}{' '}
                      {item.conversion_audit.original_unit}
                    </div>
                    <div>
                      <span className="font-semibold">Converted:</span>{' '}
                      {item.conversion_audit.converted_value}{' '}
                      {item.conversion_audit.standard_unit}
                    </div>
                    <div>
                      <span className="font-semibold">Handler:</span>{' '}
                      {item.conversion_audit.handler_executed ??
                        item.conversion_audit.conversion_type}
                    </div>
                    <div>
                      <span className="font-semibold">Formula:</span>{' '}
                      {item.conversion_audit.formula_used}
                    </div>
                  </dl>
                ) : (
                  <p className="m-0 text-[11px] text-[#75858c]">
                    No unit conversion applied.
                  </p>
                )}
              </div>

              <div className="space-y-1">
                <div className="text-[11px] font-bold text-[#17332d]">
                  Extraction Provenance
                </div>
                <dl className="m-0 space-y-0.5 text-[11px]">
                  <div>
                    <span className="font-semibold">Page:</span> {item.page_number}
                  </div>
                  <div>
                    <span className="font-semibold">Method:</span>{' '}
                    {item.extraction_method}
                  </div>
                  <div>
                    <span className="font-semibold">OCR Confidence:</span>{' '}
                    {Math.round(item.ocr_confidence * 100)}%
                  </div>
                  <div>
                    <span className="font-semibold">Original Label:</span>{' '}
                    {item.original_label}
                  </div>
                  <div className="font-mono break-all text-[10px] text-[#5e747d] pt-0.5">
                    {item.source_line}
                  </div>
                </dl>
              </div>
            </div>

            {item.mapping && (
              <div className="mt-3 pt-3 border-t border-[#e1e9ec] space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[11px] font-bold text-[#17332d]">
                    Terminology Mapping Provenance (Technical)
                  </span>
                  <Badge
                    tone={
                      item.mapping.external_terminology_verified
                        ? 'teal'
                        : item.mapping.mapping_source === 'ML_CANDIDATE'
                          ? 'amber'
                          : 'neutral'
                    }
                  >
                    {item.mapping.mapping_source === 'DATASET_MAPPING_CANDIDATE'
                      ? 'Dataset-Derived Candidate (Unverified)'
                      : item.mapping.mapping_source === 'ML_CANDIDATE'
                        ? 'ML-Generated Candidate (Unverified)'
                        : item.mapping.mapping_source === 'EXTERNALLY_VERIFIED_MAPPING'
                          ? 'Externally Verified Mapping'
                          : 'Unresolved Mapping'}
                  </Badge>
                  <Badge tone="neutral">{item.mapping.mapping_status}</Badge>
                  {item.mapping.ml_status && (
                    <Badge tone="amber">ML: {item.mapping.ml_status}</Badge>
                  )}
                </div>

                <div className="text-[11px] text-[#4f6872] space-y-0.5">
                  {item.mapping.normalized_label && (
                    <div>
                      <span className="font-semibold">Normalized Label:</span>{' '}
                      {item.mapping.normalized_label}
                    </div>
                  )}
                  {item.mapping.candidate_loinc && (
                    <div>
                      <span className="font-semibold">
                        Candidate LOINC (requires external verification):
                      </span>{' '}
                      <span className="font-mono">{item.mapping.candidate_loinc}</span>
                    </div>
                  )}
                  {item.mapping.ml_candidates.length > 0 && (
                    <div className="pt-1">
                      <div className="font-semibold text-amber-900">
                        Ranked ML Candidates (uncalibrated ranking scores, not probabilities):
                      </div>
                      <ul className="m-0 pl-4 space-y-0.5">
                        {item.mapping.ml_candidates.map((cand) => (
                          <li key={`${cand.candidate_loinc}-${cand.rank}`}>
                            #{cand.rank}{' '}
                            <span className="font-mono">{cand.candidate_loinc}</span>{' '}
                            — raw score {cand.score.toFixed(4)} ({cand.calibration_status}, requires external verification)
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            )}
          </td>
        </tr>
      )}
    </>
  );
};

export const ReportResultsView: React.FC<ReportResultsViewProps> = ({
  result,
  fileName,
}) => {
  const summary = result.clinical_summary;
  const normalizedValidCount = result.clinical_evaluations.filter(
    (item) => item.normalization_status === 'VALID',
  ).length;
  const rangeComparedCount = result.clinical_evaluations.filter((item) => {
    const st = item.report_range_comparison?.comparison_status;
    return (
      st === 'WITHIN_REPORTED_RANGE' ||
      st === 'BELOW_REPORTED_RANGE' ||
      st === 'ABOVE_REPORTED_RANGE'
    );
  }).length;
  const rangeUnavailableCount =
    result.clinical_evaluations.length - rangeComparedCount;

  return (
    <div className="space-y-5">
      {/* Summary Card */}
      <section className="bg-white border border-[#e1e9ec] rounded-[13px] p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-bold text-[#17332d] m-0">
              Extraction & Reference Evaluation Summary
            </h2>
            <p className="text-xs text-[#75858c] mt-0.5 m-0">
              File: <span className="font-semibold text-[#172b3a]">{fileName}</span>{' '}
              · Format: {result.detected_format.toUpperCase()}
              {result.report_dates.length > 0 &&
                ` · Dates: ${result.report_dates.join(', ')}`}
            </p>
          </div>
          <Badge
            tone={
              result.status === 'EXTRACTION_SUCCESS'
                ? 'teal'
                : result.status === 'EMPTY_DOCUMENT'
                  ? 'red'
                  : 'amber'
            }
          >
            {result.status}
          </Badge>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
          <div className="bg-[#f8fbfc] border border-[#e1e9ec] rounded-xl p-3">
            <div className="text-[10px] font-bold uppercase text-[#75858c]">
              Pages
            </div>
            <div className="text-lg font-extrabold text-[#172b3a] mt-0.5">
              {result.page_count}
            </div>
          </div>
          <div className="bg-[#f8fbfc] border border-[#e1e9ec] rounded-xl p-3">
            <div className="text-[10px] font-bold uppercase text-[#75858c]">
              Extracted
            </div>
            <div className="text-lg font-extrabold text-[#172b3a] mt-0.5">
              {result.observations.length}
            </div>
          </div>
          <div className="bg-[#f8fbfc] border border-[#e1e9ec] rounded-xl p-3">
            <div className="text-[10px] font-bold uppercase text-[#75858c]">
              Normalized
            </div>
            <div className="text-lg font-extrabold text-[#172b3a] mt-0.5">
              {normalizedValidCount}
            </div>
          </div>
          <div className="bg-[#f8fbfc] border border-[#e1e9ec] rounded-xl p-3">
            <div className="text-[10px] font-bold uppercase text-[#75858c]">
              Range Compared
            </div>
            <div className="text-lg font-extrabold text-[#1673b9] mt-0.5">
              {rangeComparedCount}
            </div>
          </div>
          <div className="bg-[#f8fbfc] border border-[#e1e9ec] rounded-xl p-3">
            <div className="text-[10px] font-bold uppercase text-[#75858c]">
              Range Unavail.
            </div>
            <div className="text-lg font-extrabold text-[#4f6872] mt-0.5">
              {rangeUnavailableCount}
            </div>
          </div>
        </div>

        <div className="bg-[#f5f8fa] border border-[#e1e9ec] rounded-xl p-3 flex items-start gap-2.5 text-xs text-[#4f6872]">
          <ShieldCheck className="w-4 h-4 text-[#1673b9] shrink-0 mt-0.5" />
          <span>
            {summary?.safety_notice ??
              'Reference-based informational evaluation only. Not a medical diagnosis, prescription, or substitute for qualified clinical review.'}
          </span>
        </div>
      </section>

      {/* Diagnostics */}
      {result.diagnostics.length > 0 && (
        <section className="bg-white border border-[#e1e9ec] rounded-[13px] p-5 space-y-2.5">
          <h3 className="text-xs font-bold uppercase tracking-wide text-[#4f6872] m-0 flex items-center gap-1.5">
            <Info className="w-3.5 h-3.5 text-[#1673b9]" />
            Processing Diagnostics
          </h3>
          <div className="space-y-2">
            {result.diagnostics.map((diag, idx) => (
              <div
                key={`${diag.code}-${idx}`}
                className="flex flex-wrap items-center justify-between gap-2 text-xs bg-[#f8fbfc] border border-[#e1e9ec] rounded-lg px-3 py-2"
              >
                <div className="flex items-center gap-2">
                  <Badge tone={getDiagnosticTone(diag.severity)}>
                    {diag.code}
                  </Badge>
                  <span className="text-[#172b3a]">{diag.message}</span>
                </div>
                {diag.pages.length > 0 && (
                  <span className="text-[11px] text-[#75858c]">
                    Pages: {diag.pages.join(', ')}
                  </span>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Biomarker Results Table */}
      <section className="bg-white border border-[#e1e9ec] rounded-[13px] p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-[#17332d] m-0 flex items-center gap-2">
            <FileSearch className="w-4 h-4 text-[#1673b9]" />
            Biomarker Results ({result.clinical_evaluations.length})
          </h3>
          <span className="text-[11px] text-[#75858c]">
            Click any row arrow to view clinical explanation, unit conversion audit, and OCR provenance.
          </span>
        </div>

        {result.clinical_evaluations.length === 0 ? (
          <p className="text-xs text-[#75858c] m-0 py-4 text-center">
            No biomarker observations were extracted from this document.
          </p>
        ) : (
          <div className="overflow-x-auto border border-[#e1e9ec] rounded-xl">
            <table className="w-full text-left border-collapse min-w-[820px]">
              <thead>
                <tr className="bg-[#f5f8fa] border-b border-[#e1e9ec] text-[11px] font-bold text-[#4f6872]">
                  <th className="px-3 py-2.5">Biomarker</th>
                  <th className="px-3 py-2.5">Original Value</th>
                  <th className="px-3 py-2.5">Original Unit</th>
                  <th className="px-3 py-2.5">Original Lab Range</th>
                  <th className="px-3 py-2.5">Normalized Value</th>
                  <th className="px-3 py-2.5">Normalized Unit</th>
                  <th className="px-3 py-2.5">Report Range Comparison</th>
                  <th className="px-3 py-2.5">OCR Conf.</th>
                </tr>
              </thead>
              <tbody>
                {result.clinical_evaluations.map((item, idx) => (
                  <ObservationDetailRow
                    key={`${item.original_label}-${item.page_number}-${idx}`}
                    item={item}
                  />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
