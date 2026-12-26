import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Check,
  Eye,
  Plus,
  RotateCcw,
  Search,
  ShieldAlert,
} from 'lucide-react';
import { api, ApiError } from '../services/api';
import { useWorkspace } from '../context/WorkspaceContext';
import type {
  DiagnosticPriceDetail,
  DiagnosticPriceItem,
  FacilityDetail,
  FacilityListItem,
  MedicinePriceDetail,
  MedicinePriceItem,
  PaginationMeta,
  ProcedurePriceDetail,
  ProcedurePriceItem,
  ProfessionalDetail,
  ProfessionalListItem,
} from '../types/api';
import { formatCount, formatDate, formatMoney } from '../utils/format';
import { PageHeader } from '../components/ui/PageHeader';
import { Badge } from '../components/ui/Badge';
import { CardSkeleton, TableSkeleton } from '../components/ui/Skeleton';
import { EmptyState } from '../components/ui/EmptyState';
import { ErrorBanner } from '../components/ui/ErrorBanner';
import { Pagination } from '../components/ui/Pagination';
import { Modal } from '../components/ui/Modal';

const TABS = ['Hospitals', 'Doctors', 'Diagnostics', 'Procedures', 'Medicines'] as const;
type DiscoveryTab = (typeof TABS)[number];

type DetailState =
  | { kind: 'facility'; data: FacilityDetail }
  | { kind: 'professional'; data: ProfessionalDetail }
  | { kind: 'diagnostic'; data: DiagnosticPriceDetail }
  | { kind: 'procedure'; data: ProcedurePriceDetail }
  | { kind: 'medicine'; data: MedicinePriceDetail }
  | null;

