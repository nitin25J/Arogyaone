import React from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import type { PaginationMeta } from '../../types/api';

interface PaginationProps {
  pagination: PaginationMeta;
  onPageChange: (nextPage: number) => void;
}

export const Pagination: React.FC<PaginationProps> = ({
  pagination,
  onPageChange,
}) => {
  if (pagination.total_pages <= 1) return null;

  return (
    <div className="flex flex-col sm:flex-row items-center justify-between gap-3 mt-5 pt-4 border-t border-[#e1e9ec]">
      <span className="text-xs text-[#75858c]">
        Page <strong className="text-[#172b3a]">{pagination.page}</strong> of{' '}
        <strong className="text-[#172b3a]">{pagination.total_pages}</strong> ·{' '}
        {pagination.total_items.toLocaleString('en-IN')} total records
      </span>
      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={!pagination.has_prev}
          onClick={() => onPageChange(pagination.page - 1)}
          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-[#dae5e8] bg-white text-[#4f6872] text-xs font-bold disabled:opacity-40 disabled:cursor-not-allowed hover:border-[#8cbacb] hover:text-[#1673b9] transition cursor-pointer"
        >
          <ChevronLeft className="w-3.5 h-3.5" />
          Previous
        </button>
        <button
          type="button"
          disabled={!pagination.has_next}
          onClick={() => onPageChange(pagination.page + 1)}
          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-[#dae5e8] bg-white text-[#4f6872] text-xs font-bold disabled:opacity-40 disabled:cursor-not-allowed hover:border-[#8cbacb] hover:text-[#1673b9] transition cursor-pointer"
        >
          Next
          <ChevronRight className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
};
