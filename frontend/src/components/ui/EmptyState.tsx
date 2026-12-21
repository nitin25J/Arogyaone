import React from 'react';
import { Inbox } from 'lucide-react';

interface EmptyStateProps {
  title: string;
  description?: string;
  action?: React.ReactNode;
  icon?: React.ReactNode;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  title,
  description,
  action,
  icon,
}) => {
  return (
    <div className="bg-white border border-[#e1e9ec] rounded-[13px] p-10 text-center flex flex-col items-center justify-center gap-2">
      <div className="w-11 h-11 rounded-xl bg-[#f3f8f9] border border-[#e7eff0] flex items-center justify-center text-[#75858c] mb-1">
        {icon ?? <Inbox className="w-5 h-5" />}
      </div>
      <p className="text-sm font-bold text-[#172b3a] m-0">{title}</p>
      {description && (
        <p className="text-xs text-[#75858c] m-0 max-w-md">{description}</p>
      )}
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
};
