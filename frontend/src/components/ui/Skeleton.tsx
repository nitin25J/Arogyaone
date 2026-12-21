import React from 'react';

export const CardSkeleton: React.FC<{ count?: number }> = ({ count = 6 }) => {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
      {Array.from({ length: count }).map((_, i) => (
        <div
          key={i}
          className="bg-white border border-[#e1e9ec] rounded-[13px] p-5 animate-pulse"
        >
          <div className="flex justify-between gap-3 mb-4">
            <div className="space-y-2 flex-1">
              <div className="h-4 bg-[#eaf1f4] rounded w-3/4" />
              <div className="h-3 bg-[#f1f6f8] rounded w-1/2" />
            </div>
            <div className="h-6 w-16 bg-[#eaf1f4] rounded-full" />
          </div>
          <div className="flex gap-2 mb-4">
            <div className="h-5 w-20 bg-[#f1f6f8] rounded" />
            <div className="h-5 w-24 bg-[#f1f6f8] rounded" />
          </div>
          <div className="flex justify-between items-center pt-3 border-t border-[#edf1f2]">
            <div className="h-4 w-24 bg-[#f1f6f8] rounded" />
            <div className="h-8 w-24 bg-[#eaf1f4] rounded-lg" />
          </div>
        </div>
      ))}
    </div>
  );
};

export const TableSkeleton: React.FC<{ rows?: number; cols?: number }> = ({
  rows = 6,
  cols = 5,
}) => {
  return (
    <div className="bg-white border border-[#e1e9ec] rounded-[13px] overflow-hidden animate-pulse">
      <div className="bg-[#f9fbfc] border-b border-[#edf1f2] px-4 py-3 flex gap-4">
        {Array.from({ length: cols }).map((_, i) => (
          <div key={i} className="h-3 bg-[#e1e9ec] rounded flex-1" />
        ))}
      </div>
      <div className="divide-y divide-[#edf1f2]">
        {Array.from({ length: rows }).map((_, r) => (
          <div key={r} className="px-4 py-3.5 flex gap-4">
            {Array.from({ length: cols }).map((_, c) => (
              <div key={c} className="h-3.5 bg-[#f1f6f8] rounded flex-1" />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
};
