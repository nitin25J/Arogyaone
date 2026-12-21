import React from 'react';

type BadgeTone = 'neutral' | 'blue' | 'teal' | 'amber' | 'red';

interface BadgeProps {
  children: React.ReactNode;
  tone?: BadgeTone;
  className?: string;
}

const TONE_MAP: Record<BadgeTone, string> = {
  neutral: 'bg-[#f3f8f9] text-[#4f6872] border-[#e1e9ec]',
  blue: 'bg-[#eaf4fb] text-[#0c5f9f] border-[#cfe4f3]',
  teal: 'bg-[#eaf5f8] text-[#117d74] border-[#c8ebe7]',
  amber: 'bg-amber-50 text-amber-800 border-amber-200',
  red: 'bg-rose-50 text-rose-700 border-rose-200',
};

export const Badge: React.FC<BadgeProps> = ({
  children,
  tone = 'neutral',
  className = '',
}) => {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[10px] font-bold leading-tight ${TONE_MAP[tone]} ${className}`}
    >
      {children}
    </span>
  );
};
