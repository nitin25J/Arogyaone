import React, { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Menu, Search } from 'lucide-react';
import { api } from '../../services/api';
import type { SearchSuggestionItem } from '../../types/api';
import { useWorkspace } from '../../context/WorkspaceContext';
import { Badge } from '../ui/Badge';

const ROUTE_LABELS: Record<string, string> = {
  '/': 'Overview',
  '/dashboard': 'Overview',
  '/welcome': 'Welcome',
  '/find': 'Find healthcare',
  '/compare': 'Compare providers',
  '/estimator': 'Cost estimator',
  '/budget': 'Budget planner',
  '/plans': 'My care plans',
  '/reports': 'Medical reports',
  '/assistant': 'Care assistant',
  '/profile': 'Preferences & privacy',
};

const ENTITY_TO_TAB: Record<string, string> = {
  facility: 'Hospitals',
  professional: 'Doctors',
  service: 'Diagnostics',
  procedure: 'Procedures',
  medicine: 'Medicines',
};

interface TopbarProps {
  onToggleSidebar: () => void;
}

export const Topbar: React.FC<TopbarProps> = ({ onToggleSidebar }) => {
  const location = useLocation();
  const navigate = useNavigate();
  const { health } = useWorkspace();
  const [searchValue, setSearchValue] = useState('');
  const [suggestions, setSuggestions] = useState<SearchSuggestionItem[]>([]);
  const [openDropdown, setOpenDropdown] = useState(false);
  const [loadingSuggestions, setLoadingSuggestions] = useState(false);
  const [suggestionsError, setSuggestionsError] = useState<string | null>(null);
  const boxRef = useRef<HTMLDivElement>(null);

  const pageTitle = ROUTE_LABELS[location.pathname] ?? 'Workspace';

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) {
        setOpenDropdown(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  useEffect(() => {
    const trimmed = searchValue.trim();
    if (trimmed.length < 2) {
      setSuggestions([]);
      setOpenDropdown(false);
      return;
    }

    let cancelled = false;
    const timer = window.setTimeout(async () => {
      setLoadingSuggestions(true);
      setSuggestionsError(null);
      try {
        const res = await api.getSearchSuggestions({ q: trimmed, limit: 8 });
        if (!cancelled) {
          setSuggestions(res.items);
          setOpenDropdown(true);
        }
      } catch {
        if (!cancelled) {
          setSuggestions([]);
          setSuggestionsError('Quick suggestions unavailable right now.');
          setOpenDropdown(true);
        }
      } finally {
        if (!cancelled) {
          setLoadingSuggestions(false);
        }
      }
    }, 240);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [searchValue]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = searchValue.trim();
    setOpenDropdown(false);
    navigate(`/find${trimmed ? `?q=${encodeURIComponent(trimmed)}` : ''}`);
  };

  const handleSelectSuggestion = (item: SearchSuggestionItem) => {
    const tab = ENTITY_TO_TAB[item.entity_type] ?? 'Hospitals';
    setOpenDropdown(false);
    setSearchValue(item.label);
    navigate(
      `/find?tab=${encodeURIComponent(tab)}&q=${encodeURIComponent(item.label)}`,
    );
  };

  return (
    <header className="h-[68px] sticky top-0 z-20 bg-white/92 backdrop-blur-md border-b border-[#e1e9ec] flex items-center justify-between px-4 md:px-8 gap-4">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onToggleSidebar}
          aria-label="Toggle sidebar"
          className="border border-[#dae5e8] bg-white rounded-lg p-2 text-[#4f6872] hover:border-[#8cbacb] hover:text-[#1673b9] transition cursor-pointer shrink-0"
        >
          <Menu className="w-4 h-4" />
        </button>
        <div className="flex items-center gap-2 text-[11px] text-[#98a5a8] truncate">
          <span className="hidden sm:inline font-semibold tracking-wide">
            AROGYAONE
          </span>
          <b className="hidden sm:inline text-[#d0d9db]">/</b>
          <strong className="text-[#304a55] text-xs font-bold truncate">
            {pageTitle}
          </strong>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <div ref={boxRef} className="relative hidden sm:block">
          <form
            onSubmit={handleSubmit}
            className="flex items-center gap-2 bg-[#f5f8f9] border border-[#e5edef] focus-within:border-[#10a6a3] rounded-[9px] px-3 py-1.5 w-60 lg:w-72 transition"
          >
            <Search className="w-3.5 h-3.5 text-[#75858c] shrink-0" />
            <input
              type="search"
              aria-label="Global healthcare search"
              value={searchValue}
              onChange={(e) => setSearchValue(e.target.value)}
              onFocus={() => {
                if (suggestions.length > 0) setOpenDropdown(true);
              }}
              placeholder="Search hospitals, tests, medicines…"
              className="border-0 outline-none bg-transparent w-full text-xs text-[#172b3a] placeholder:text-[#8b999d]"
            />
          </form>

          {openDropdown && (
            <div className="absolute right-0 mt-1.5 w-80 bg-white border border-[#e1e9ec] rounded-xl shadow-[0_14px_38px_rgba(20,55,72,0.14)] overflow-hidden z-40">
              {loadingSuggestions ? (
                <div className="p-3 text-xs text-[#75858c]">
                  Searching directory…
                </div>
              ) : suggestionsError ? (
                <div className="p-3 text-xs text-rose-700">
                  {suggestionsError}
                </div>
              ) : suggestions.length === 0 ? (
                <div className="p-3 text-xs text-[#75858c]">
                  No quick matches. Press Enter to search all records.
                </div>
              ) : (
                <div className="max-h-72 overflow-y-auto divide-y divide-[#edf1f2]">
                  {suggestions.map((s) => (
                    <button
                      key={`${s.entity_type}-${s.entity_id}`}
                      type="button"
                      onClick={() => handleSelectSuggestion(s)}
                      className="w-full text-left px-3.5 py-2.5 hover:bg-[#f5f8fa] transition flex items-start justify-between gap-2 cursor-pointer"
                    >
                      <div className="min-w-0">
                        <p className="text-xs font-bold text-[#172b3a] truncate m-0">
                          {s.label}
                        </p>
                        {s.subtitle && (
                          <p className="text-[10px] text-[#75858c] truncate m-0">
                            {s.subtitle}
                          </p>
                        )}
                      </div>
                      <Badge tone="blue" className="shrink-0 uppercase text-[9px]">
                        {s.entity_type}
                      </Badge>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        <span
          className={`inline-flex items-center gap-1.5 border rounded-full px-2.5 py-1 text-[10px] font-semibold whitespace-nowrap ${
            health?.database === 'connected'
              ? 'border-[#c8ebe7] bg-[#f0faf8] text-[#117d74]'
              : 'border-[#e1e9eb] bg-white text-[#71858a]'
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              health?.database === 'connected' ? 'bg-[#18aa8a]' : 'bg-amber-400'
            }`}
          />
          {health?.database === 'connected' ? 'Live API' : 'API offline'}
        </span>
      </div>
    </header>
  );
};
