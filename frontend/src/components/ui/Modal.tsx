import React, { useEffect } from 'react';
import { X } from 'lucide-react';

interface ModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}

export const Modal: React.FC<ModalProps> = ({
  open,
  onClose,
  title,
  subtitle,
  children,
}) => {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#122b38]/40 backdrop-blur-[2px] p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        className="bg-white border border-[#e1e9ec] rounded-2xl shadow-[0_20px_50px_rgba(18,43,56,0.18)] w-full max-w-2xl max-h-[88vh] flex flex-col animate-page-in"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 px-6 py-4 border-b border-[#e1e9ec]">
          <div>
            <h2 className="text-base font-bold text-[#17332d] m-0">{title}</h2>
            {subtitle && (
              <p className="text-xs text-[#75858c] mt-0.5 m-0">{subtitle}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close dialog"
            className="p-1.5 rounded-lg border border-[#e1e9ec] text-[#75858c] hover:text-[#172b3a] hover:bg-[#f5f8fa] transition cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-6 overflow-y-auto text-xs text-[#172b3a]">
          {children}
        </div>
      </div>
    </div>
  );
};