export const DiscoveryPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const { facets, compareIds, toggleCompare, addToCart } = useWorkspace();

  const initialTab = (searchParams.get('tab') as DiscoveryTab) || 'Hospitals';
  const [activeTab, setActiveTab] = useState<DiscoveryTab>(
    TABS.includes(initialTab) ? initialTab : 'Hospitals',
  );
  const [query, setQuery] = useState(searchParams.get('q') ?? '');
  const [debouncedQuery, setDebouncedQuery] = useState(query);

  // Hospitals filters
  const [district, setDistrict] = useState('');
  const [hospitalType, setHospitalType] = useState('');
  const [empanelmentType, setEmpanelmentType] = useState('');
  const [specialtyCode, setSpecialtyCode] = useState('');
  const [hasUpgrades, setHasUpgrades] = useState<'' | 'true' | 'false'>('');
  const [hospitalSortBy, setHospitalSortBy] = useState<
    '' | 'relevance' | 'hospital_name' | 'district' | 'source_serial_no'
  >('');
  const [hospitalSortOrder, setHospitalSortOrder] = useState<'asc' | 'desc'>('asc');

  // Doctors filters
  const [doctorCategory, setDoctorCategory] = useState('');
  const [doctorCouncil, setDoctorCouncil] = useState('');
  const [regYearMin, setRegYearMin] = useState('');
  const [regYearMax, setRegYearMax] = useState('');
  const [doctorSortBy, setDoctorSortBy] = useState<
    '' | 'relevance' | 'doctor_name' | 'registration_year'
  >('');

  // Diagnostics filters
  const [diagServiceType, setDiagServiceType] = useState('');
  const [diagCategory, setDiagCategory] = useState('');
  const [diagPriceMin, setDiagPriceMin] = useState('');
  const [diagPriceMax, setDiagPriceMax] = useState('');
  const [excludeMissingPrice, setExcludeMissingPrice] = useState(false);

  // Procedures filters
  const [procSection, setProcSection] = useState('');
  const [procNonNabhMax, setProcNonNabhMax] = useState('');
  const [procNabhMax, setProcNabhMax] = useState('');
  const [includeDeletedProcedures, setIncludeDeletedProcedures] = useState(false);

  // Medicines filters
  const [medMrpMin, setMedMrpMin] = useState('');
  const [medMrpMax, setMedMrpMax] = useState('');
  const [excludeZeroMrp, setExcludeZeroMrp] = useState(false);

  // Debounced text/numeric filter values
  const [debouncedTextFilters, setDebouncedTextFilters] = useState({
    doctorCategory: '',
    doctorCouncil: '',
    regYearMin: '',
    regYearMax: '',
    diagCategory: '',
    diagPriceMin: '',
    diagPriceMax: '',
    procSection: '',
    procNonNabhMax: '',
    procNabhMax: '',
    medMrpMin: '',
    medMrpMax: '',
  });

  const [page, setPage] = useState(1);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ message: string; requestId?: string | null } | null>(null);
  const [pagination, setPagination] = useState<PaginationMeta | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [hospitals, setHospitals] = useState<FacilityListItem[]>([]);
  const [doctors, setDoctors] = useState<ProfessionalListItem[]>([]);
  const [diagnostics, setDiagnostics] = useState<DiagnosticPriceItem[]>([]);
  const [procedures, setProcedures] = useState<ProcedurePriceItem[]>([]);
  const [medicines, setMedicines] = useState<MedicinePriceItem[]>([]);

  const [detailOpen, setDetailOpen] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [detail, setDetail] = useState<DetailState>(null);
  const fetchSeqRef = useRef(0);

  useEffect(() => {
    const paramTab = searchParams.get('tab') as DiscoveryTab | null;
    const paramQ = searchParams.get('q');
    if (paramTab && TABS.includes(paramTab)) {
      setActiveTab(paramTab);
    }
    if (paramQ !== null) {
      setQuery(paramQ);
      setDebouncedQuery(paramQ);
    }
  }, [searchParams]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      setDebouncedQuery(query);
      setDebouncedTextFilters({
        doctorCategory,
        doctorCouncil,
        regYearMin,
        regYearMax,
        diagCategory,
        diagPriceMin,
        diagPriceMax,
        procSection,
        procNonNabhMax,
        procNabhMax,
        medMrpMin,
        medMrpMax,
      });
      setPage(1);
    }, 260);
    return () => window.clearTimeout(t);
  }, [
    query,
    doctorCategory,
    doctorCouncil,
    regYearMin,
    regYearMax,
    diagCategory,
    diagPriceMin,
    diagPriceMax,
    procSection,
    procNonNabhMax,
    procNabhMax,
    medMrpMin,
    medMrpMax,
  ]);

  const toOptionalNumber = (raw: string): number | undefined => {
    const trimmed = raw.trim();
    if (!trimmed) return undefined;
    const parsed = Number(trimmed);
    return Number.isFinite(parsed) ? parsed : undefined;
  };

  const fetchList = useCallback(async () => {
    const seq = ++fetchSeqRef.current;
    setLoading(true);
    setError(null);
    setNotice(null);
    try {
      if (activeTab === 'Hospitals') {
        const res = await api.listFacilities({
          q: debouncedQuery || undefined,
          district: district || undefined,
          hospital_type: hospitalType || undefined,
          empanelment_type: empanelmentType || undefined,
          specialty_code: specialtyCode ? [specialtyCode] : undefined,
          has_upgrades:
            hasUpgrades === '' ? undefined : hasUpgrades === 'true',
          sort_by: hospitalSortBy || undefined,
          sort_order: hospitalSortOrder,
          page,
          page_size: 18,
        });
        if (seq !== fetchSeqRef.current) return;
        setHospitals(res.items);
        setPagination(res.pagination);
        setNotice(res.meta.notice);
      } else if (activeTab === 'Doctors') {
        const res = await api.listProfessionals({
          q: debouncedQuery || undefined,
          category: debouncedTextFilters.doctorCategory.trim() || undefined,
          registering_council:
            debouncedTextFilters.doctorCouncil.trim() || undefined,
          registration_year_min: toOptionalNumber(
            debouncedTextFilters.regYearMin,
          ),
          registration_year_max: toOptionalNumber(
            debouncedTextFilters.regYearMax,
          ),
          sort_by: doctorSortBy || undefined,
          page,
          page_size: 18,
        });
        if (seq !== fetchSeqRef.current) return;
        setDoctors(res.items);
        setPagination(res.pagination);
        setNotice(res.meta.notice);
      } else if (activeTab === 'Diagnostics') {
        const res = await api.listDiagnosticPrices({
          q: debouncedQuery || undefined,
          service_type: diagServiceType || undefined,
          category: debouncedTextFilters.diagCategory.trim() || undefined,
          price_min: toOptionalNumber(debouncedTextFilters.diagPriceMin),
          price_max: toOptionalNumber(debouncedTextFilters.diagPriceMax),
          exclude_missing_price: excludeMissingPrice || undefined,
          page,
          page_size: 20,
        });
        if (seq !== fetchSeqRef.current) return;
        setDiagnostics(res.items);
        setPagination(res.pagination);
        setNotice(res.meta.notice);
      } else if (activeTab === 'Procedures') {
        const res = await api.listProcedurePrices({
          q: debouncedQuery || undefined,
          section: debouncedTextFilters.procSection.trim() || undefined,
          non_nabh_max: toOptionalNumber(debouncedTextFilters.procNonNabhMax),
          nabh_max: toOptionalNumber(debouncedTextFilters.procNabhMax),
          include_deleted: includeDeletedProcedures,
          page,
          page_size: 20,
        });
        if (seq !== fetchSeqRef.current) return;
        setProcedures(res.items);
        setPagination(res.pagination);
        setNotice(res.meta.notice);
      } else {
        const res = await api.listMedicines({
          q: debouncedQuery || undefined,
          mrp_min: toOptionalNumber(debouncedTextFilters.medMrpMin),
          mrp_max: toOptionalNumber(debouncedTextFilters.medMrpMax),
          exclude_zero_mrp: excludeZeroMrp,
          page,
          page_size: 20,
        });
        if (seq !== fetchSeqRef.current) return;
        setMedicines(res.items);
        setPagination(res.pagination);
        setNotice(res.meta.notice);
      }
    } catch (err) {
      if (seq !== fetchSeqRef.current) return;
      if (err instanceof ApiError) {
        setError({ message: err.message, requestId: err.requestId });
      } else {
        setError({ message: 'Unexpected error while fetching records.' });
      }
    } finally {
      if (seq === fetchSeqRef.current) setLoading(false);
    }
  }, [
    activeTab,
    debouncedQuery,
    debouncedTextFilters,
    district,
    hospitalType,
    empanelmentType,
    specialtyCode,
    hasUpgrades,
    hospitalSortBy,
    hospitalSortOrder,
    doctorSortBy,
    diagServiceType,
    excludeMissingPrice,
    includeDeletedProcedures,
    excludeZeroMrp,
    page,
  ]);

  useEffect(() => {
    void fetchList();
  }, [fetchList]);

  const resetCurrentTabFilters = () => {
    setQuery('');
    setDebouncedQuery('');
    setPage(1);
    if (activeTab === 'Hospitals') {
      setDistrict('');
      setHospitalType('');
      setEmpanelmentType('');
      setSpecialtyCode('');
      setHasUpgrades('');
      setHospitalSortBy('');
      setHospitalSortOrder('asc');
    } else if (activeTab === 'Doctors') {
      setDoctorCategory('');
      setDoctorCouncil('');
      setRegYearMin('');
      setRegYearMax('');
      setDoctorSortBy('');
    } else if (activeTab === 'Diagnostics') {
      setDiagServiceType('');
      setDiagCategory('');
      setDiagPriceMin('');
      setDiagPriceMax('');
      setExcludeMissingPrice(false);
    } else if (activeTab === 'Procedures') {
      setProcSection('');
      setProcNonNabhMax('');
      setProcNabhMax('');
      setIncludeDeletedProcedures(false);
    } else {
      setMedMrpMin('');
      setMedMrpMax('');
      setExcludeZeroMrp(false);
    }
  };

  const hasActiveFilters =
    Boolean(query) ||
    (activeTab === 'Hospitals' &&
      Boolean(
        district ||
          hospitalType ||
          empanelmentType ||
          specialtyCode ||
          hasUpgrades ||
          hospitalSortBy ||
          hospitalSortOrder !== 'asc',
      )) ||
    (activeTab === 'Doctors' &&
      Boolean(
        doctorCategory ||
          doctorCouncil ||
          regYearMin ||
          regYearMax ||
          doctorSortBy,
      )) ||
    (activeTab === 'Diagnostics' &&
      Boolean(
        diagServiceType ||
          diagCategory ||
          diagPriceMin ||
          diagPriceMax ||
          excludeMissingPrice,
      )) ||
    (activeTab === 'Procedures' &&
      Boolean(
        procSection ||
          procNonNabhMax ||
          procNabhMax ||
          includeDeletedProcedures,
      )) ||
    (activeTab === 'Medicines' &&
      Boolean(medMrpMin || medMrpMax || excludeZeroMrp));

  const switchTab = (tab: DiscoveryTab) => {
    setActiveTab(tab);
    setPage(1);
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      next.set('tab', tab);
      return next;
    });
  };

  const openDetail = async (
    kind: 'facility' | 'professional' | 'diagnostic' | 'procedure' | 'medicine',
    id: string | number,
  ) => {
    setDetailOpen(true);
    setDetailLoading(true);
    setDetailError(null);
    setDetail(null);
    try {
      if (kind === 'facility') {
        const data = await api.getFacilityDetail(String(id));
        setDetail({ kind: 'facility', data });
      } else if (kind === 'professional') {
        const data = await api.getProfessionalDetail(String(id));
        setDetail({ kind: 'professional', data });
      } else if (kind === 'diagnostic') {
        const data = await api.getDiagnosticPriceDetail(String(id));
        setDetail({ kind: 'diagnostic', data });
      } else if (kind === 'procedure') {
        const data = await api.getProcedurePriceDetail(String(id));
        setDetail({ kind: 'procedure', data });
      } else {
        const data = await api.getMedicineDetail(Number(id));
        setDetail({ kind: 'medicine', data });
      }
    } catch (err) {
      setDetailError(
        err instanceof ApiError ? err.message : 'Failed to load record details.',
      );
    } finally {
      setDetailLoading(false);
    }
  };

  return (
    <div className="animate-page-in space-y-5">
      <PageHeader
        eyebrow="DISCOVERY"
        title="Find healthcare information"
        description="Search live PostgreSQL healthcare directories and reference price catalogues."
      />

      <div className="bg-white border border-[#e1e9ec] rounded-[13px] p-5 space-y-4">
        <div className="flex flex-wrap gap-2 border-b border-[#edf1f2] pb-3">
          {TABS.map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => switchTab(tab)}
              className={`px-3.5 py-2 rounded-lg text-xs font-bold transition cursor-pointer ${
                activeTab === tab
                  ? 'bg-[#eaf5f8] text-[#0c5f9f]'
                  : 'text-[#59717a] hover:bg-[#f5f8fa]'
              }`}
            >
              {tab}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="w-3.5 h-3.5 text-[#75858c] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="search"
              aria-label={`Search ${activeTab.toLowerCase()}`}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={`Search ${activeTab.toLowerCase()}…`}
              className="w-full border border-[#dae5e8] rounded-lg pl-8 pr-3 py-2 text-xs text-[#172b3a] bg-white"
            />
          </div>

          {activeTab === 'Hospitals' && (
            <>
              <select
                aria-label="Filter by district"
                value={district}
                onChange={(e) => {
                  setDistrict(e.target.value);
                  setPage(1);
                }}
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
              >
                <option value="">All districts</option>
                {(facets?.districts ?? []).map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter by facility type"
                value={hospitalType}
                onChange={(e) => {
                  setHospitalType(e.target.value);
                  setPage(1);
                }}
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
              >
                <option value="">All facility types</option>
                {(facets?.hospital_types ?? []).map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter by empanelment type"
                value={empanelmentType}
                onChange={(e) => {
                  setEmpanelmentType(e.target.value);
                  setPage(1);
                }}
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
              >
                <option value="">All empanelments</option>
                {(facets?.empanelment_types ?? []).map((eType) => (
                  <option key={eType} value={eType}>
                    {eType}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter by specialty code"
                value={specialtyCode}
                onChange={(e) => {
                  setSpecialtyCode(e.target.value);
                  setPage(1);
                }}
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
              >
                <option value="">All specialty codes</option>
                {(facets?.specialty_codes ?? []).map((code) => (
                  <option key={code} value={code}>
                    {code}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter by upgraded specialties"
                value={hasUpgrades}
                onChange={(e) => {
                  setHasUpgrades(e.target.value as '' | 'true' | 'false');
                  setPage(1);
                }}
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
              >
                <option value="">Upgrades: Any</option>
                <option value="true">Has upgrades</option>
                <option value="false">No upgrades</option>
              </select>

              <select
                aria-label="Sort hospitals by"
                value={hospitalSortBy}
                onChange={(e) => {
                  setHospitalSortBy(
                    e.target.value as
                      | ''
                      | 'relevance'
                      | 'hospital_name'
                      | 'district'
                      | 'source_serial_no',
                  );
                  setPage(1);
                }}
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
              >
                <option value="">Sort: Default</option>
                <option value="relevance">Relevance</option>
                <option value="hospital_name">Hospital name</option>
                <option value="district">District</option>
                <option value="source_serial_no">Source serial no.</option>
              </select>

              <select
                aria-label="Sort order"
                value={hospitalSortOrder}
                onChange={(e) => {
                  setHospitalSortOrder(e.target.value as 'asc' | 'desc');
                  setPage(1);
                }}
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
              >
                <option value="asc">Asc</option>
                <option value="desc">Desc</option>
              </select>
            </>
          )}

          {activeTab === 'Doctors' && (
            <>
              <input
                type="text"
                value={doctorCategory}
                onChange={(e) => setDoctorCategory(e.target.value)}
                placeholder="Category (e.g. Allopathic)"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white w-44"
              />
              <input
                type="text"
                value={doctorCouncil}
                onChange={(e) => setDoctorCouncil(e.target.value)}
                placeholder="Registering council"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white w-44"
              />
              <input
                type="number"
                min={1900}
                max={2100}
                value={regYearMin}
                onChange={(e) => setRegYearMin(e.target.value)}
                placeholder="Year min"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white w-28"
              />
              <input
                type="number"
                min={1900}
                max={2100}
                value={regYearMax}
                onChange={(e) => setRegYearMax(e.target.value)}
                placeholder="Year max"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white w-28"
              />
              <select
                value={doctorSortBy}
                onChange={(e) => {
                  setDoctorSortBy(
                    e.target.value as
                      | ''
                      | 'relevance'
                      | 'doctor_name'
                      | 'registration_year',
                  );
                  setPage(1);
                }}
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
              >
                <option value="">Sort: Default</option>
                <option value="relevance">Relevance</option>
                <option value="doctor_name">Doctor name</option>
                <option value="registration_year">Registration year</option>
              </select>
            </>
          )}

          {activeTab === 'Diagnostics' && (
            <>
              <select
                value={diagServiceType}
                onChange={(e) => {
                  setDiagServiceType(e.target.value);
                  setPage(1);
                }}
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white"
              >
                <option value="">All service types</option>
                <option value="Laboratory">Laboratory</option>
                <option value="Radiology">Radiology</option>
              </select>
              <input
                type="text"
                value={diagCategory}
                onChange={(e) => setDiagCategory(e.target.value)}
                placeholder="Category"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white w-36"
              />
              <input
                type="number"
                min={0}
                value={diagPriceMin}
                onChange={(e) => setDiagPriceMin(e.target.value)}
                placeholder="Min ₹"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white w-24"
              />
              <input
                type="number"
                min={0}
                value={diagPriceMax}
                onChange={(e) => setDiagPriceMax(e.target.value)}
                placeholder="Max ₹"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white w-24"
              />
              <label className="inline-flex items-center gap-2 text-xs text-[#4f6872] cursor-pointer">
                <input
                  type="checkbox"
                  checked={excludeMissingPrice}
                  onChange={(e) => {
                    setExcludeMissingPrice(e.target.checked);
                    setPage(1);
                  }}
                  className="accent-[#10a6a3]"
                />
                Exclude missing prices
              </label>
            </>
          )}

          {activeTab === 'Procedures' && (
            <>
              <input
                type="text"
                value={procSection}
                onChange={(e) => setProcSection(e.target.value)}
                placeholder="CGHS section"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white w-40"
              />
              <input
                type="number"
                min={0}
                value={procNonNabhMax}
                onChange={(e) => setProcNonNabhMax(e.target.value)}
                placeholder="Non-NABH max ₹"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white w-32"
              />
              <input
                type="number"
                min={0}
                value={procNabhMax}
                onChange={(e) => setProcNabhMax(e.target.value)}
                placeholder="NABH max ₹"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white w-28"
              />
              <label className="inline-flex items-center gap-2 text-xs text-[#4f6872] cursor-pointer">
                <input
                  type="checkbox"
                  checked={includeDeletedProcedures}
                  onChange={(e) => {
                    setIncludeDeletedProcedures(e.target.checked);
                    setPage(1);
                  }}
                  className="accent-[#10a6a3]"
                />
                Include deleted / cross-referenced
              </label>
            </>
          )}

          {activeTab === 'Medicines' && (
            <>
              <input
                type="number"
                min={0}
                value={medMrpMin}
                onChange={(e) => setMedMrpMin(e.target.value)}
                placeholder="MRP min ₹"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white w-28"
              />
              <input
                type="number"
                min={0}
                value={medMrpMax}
                onChange={(e) => setMedMrpMax(e.target.value)}
                placeholder="MRP max ₹"
                className="border border-[#dae5e8] rounded-lg px-3 py-2 text-xs text-[#172b3a] bg-white w-28"
              />
              <label className="inline-flex items-center gap-2 text-xs text-[#4f6872] cursor-pointer">
                <input
                  type="checkbox"
                  checked={excludeZeroMrp}
                  onChange={(e) => {
                    setExcludeZeroMrp(e.target.checked);
                    setPage(1);
                  }}
                  className="accent-[#10a6a3]"
                />
                Hide unpublished ₹0.00 MRP
              </label>
            </>
          )}

          {hasActiveFilters && (
            <button
              type="button"
              onClick={resetCurrentTabFilters}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#dae5e8] bg-white px-3 py-2 text-xs font-bold text-[#4f6872] hover:border-[#8cbacb] hover:text-[#1673b9] transition cursor-pointer"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Clear filters
            </button>
          )}
        </div>
      </div>

      {notice && (
        <div className="bg-[#eaf5f8] border border-[#c8ebe7] rounded-xl px-4 py-2.5 text-xs text-[#117d74] flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {error && (
        <ErrorBanner
          message={error.message}
          requestId={error.requestId}
          onRetry={fetchList}
        />
      )}

      {!error && loading && (activeTab === 'Hospitals' || activeTab === 'Doctors') && (
        <CardSkeleton count={6} />
      )}
      {!error && loading && activeTab !== 'Hospitals' && activeTab !== 'Doctors' && (
        <TableSkeleton rows={7} cols={5} />
      )}

      {!error && !loading && activeTab === 'Hospitals' && (
        <>
          <div className="flex items-center justify-between text-xs text-[#75858c]">
            <span>
              <strong className="text-[#172b3a]">
                {formatCount(pagination?.total_items ?? hospitals.length)}
              </strong>{' '}
              hospital records
            </span>
            <span>District-level only · no map coordinates supplied</span>
          </div>
          {hospitals.length === 0 ? (
            <EmptyState
              title="No matching hospital records"
              description="Try clearing a filter or searching another district or facility name."
            />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
              {hospitals.map((h) => {
                const isSelected = compareIds.includes(h.hospital_id);
                return (
                  <article
                    key={h.hospital_id}
                    className="bg-white border border-[#e1e9ec] rounded-[13px] p-5 flex flex-col justify-between gap-4 hover:border-[#8cbacb] transition"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <h3 className="text-sm font-bold text-[#172b3a] m-0 leading-snug">
                            {h.hospital_name}
                          </h3>
                          <p className="text-xs text-[#75858c] mt-0.5 m-0">
                            {h.location.district}, {h.location.state}
                          </p>
                        </div>
                        <Badge tone="blue">{h.hospital_type}</Badge>
                      </div>

                      <div className="flex flex-wrap gap-1.5 mt-3">
                        <Badge tone="teal">{h.empanelment_type}</Badge>
                        <Badge>{h.hospital_id}</Badge>
                        {h.current_specialities.length > 0 && (
                          <Badge>{h.current_specialities.length} specialty codes</Badge>
                        )}
                      </div>
                    </div>

                    <div className="pt-3 border-t border-[#edf1f2] flex items-center justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => openDetail('facility', h.hospital_id)}
                        className="inline-flex items-center gap-1.5 text-xs font-bold text-[#1673b9] hover:underline cursor-pointer"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        Details
                      </button>
                      <button
                        type="button"
                        onClick={() => toggleCompare(h.hospital_id)}
                        className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-bold transition cursor-pointer ${
                          isSelected
                            ? 'bg-[#eaf5f8] border-[#10a6a3] text-[#117d74]'
                            : 'bg-white border-[#dae5e8] text-[#4f6872] hover:border-[#8cbacb] hover:text-[#1673b9]'
                        }`}
                      >
                        {isSelected ? (
                          <>
                            <Check className="w-3.5 h-3.5" /> Added
                          </>
                        ) : (
                          <>
                            <Plus className="w-3.5 h-3.5" /> Compare
                          </>
                        )}
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </>
      )}

      {!error && !loading && activeTab === 'Doctors' && (
        <>
          <div className="flex items-center justify-between text-xs text-[#75858c]">
            <span>
              <strong className="text-[#172b3a]">
                {formatCount(pagination?.total_items ?? doctors.length)}
              </strong>{' '}
              ABDM practitioner records
            </span>
            <span>Registry only · no hospital affiliations in source</span>
          </div>
          {doctors.length === 0 ? (
            <EmptyState title="No matching practitioner records" />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
              {doctors.map((d) => (
                <article
                  key={d.doctor_id}
                  className="bg-white border border-[#e1e9ec] rounded-[13px] p-5 flex flex-col justify-between gap-4 hover:border-[#8cbacb] transition"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-bold text-[#172b3a] m-0">
                          {d.doctor_name}
                        </h3>
                        <p className="text-xs text-[#75858c] mt-0.5 m-0">
                          {d.doctor_category}
                        </p>
                      </div>
                      <Badge>Registry</Badge>
                    </div>
                    <div className="flex flex-wrap gap-1.5 mt-3">
                      <Badge tone="blue">{d.registering_council}</Badge>
                      <Badge>
                        Year: {d.registration_year ?? 'Not listed'}
                      </Badge>
                    </div>
                  </div>
                  <div className="pt-3 border-t border-[#edf1f2] flex items-center justify-between text-[11px] text-[#75858c]">
                    <span className="font-mono">{d.doctor_id}</span>
                    <button
                      type="button"
                      onClick={() => openDetail('professional', d.doctor_id)}
                      className="inline-flex items-center gap-1 text-xs font-bold text-[#1673b9] hover:underline cursor-pointer"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      Details
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </>
      )}

      {!error && !loading && activeTab === 'Diagnostics' && (
        <div className="bg-white border border-[#e1e9ec] rounded-[13px] overflow-hidden">
          {diagnostics.length === 0 ? (
            <EmptyState title="No matching diagnostic services" />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse min-w-[700px] text-left">
                <thead>
                  <tr className="bg-[#f9fbfc] border-b border-[#edf1f2] text-[10px] uppercase tracking-wider text-[#8b999d]">
                    <th className="px-4 py-3">Service</th>
                    <th className="px-4 py-3">Type / Category</th>
                    <th className="px-4 py-3">Reference Price</th>
                    <th className="px-4 py-3">Source</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#edf1f2] text-xs">
                  {diagnostics.map((d) => (
                    <tr key={d.diagnostic_id} className="hover:bg-[#f9fbfc]">
                      <td className="px-4 py-3">
                        <strong className="text-[#172b3a] block">
                          {d.service_name}
                        </strong>
                        <span className="text-[10px] font-mono text-[#8b999d]">
                          {d.diagnostic_id}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-[#4f6872]">
                        {d.service_type} · {d.category}
                      </td>
                      <td className="px-4 py-3 font-bold">
                        {d.is_price_missing || d.price === null ? (
                          <Badge tone="amber">Not listed in source</Badge>
                        ) : (
                          formatMoney(d.price, d.currency ?? 'INR')
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <Badge>{d.source_id}</Badge>
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap space-x-2">
                        <button
                          type="button"
                          onClick={() => openDetail('diagnostic', d.diagnostic_id)}
                          className="text-xs font-bold text-[#1673b9] hover:underline cursor-pointer"
                        >
                          Details
                        </button>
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
                          className="inline-flex items-center gap-1 rounded-md border border-[#dae5e8] px-2.5 py-1 text-[11px] font-bold text-[#117d74] hover:border-[#10a6a3] cursor-pointer"
                        >
                          <Plus className="w-3 h-3" /> Estimate
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {!error && !loading && activeTab === 'Procedures' && (
        <div className="bg-white border border-[#e1e9ec] rounded-[13px] overflow-hidden">
          {procedures.length === 0 ? (
            <EmptyState title="No matching CGHS procedures" />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse min-w-[760px] text-left">
                <thead>
                  <tr className="bg-[#f9fbfc] border-b border-[#edf1f2] text-[10px] uppercase tracking-wider text-[#8b999d]">
                    <th className="px-4 py-3">Procedure</th>
                    <th className="px-4 py-3">Section</th>
                    <th className="px-4 py-3">Non-NABH</th>
                    <th className="px-4 py-3">NABH</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#edf1f2] text-xs">
                  {procedures.map((p) => (
                    <tr key={p.procedure_id} className="hover:bg-[#f9fbfc]">
                      <td className="px-4 py-3">
                        <strong className="text-[#172b3a] block">
                          {p.procedure_name}
                        </strong>
                        <div className="flex items-center gap-1.5 mt-0.5">
                          <span className="text-[10px] font-mono text-[#8b999d]">
                            {p.procedure_id}
                          </span>
                          {p.is_deleted_or_cross_ref && (
                            <Badge tone="amber">Deleted / cross-ref</Badge>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-[#4f6872]">{p.section}</td>
                      <td className="px-4 py-3 font-bold">
                        {formatMoney(p.non_nabh_rate, p.currency ?? 'INR')}
                      </td>
                      <td className="px-4 py-3 font-bold">
                        {formatMoney(p.nabh_rate, p.currency ?? 'INR')}
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap space-x-2">
                        <button
                          type="button"
                          onClick={() => openDetail('procedure', p.procedure_id)}
                          className="text-xs font-bold text-[#1673b9] hover:underline cursor-pointer"
                        >
                          Details
                        </button>
                        {!p.is_deleted_or_cross_ref && (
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
                            className="inline-flex items-center gap-1 rounded-md border border-[#dae5e8] px-2.5 py-1 text-[11px] font-bold text-[#117d74] hover:border-[#10a6a3] cursor-pointer"
                          >
                            <Plus className="w-3 h-3" /> Estimate
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {!error && !loading && activeTab === 'Medicines' && (
        <div className="bg-white border border-[#e1e9ec] rounded-[13px] overflow-hidden">
          {medicines.length === 0 ? (
            <EmptyState title="No matching PMBI medicines" />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse min-w-[720px] text-left">
                <thead>
                  <tr className="bg-[#f9fbfc] border-b border-[#edf1f2] text-[10px] uppercase tracking-wider text-[#8b999d]">
                    <th className="px-4 py-3">Generic Medicine</th>
                    <th className="px-4 py-3">Pack Size</th>
                    <th className="px-4 py-3">PMBI MRP</th>
                    <th className="px-4 py-3">Source</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#edf1f2] text-xs">
                  {medicines.map((m) => (
                    <tr key={m.drug_code} className="hover:bg-[#f9fbfc]">
                      <td className="px-4 py-3">
                        <strong className="text-[#172b3a] block">
                          {m.generic_name}
                        </strong>
                        <span className="text-[10px] font-mono text-[#8b999d]">
                          Drug #{m.drug_code}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-[#4f6872]">{m.unit_size}</td>
                      <td className="px-4 py-3">
                        {m.is_zero_mrp ? (
                          <div className="space-y-0.5">
                            <Badge tone="amber">MRP not published (₹0.00)</Badge>
                            <span className="block text-[10px] text-[#75858c]">
                              Not a free medicine
                            </span>
                          </div>
                        ) : (
                          <strong className="text-[#172b3a]">
                            {formatMoney(m.mrp, m.currency ?? 'INR')}
                          </strong>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <Badge>{m.source_id}</Badge>
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap space-x-2">
                        <button
                          type="button"
                          onClick={() => openDetail('medicine', m.drug_code)}
                          className="text-xs font-bold text-[#1673b9] hover:underline cursor-pointer"
                        >
                          Details
                        </button>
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
                          className="inline-flex items-center gap-1 rounded-md border border-[#dae5e8] px-2.5 py-1 text-[11px] font-bold text-[#117d74] hover:border-[#10a6a3] cursor-pointer"
                        >
                          <Plus className="w-3 h-3" /> Estimate
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {!error && !loading && pagination && (
        <Pagination pagination={pagination} onPageChange={setPage} />
      )}

      <Modal
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        title={
          detail?.kind === 'facility'
            ? detail.data.hospital_name
            : detail?.kind === 'professional'
              ? detail.data.doctor_name
              : detail?.kind === 'diagnostic'
                ? detail.data.service_name
                : detail?.kind === 'procedure'
                  ? detail.data.procedure_name
                  : detail?.kind === 'medicine'
                    ? detail.data.generic_name
                    : 'Record Details'
        }
        subtitle="Verified PostgreSQL record with source provenance"
      >
        {detailLoading && <p className="text-xs text-[#75858c]">Loading details…</p>}
        {detailError && <ErrorBanner message={detailError} />}

        {detail?.kind === 'facility' && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 bg-[#f9fbfc] p-3.5 rounded-xl border border-[#e1e9ec]">
              <div>
                <span className="text-[10px] text-[#75858c] block">District / State</span>
                <b>
                  {detail.data.location.district}, {detail.data.location.state}
                </b>
              </div>
              <div>
                <span className="text-[10px] text-[#75858c] block">Type / Empanelment</span>
                <b>
                  {detail.data.hospital_type} · {detail.data.empanelment_type}
                </b>
              </div>
              <div>
                <span className="text-[10px] text-[#75858c] block">Contact</span>
                <b>{detail.data.hospital_contact || 'Not listed'}</b>
              </div>
              <div>
                <span className="text-[10px] text-[#75858c] block">Status</span>
                <b>{detail.data.application_status}</b>
              </div>
            </div>
            <div>
              <span className="text-[11px] font-bold text-[#172b3a] block mb-1.5">
                Current Specialty Codes ({detail.data.current_specialities.length})
              </span>
              <div className="flex flex-wrap gap-1.5">
                {detail.data.current_specialities.map((code) => (
                  <Badge key={code} tone="teal">
                    {code}
                  </Badge>
                ))}
              </div>
            </div>
            <div className="text-[11px] text-[#75858c] bg-[#f5f8fa] p-3 rounded-lg border border-[#e1e9ec]">
              Accreditations available: {String(detail.data.accreditations_available)} ·
              Affiliations available: {String(detail.data.affiliations_available)} ·
              Coordinates available: {String(detail.data.location.has_coordinates)}
            </div>
            <div className="text-[11px] text-[#4f6872]">
              Source: <b>{detail.data.source.source_name}</b> ({detail.data.source.source_id}) ·
              Effective {formatDate(detail.data.source.effective_date)}
            </div>
          </div>
        )}

        {detail?.kind === 'professional' && (
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-3 bg-[#f9fbfc] p-3.5 rounded-xl border border-[#e1e9ec]">
              <div>
                <span className="text-[10px] text-[#75858c] block">Category</span>
                <b>{detail.data.doctor_category}</b>
              </div>
              <div>
                <span className="text-[10px] text-[#75858c] block">Registration No.</span>
                <b>{detail.data.registration_number}</b>
              </div>
              <div>
                <span className="text-[10px] text-[#75858c] block">Council</span>
                <b>{detail.data.registering_council}</b>
              </div>
              <div>
                <span className="text-[10px] text-[#75858c] block">Registration Year</span>
                <b>{detail.data.registration_year ?? 'Not listed'}</b>
              </div>
            </div>
            <p className="text-[11px] text-[#75858c]">
              Hospital affiliations available: {String(detail.data.affiliations_available)}
            </p>
            <div className="text-[11px] text-[#4f6872]">
              Source: <b>{detail.data.source.source_name}</b> ({detail.data.source.source_id})
            </div>
          </div>
        )}

        {detail?.kind === 'diagnostic' && (
          <div className="space-y-3">
            <p className="text-xs text-[#4f6872]">{detail.data.patient_guide}</p>
            <div className="grid grid-cols-2 gap-3 bg-[#f9fbfc] p-3.5 rounded-xl border border-[#e1e9ec]">
              <div>
                <span className="text-[10px] text-[#75858c] block">Reference Price</span>
                <b>
                  {detail.data.is_price_missing
                    ? 'Not listed in source'
                    : formatMoney(detail.data.price, detail.data.currency ?? 'INR')}
                </b>
              </div>
              <div>
                <span className="text-[10px] text-[#75858c] block">Pricing Scope</span>
                <b>{detail.data.price_scope ?? detail.data.pricing_scope_status}</b>
              </div>
            </div>
            <div className="text-[11px] text-[#4f6872]">
              Source: <b>{detail.data.source.source_name}</b> ({detail.data.source.source_id})
            </div>
          </div>
        )}

        {detail?.kind === 'procedure' && (
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-3 bg-[#f9fbfc] p-3.5 rounded-xl border border-[#e1e9ec]">
              <div>
                <span className="text-[10px] text-[#75858c] block">Section</span>
                <b>{detail.data.section}</b>
              </div>
              <div>
                <span className="text-[10px] text-[#75858c] block">CGHS Sr No</span>
                <b>{detail.data.cghs_sr_no}</b>
              </div>
              <div>
                <span className="text-[10px] text-[#75858c] block">Non-NABH Rate</span>
                <b>{formatMoney(detail.data.non_nabh_rate, detail.data.currency ?? 'INR')}</b>
              </div>
              <div>
                <span className="text-[10px] text-[#75858c] block">NABH Rate</span>
                <b>{formatMoney(detail.data.nabh_rate, detail.data.currency ?? 'INR')}</b>
              </div>
            </div>
            {detail.data.remarks && (
              <p className="text-[11px] text-[#4f6872]">{detail.data.remarks}</p>
            )}
            <div className="text-[11px] text-[#4f6872]">
              Source: <b>{detail.data.source.source_name}</b> ({detail.data.source.source_id})
            </div>
          </div>
        )}

        {detail?.kind === 'medicine' && (
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-3 bg-[#f9fbfc] p-3.5 rounded-xl border border-[#e1e9ec]">
              <div>
                <span className="text-[10px] text-[#75858c] block">Pack Size</span>
                <b>{detail.data.unit_size}</b>
              </div>
              <div>
                <span className="text-[10px] text-[#75858c] block">PMBI MRP</span>
                <b>
                  {detail.data.is_zero_mrp
                    ? '₹0.00 (Not published)'
                    : formatMoney(detail.data.mrp, detail.data.currency ?? 'INR')}
                </b>
              </div>
            </div>
            {detail.data.mrp_notice && (
              <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-[11px] text-amber-900">
                {detail.data.mrp_notice}
              </div>
            )}
            <div className="text-[11px] text-[#4f6872]">
              Source: <b>{detail.data.source.source_name}</b> ({detail.data.source.source_id})
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};
