import React from 'react';

interface PageHeaderProps {
  eyebrow: string;
  title: string;
  description: string;
  action?: React.ReactNode;
  badge?: React.ReactNode;
}

export const PageHeader: React.FC<PageHeaderProps> = ({
  eyebrow,
  title,
  description,
  action,
  badge,
}) => {
  return (
    <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-6">
      <div>
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-[10px] font-extrabold tracking-[1.8px] text-[#1673b9] uppercase">
            {eyebrow}
          </span>
          {badge}
        </div>
        <h1 className="text-[28px] sm:text-[32px] font-bold tracking-[-1.2px] leading-[1.15] text-[#17332d] mt-1.5 mb-1.5">
          {title}
        </h1>
        <p className="text-xs text-[#839197] m-0 max-w-2xl">{description}</p>
      </div>
      {action && <div className="shrink-0 flex items-center gap-2">{action}</div>}
    </div>
  );
};
