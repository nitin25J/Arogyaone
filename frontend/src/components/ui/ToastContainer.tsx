import React from 'react';
import { X } from 'lucide-react';
import { useWorkspace } from '../../context/WorkspaceContext';

const TONE_CLASSES = {
  info: 'bg-[#153b41] text-white border-[#1f4f57]',
  success: 'bg-[#117d74] text-white border-[#0f6860]',
  warning: 'bg-amber-700 text-white border-amber-800',
  error: 'bg-rose-700 text-white border-rose-800',
};

export const ToastContainer: React.FC = () => {
  const { toasts, dismissToast } = useWorkspace();
  if (!toasts.length) return null;

  return (
    <div className="fixed bottom-20 md:bottom-6 right-5 z-50 flex flex-col gap-2 max-w-sm">
      {toasts.map((t) => (
        <div
          key={t.id}
          className={`flex items-center justify-between gap-3 rounded-[9px] border px-4 py-3 text-xs font-medium shadow-[0_12px_38px_rgba(20,55,72,0.18)] animate-page-in ${TONE_CLASSES[t.tone]}`}
        >
          <span>{t.message}</span>
          <button
            type="button"
            onClick={() => dismissToast(t.id)}
            aria-label="Dismiss notification"
            className="opacity-75 hover:opacity-100 cursor-pointer"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      ))}
    </div>
  );
};
