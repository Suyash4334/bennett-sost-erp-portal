import React from 'react';
import { Course } from '../types';
import {
  Filter,
  Search,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  RotateCcw,
  Layers,
  Users,
  BookOpen,
} from 'lucide-react';

export interface SortOption {
  value: string;
  label: string;
}

export interface YearBatchFilterBarProps {
  selectedYear: number | null;
  onYearChange: (year: number | null) => void;
  selectedBatch: string; // '' or 'Y1-B01' or 'B01'
  onBatchChange: (batch: string) => void;
  courses?: Course[];
  selectedCourseId?: number | null;
  onCourseChange?: (courseId: number | null) => void;
  allCoursesLabel?: string;
  searchQuery?: string;
  onSearchChange?: (q: string) => void;
  searchPlaceholder?: string;
  sortBy?: string;
  onSortByChange?: (s: string) => void;
  sortOrder?: 'asc' | 'desc';
  onSortOrderChange?: (o: 'asc' | 'desc') => void;
  sortOptions?: SortOption[];
  showYearSelector?: boolean;
  showBatchSelector?: boolean;
  lockedYear?: number | null; // When a course already fixes the academic year (e.g., CS201 -> Year 2)
  resultCount?: number;
  resultLabel?: string;
  compact?: boolean;
  extraRightSlot?: React.ReactNode;
}

const YEARS = [
  { num: 1, label: 'Year 1', sub: '2026' },
  { num: 2, label: 'Year 2', sub: '2025' },
  { num: 3, label: 'Year 3', sub: '2024' },
  { num: 4, label: 'Year 4', sub: '2023' },
];

const BATCHES = [
  { code: 'B01', track: 'CSE Core' },
  { code: 'B02', track: 'CSE Core' },
  { code: 'B03', track: 'AI & ML' },
  { code: 'B04', track: 'AI & ML' },
  { code: 'B05', track: 'Cyber Security' },
  { code: 'B06', track: 'Cyber Security' },
  { code: 'B07', track: 'Data Science' },
  { code: 'B08', track: 'Data Science' },
  { code: 'B09', track: 'Cloud Computing' },
  { code: 'B10', track: 'Cloud Computing' },
];

