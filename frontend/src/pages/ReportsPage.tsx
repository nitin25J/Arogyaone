import React, { useEffect, useRef, useState } from 'react';
import {
  FileText,
  FileUp,
  Loader2,
  ShieldCheck,
  SlidersHorizontal,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { PageHeader } from '../components/ui/PageHeader';
import { Badge } from '../components/ui/Badge';
import { ErrorBanner } from '../components/ui/ErrorBanner';
import { ReportResultsView } from '../components/reports/ReportResultsView';
import { api, ApiError } from '../services/api';
import type { ReportExtractionResponse } from '../types/api';

const MAX_FILE_BYTES = 10 * 1024 * 1024; // 10 MB
const ALLOWED_EXTENSIONS = new Set(['.pdf', '.jpg', '.jpeg', '.png']);

function getFileExtension(name: string): string {
  const dotIdx = name.lastIndexOf('.');
  return dotIdx >= 0 ? name.slice(dotIdx).toLowerCase() : '';
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export const ReportsPage: React.FC = () => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [clientError, setClientError] = useState<string | null>(null);

  // Optional patient context (never prepopulated or inferred)
  const [showContext, setShowContext] = useState(false);
  const [ageYears, setAgeYears] = useState('');
  const [biologicalSex, setBiologicalSex] = useState<'' | 'male' | 'female'>('');
  const [isPregnant, setIsPregnant] = useState<'' | 'true' | 'false'>('');
  const [gestationalTrimester, setGestationalTrimester] = useState<'' | '1' | '2' | '3'>('');
  const [gestationalAgeWeeks, setGestationalAgeWeeks] = useState('');
  const [fastingConfirmed, setFastingConfirmed] = useState<'' | 'true' | 'false'>('');
  const [analyticalMethod, setAnalyticalMethod] = useState('');
  const [institutionalContext, setInstitutionalContext] = useState('');
  const [workspaceToken, setWorkspaceToken] = useState('');

  // Upload & processing state
  const [isProcessing, setIsProcessing] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [apiError, setApiError] = useState<ApiError | null>(null);
  const [result, setResult] = useState<ReportExtractionResponse | null>(null);
  const [processedFileName, setProcessedFileName] = useState<string>('');

  // Clear in-memory file/result references and abort in-flight request on unmount
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const validateAndSelectFile = (file: File | null) => {
    setApiError(null);
    setClientError(null);
    setResult(null);

    if (!file) {
      setSelectedFile(null);
      return;
    }

    const ext = getFileExtension(file.name);
    if (!ALLOWED_EXTENSIONS.has(ext)) {
      setSelectedFile(null);
      setClientError(
        `Unsupported file type "${ext || 'unknown'}". Please select a PDF, JPG, JPEG, or PNG file.`,
      );
      return;
    }

    if (file.size === 0) {
      setSelectedFile(null);
      setClientError('The selected file is empty (0 bytes).');
      return;
    }

    if (file.size > MAX_FILE_BYTES) {
      setSelectedFile(null);
      setClientError(
        `File size (${formatBytes(file.size)}) exceeds the 10 MB upload limit.`,
      );
      return;
    }

    setSelectedFile(file);
  };

  const handleClearFile = () => {
    abortRef.current?.abort();
    setSelectedFile(null);
    setClientError(null);
    setApiError(null);
    setResult(null);
    setProcessedFileName('');
    setUploadProgress(0);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleUploadAndProcess = async () => {
    if (!selectedFile || isProcessing) return;

    setClientError(null);
    setApiError(null);
    setResult(null);
    setUploadProgress(0);
    setIsProcessing(true);

    const controller = new AbortController();
    abortRef.current = controller;

    const formData = new FormData();
    formData.append('file', selectedFile);

    // Append only fields the user explicitly supplied
    if (ageYears.trim()) formData.append('age_years', ageYears.trim());
    if (biologicalSex) formData.append('biological_sex', biologicalSex);
    if (isPregnant) formData.append('is_pregnant', isPregnant);
    if (isPregnant === 'true' && gestationalTrimester) {
      formData.append('gestational_trimester', gestationalTrimester);
    }
    if (isPregnant === 'true' && gestationalAgeWeeks.trim()) {
      formData.append('gestational_age_weeks', gestationalAgeWeeks.trim());
    }
    if (fastingConfirmed) formData.append('fasting_confirmed', fastingConfirmed);
    if (analyticalMethod.trim()) {
      formData.append('analytical_method', analyticalMethod.trim());
    }
    if (institutionalContext.trim()) {
      formData.append('institutional_context', institutionalContext.trim());
    }

    try {
      const response = await api.extractMedicalReport(formData, {
        signal: controller.signal,
        workspaceToken: workspaceToken.trim() || null,
        onUploadProgress: (pct) => setUploadProgress(pct),
      });
      setProcessedFileName(selectedFile.name);
      setResult(response);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.code !== 'REQUEST_CANCELLED') {
          setApiError(err);
        }
      } else {
        setApiError(
          new ApiError(
            0,
            'UNEXPECTED_ERROR',
            'An unexpected error occurred while processing the report.',
          ),
        );
      }
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <div className="animate-page-in space-y-5">
      <PageHeader
        eyebrow="DOCUMENT WORKSPACE"
        title="Medical reports"
        description="Upload a lab report (PDF, JPG, or PNG) for in-memory OCR extraction and MediPulse reference evaluation."
        badge={<Badge tone="teal">In-Memory · No Storage</Badge>}
      />

      {/* Upload Card */}
      <div className="bg-white border border-[#e1e9ec] rounded-[13px] p-6 space-y-5">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setIsDragging(false);
            validateAndSelectFile(e.dataTransfer.files?.[0] ?? null);
          }}
          onClick={() => fileInputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              fileInputRef.current?.click();
            }
          }}
          className={`block border-2 border-dashed rounded-[13px] p-8 text-center transition cursor-pointer ${
            isDragging
              ? 'border-[#10a6a3] bg-[#eaf5f8]'
              : 'border-[#b8cbd0] bg-[#f8fbfc] hover:border-[#10a6a3]'
          }`}
        >
          <FileUp className="w-8 h-8 text-[#1673b9] mx-auto mb-2" />
          <h2 className="text-base font-bold text-[#17332d] m-0">
            Drop a medical report here or browse
          </h2>
          <p className="text-xs text-[#75858c] mt-1 mb-3">
            Supported: PDF (up to 50 pages), JPG, JPEG, PNG · Max size: 10 MB
          </p>
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
            onChange={(e) => validateAndSelectFile(e.target.files?.[0] ?? null)}
            className="hidden"
          />
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#dae5e8] bg-white text-xs font-bold text-[#172b3a]">
            Choose file
          </span>
        </div>

        {/* Selected File Bar */}
        {selectedFile && (
          <div className="flex flex-wrap items-center justify-between gap-3 bg-[#f5f8fa] border border-[#e1e9ec] rounded-xl px-4 py-3">
            <div className="flex items-center gap-2.5 min-w-0">
              <FileText className="w-4 h-4 text-[#1673b9] shrink-0" />
              <div className="min-w-0">
                <div className="text-xs font-bold text-[#172b3a] truncate">
                  {selectedFile.name}
                </div>
                <div className="text-[11px] text-[#75858c]">
                  {formatBytes(selectedFile.size)} ·{' '}
                  {getFileExtension(selectedFile.name).replace('.', '').toUpperCase()}
                </div>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleClearFile}
                disabled={isProcessing}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-[#dae5e8] bg-white text-xs font-semibold text-[#4f6872] hover:bg-[#f0f5f7] disabled:opacity-50 cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Remove
              </button>
              <button
                type="button"
                onClick={handleUploadAndProcess}
                disabled={isProcessing}
                className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-[#1673b9] text-white text-xs font-bold hover:bg-[#125d96] disabled:opacity-60 cursor-pointer"
              >
                {isProcessing ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    Processing…
                  </>
                ) : (
                  <>
                    <Upload className="w-3.5 h-3.5" />
                    Extract & Evaluate
                  </>
                )}
              </button>
            </div>
          </div>
        )}

        {/* Optional Patient Context */}
        <div className="border border-[#e1e9ec] rounded-xl overflow-hidden">
          <button
            type="button"
            onClick={() => setShowContext((prev) => !prev)}
            aria-expanded={showContext}
            className="w-full flex items-center justify-between px-4 py-2.5 bg-[#f8fbfc] text-xs font-bold text-[#17332d] hover:bg-[#f0f6f8] cursor-pointer"
          >
            <span className="flex items-center gap-2">
              <SlidersHorizontal className="w-3.5 h-3.5 text-[#1673b9]" />
              Optional Clinical Context (Age, Sex, Pregnancy, Fasting)
            </span>
            <span className="text-[11px] font-normal text-[#75858c]">
              {showContext ? 'Hide' : 'Expand'}
            </span>
          </button>

          {showContext && (
            <div className="p-4 space-y-3 bg-white border-t border-[#e1e9ec]">
              <p className="text-[11px] text-[#75858c] m-0">
                All fields are optional. Missing demographic or fasting context is never assumed and may cause context-sensitive biomarkers to return as Inconclusive.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <label className="space-y-1">
                  <span className="font-semibold text-[#4f6872]">Age (years)</span>
                  <input
                    type="number"
                    min={0}
                    max={125}
                    step="1"
                    placeholder="Unstated"
                    value={ageYears}
                    onChange={(e) => setAgeYears(e.target.value)}
                    className="w-full rounded-lg border border-[#dae5e8] px-2.5 py-1.5 text-xs text-[#172b3a]"
                  />
                </label>

                <label className="space-y-1">
                  <span className="font-semibold text-[#4f6872]">Biological sex</span>
                  <select
                    value={biologicalSex}
                    onChange={(e) =>
                      setBiologicalSex(e.target.value as '' | 'male' | 'female')
                    }
                    className="w-full rounded-lg border border-[#dae5e8] px-2.5 py-1.5 text-xs text-[#172b3a] bg-white"
                  >
                    <option value="">Unstated</option>
                    <option value="female">Female</option>
                    <option value="male">Male</option>
                  </select>
                </label>

                <label className="space-y-1">
                  <span className="font-semibold text-[#4f6872]">Pregnancy status</span>
                  <select
                    value={isPregnant}
                    onChange={(e) =>
                      setIsPregnant(e.target.value as '' | 'true' | 'false')
                    }
                    className="w-full rounded-lg border border-[#dae5e8] px-2.5 py-1.5 text-xs text-[#172b3a] bg-white"
                  >
                    <option value="">Unstated</option>
                    <option value="false">Not pregnant</option>
                    <option value="true">Pregnant</option>
                  </select>
                </label>

                <label className="space-y-1">
                  <span className="font-semibold text-[#4f6872]">Fasting confirmed</span>
                  <select
                    value={fastingConfirmed}
                    onChange={(e) =>
                      setFastingConfirmed(e.target.value as '' | 'true' | 'false')
                    }
                    className="w-full rounded-lg border border-[#dae5e8] px-2.5 py-1.5 text-xs text-[#172b3a] bg-white"
                  >
                    <option value="">Unstated</option>
                    <option value="true">Yes (Fasting)</option>
                    <option value="false">No (Non-fasting)</option>
                  </select>
                </label>

                {isPregnant === 'true' && (
                  <>
                    <label className="space-y-1">
                      <span className="font-semibold text-[#4f6872]">Trimester</span>
                      <select
                        value={gestationalTrimester}
                        onChange={(e) =>
                          setGestationalTrimester(
                            e.target.value as '' | '1' | '2' | '3',
                          )
                        }
                        className="w-full rounded-lg border border-[#dae5e8] px-2.5 py-1.5 text-xs text-[#172b3a] bg-white"
                      >
                        <option value="">Unstated</option>
                        <option value="1">1st Trimester</option>
                        <option value="2">2nd Trimester</option>
                        <option value="3">3rd Trimester</option>
                      </select>
                    </label>
                    <label className="space-y-1">
                      <span className="font-semibold text-[#4f6872]">
                        Gestational weeks
                      </span>
                      <input
                        type="number"
                        min={0}
                        max={45}
                        step="0.5"
                        placeholder="Unstated"
                        value={gestationalAgeWeeks}
                        onChange={(e) => setGestationalAgeWeeks(e.target.value)}
                        className="w-full rounded-lg border border-[#dae5e8] px-2.5 py-1.5 text-xs text-[#172b3a]"
                      />
                    </label>
                  </>
                )}

                <label className="space-y-1">
                  <span className="font-semibold text-[#4f6872]">
                    Analytical method (optional)
                  </span>
                  <input
                    type="text"
                    placeholder="e.g. Enzymatic"
                    value={analyticalMethod}
                    onChange={(e) => setAnalyticalMethod(e.target.value)}
                    className="w-full rounded-lg border border-[#dae5e8] px-2.5 py-1.5 text-xs text-[#172b3a]"
                  />
                </label>

                <label className="space-y-1">
                  <span className="font-semibold text-[#4f6872]">
                    Institutional context (optional)
                  </span>
                  <input
                    type="text"
                    placeholder="Optional"
                    value={institutionalContext}
                    onChange={(e) => setInstitutionalContext(e.target.value)}
                    className="w-full rounded-lg border border-[#dae5e8] px-2.5 py-1.5 text-xs text-[#172b3a]"
                  />
                </label>

                <label className="space-y-1">
                  <span className="font-semibold text-[#4f6872]">
                    Workspace token (if required)
                  </span>
                  <input
                    type="password"
                    placeholder="Optional X-Workspace-Token"
                    value={workspaceToken}
                    onChange={(e) => setWorkspaceToken(e.target.value)}
                    className="w-full rounded-lg border border-[#dae5e8] px-2.5 py-1.5 text-xs text-[#172b3a]"
                  />
                </label>
              </div>
            </div>
          )}
        </div>

        {/* Honest Upload / Processing State */}
        {isProcessing && (
          <div className="bg-[#f8fbfc] border border-[#cfe4f3] rounded-xl p-4 space-y-2">
            <div className="flex items-center justify-between text-xs font-bold text-[#172b3a]">
              <span className="flex items-center gap-2">
                <Loader2 className="w-4 h-4 text-[#1673b9] animate-spin" />
                {uploadProgress < 100
                  ? `Uploading report (${uploadProgress}%)…`
                  : 'Uploaded — running document validation, OCR/PDF extraction, unit normalization, and MediPulse reference evaluation…'}
              </span>
              <button
                type="button"
                onClick={() => abortRef.current?.abort()}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#4f6872] hover:text-rose-700 cursor-pointer"
              >
                <X className="w-3.5 h-3.5" />
                Cancel
              </button>
            </div>
            <div className="w-full h-1.5 bg-[#e1e9ec] rounded-full overflow-hidden">
              <div
                className="h-full bg-[#1673b9] transition-all duration-200"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}

        {/* Validation / API Errors */}
        {clientError && (
          <ErrorBanner title="File validation error" message={clientError} />
        )}

        {apiError && (
          <ErrorBanner
            title={`Report processing failed (${apiError.code})`}
            message={apiError.message}
            requestId={apiError.requestId}
            onRetry={selectedFile && !isProcessing ? handleUploadAndProcess : undefined}
          />
        )}

        {/* Privacy Notice */}
        <div className="bg-[#f5f8fa] border border-[#e1e9ec] rounded-xl p-3.5 flex items-start gap-2.5 text-xs text-[#4f6872]">
          <ShieldCheck className="w-4 h-4 text-[#1673b9] shrink-0 mt-0.5" />
          <div>
            <b className="text-[#172b3a]">Privacy & Clinical Notice:</b> Uploaded reports are processed strictly in memory and are never stored in browser storage or backend databases. Results provide informational reference-based evaluation only and do not replace professional medical review.
          </div>
        </div>
      </div>

      {/* Results Dashboard */}
      {result && <ReportResultsView result={result} fileName={processedFileName} />}
    </div>
  );
};