export const YearBatchFilterBar: React.FC<YearBatchFilterBarProps> = ({
  selectedYear,
  onYearChange,
  selectedBatch,
  onBatchChange,
  courses,
  selectedCourseId = null,
  onCourseChange,
  allCoursesLabel,
  searchQuery,
  onSearchChange,
  searchPlaceholder = 'Search by student name, roll number, or batch...',
  sortBy,
  onSortByChange,
  sortOrder = 'asc',
  onSortOrderChange,
  sortOptions = [],
  showYearSelector = true,
  showBatchSelector = true,
  lockedYear = null,
  resultCount,
  resultLabel = 'Records',
  compact = false,
  extraRightSlot,
}) => {
  const effectiveYear = lockedYear ?? selectedYear;

  const extractShortBatch = (val: string) => {
    if (!val) return '';
    const idx = val.lastIndexOf('-');
    return idx >= 0 ? val.slice(idx + 1).toUpperCase() : val.toUpperCase();
  };

  const activeShortBatch = extractShortBatch(selectedBatch);

  const handleYearClick = (yr: number | null) => {
    onYearChange(yr);
    if (activeShortBatch) {
      if (yr) {
        onBatchChange(`Y${yr}-${activeShortBatch}`);
      } else {
        onBatchChange(activeShortBatch);
      }
    }
  };

  const handleBatchClick = (shortCode: string) => {
    if (!shortCode) {
      onBatchChange('');
      return;
    }
    if (effectiveYear) {
      const full = `Y${effectiveYear}-${shortCode}`;
      onBatchChange(selectedBatch === full ? '' : full);
    } else {
      onBatchChange(activeShortBatch === shortCode ? '' : shortCode);
    }
  };

  const visibleCourses = (courses || []).filter((c) => {
    if (!effectiveYear) return true;
    const cYear = c.academic_year || Math.ceil((c.semester || 1) / 2);
    return cYear === effectiveYear;
  });

  const hasActiveFilters = Boolean(
    (!lockedYear && selectedYear !== null) ||
      selectedBatch ||
      selectedCourseId ||
      (searchQuery && searchQuery.trim().length > 0)
  );

  const handleReset = () => {
    if (!lockedYear) onYearChange(null);
    onBatchChange('');
    if (onCourseChange) onCourseChange(null);
    if (onSearchChange) onSearchChange('');
  };

  return (
    <div
      className={`bg-slate-50 border border-slate-200 rounded-md ${
        compact ? 'p-3 space-y-2.5' : 'p-3.5 space-y-3'
      }`}
    >
      {/* Row 1: Academic Year Pills + Result Count + Reset */}
      {showYearSelector && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-500 mr-1">
              <Layers className="w-3.5 h-3.5 text-[#1B2A4A]" />
              <span>Academic Year:</span>
            </span>

            <button
              type="button"
              onClick={() => handleYearClick(null)}
              className={`px-2.5 py-1 rounded text-[11px] font-bold transition border ${
                selectedYear === null
                  ? 'bg-[#1B2A4A] text-white border-[#1B2A4A] shadow-xs'
                  : 'bg-white text-slate-700 border-slate-300 hover:border-[#1B2A4A] hover:text-[#1B2A4A]'
              }`}
            >
              All Years
            </button>

            {YEARS.map((y) => {
              const active = selectedYear === y.num;
              return (
                <button
                  key={y.num}
                  type="button"
                  onClick={() => handleYearClick(active ? null : y.num)}
                  className={`px-2.5 py-1 rounded text-[11px] font-bold transition border ${
                    active
                      ? 'bg-[#6B1D2F] text-white border-[#6B1D2F] shadow-xs'
                      : 'bg-white text-slate-700 border-slate-300 hover:border-[#6B1D2F] hover:text-[#6B1D2F]'
                  }`}
                >
                  {y.label}{' '}
                  <span className={`font-mono text-[10px] ${active ? 'text-amber-200' : 'text-slate-400'}`}>
                    ({y.sub})
                  </span>
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-2">
            {typeof resultCount === 'number' && (
              <span className="inline-flex items-center gap-1 text-[11px] font-mono font-bold bg-white text-[#1B2A4A] px-2.5 py-1 rounded border border-slate-300">
                <Users className="w-3 h-3 text-[#C59B27]" />
                <span>
                  {resultCount} {resultLabel}
                </span>
              </span>
            )}
            {hasActiveFilters && (
              <button
                type="button"
                onClick={handleReset}
                className="inline-flex items-center gap-1 px-2 py-1 text-[11px] font-semibold text-rose-700 bg-rose-50 hover:bg-rose-100 border border-rose-200 rounded transition"
                title="Reset Year, Batch & Search Filters"
              >
                <RotateCcw className="w-3 h-3" />
                <span>Reset</span>
              </button>
            )}
          </div>
        </div>
      )}

      {/* Row 2: One-Click Batch Pills (B01 - B10) */}
      {showBatchSelector && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-500 mr-1">
            <Filter className="w-3 h-3 text-[#C59B27]" />
            <span>Batch{effectiveYear ? ` (Y${effectiveYear})` : ''}:</span>
          </span>

          <button
            type="button"
            onClick={() => handleBatchClick('')}
            className={`px-2 py-0.5 rounded text-[11px] font-bold transition border ${
              !selectedBatch
                ? 'bg-[#1B2A4A] text-amber-300 border-[#1B2A4A]'
                : 'bg-white text-slate-600 border-slate-300 hover:border-slate-500'
            }`}
          >
            All
          </button>

          {BATCHES.map((b) => {
            const label = effectiveYear ? `Y${effectiveYear}-${b.code}` : b.code;
            const active = activeShortBatch === b.code;
            return (
              <button
                key={b.code}
                type="button"
                onClick={() => handleBatchClick(b.code)}
                title={`${label} — ${b.track}`}
                className={`px-2 py-0.5 rounded text-[11px] font-mono font-bold transition border ${
                  active
                    ? 'bg-[#C59B27] text-slate-950 border-amber-600 shadow-xs'
                    : 'bg-white text-slate-700 border-slate-300 hover:border-[#C59B27] hover:bg-amber-50/60'
                }`}
              >
                {label}
              </button>
            );
          })}

          {!showYearSelector && typeof resultCount === 'number' && (
            <span className="ml-auto inline-flex items-center gap-1 text-[11px] font-mono font-bold bg-white text-[#1B2A4A] px-2.5 py-0.5 rounded border border-slate-300">
              {resultCount} {resultLabel}
            </span>
          )}
        </div>
      )}

      {/* Row 3: Subject/Course Selector + Search + Sort Controls + Extra Slot */}
      {((courses && onCourseChange) || onSearchChange || (sortOptions.length > 0 && onSortByChange) || extraRightSlot) && (
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5 pt-1 border-t border-slate-200/80 flex-wrap">
          {courses && onCourseChange && (
            <div className="flex items-center gap-1.5 shrink-0">
              <BookOpen className="w-3.5 h-3.5 text-[#6B1D2F] hidden sm:block" />
              <select
                value={selectedCourseId || ''}
                onChange={(e) => onCourseChange(e.target.value ? Number(e.target.value) : null)}
                aria-label="Filter by subject or course"
                className="bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs font-semibold text-slate-800 focus:outline-none focus:border-[#1B2A4A] max-w-[270px]"
              >
                <option value="">
                  {allCoursesLabel || `All Subjects (${visibleCourses.length})`}
                </option>
                {visibleCourses.map((c) => (
                  <option key={c.id} value={c.id}>
                    [Y{c.academic_year || Math.ceil((c.semester || 1) / 2)} • {c.code}] {c.name}
                  </option>
                ))}
              </select>
            </div>
          )}

          {onSearchChange && (
            <div className="relative flex-1">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
              <input
                type="text"
                value={searchQuery || ''}
                onChange={(e) => onSearchChange(e.target.value)}
                placeholder={searchPlaceholder}
                className="w-full pl-8 pr-3 py-1.5 bg-white border border-slate-300 rounded text-xs focus:ring-1 focus:ring-[#1B2A4A] focus:outline-none"
              />
            </div>
          )}

          {sortOptions.length > 0 && onSortByChange && (
            <div className="flex items-center gap-1.5 shrink-0">
              <ArrowUpDown className="w-3.5 h-3.5 text-slate-500 hidden sm:block" />
              <select
                value={sortBy || sortOptions[0]?.value}
                onChange={(e) => onSortByChange(e.target.value)}
                className="bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs font-semibold text-slate-800 focus:outline-none focus:border-[#1B2A4A]"
              >
                {sortOptions.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    Sort: {opt.label}
                  </option>
                ))}
              </select>

              {onSortOrderChange && (
                <button
                  type="button"
                  onClick={() => onSortOrderChange(sortOrder === 'asc' ? 'desc' : 'asc')}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 bg-white hover:bg-slate-100 border border-slate-300 rounded text-xs font-bold text-slate-700 transition"
                  title={sortOrder === 'asc' ? 'Ascending (Click to reverse)' : 'Descending (Click to reverse)'}
                >
                  {sortOrder === 'asc' ? (
                    <>
                      <ArrowUp className="w-3.5 h-3.5 text-emerald-700" />
                      <span>Asc</span>
                    </>
                  ) : (
                    <>
                      <ArrowDown className="w-3.5 h-3.5 text-[#6B1D2F]" />
                      <span>Desc</span>
                    </>
                  )}
                </button>
              )}
            </div>
          )}

          {extraRightSlot && <div className="flex items-center gap-2 shrink-0">{extraRightSlot}</div>}
        </div>
      )}
    </div>
  );
};
