import React from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';

interface ErrorBannerProps {
  title?: string;
  message: string;
  requestId?: string | null;
  onRetry?: () => void;
}

export const ErrorBanner: React.FC<ErrorBannerProps> = ({
  title = 'Unable to load data',
  message,
  requestId,
  onRetry,
}) => {
  return (
    <div
      role="alert"
      className="bg-rose-50/90 border border-rose-200 rounded-[13px] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
        <div>
          <p className="text-xs font-bold text-rose-900 m-0">{title}</p>
          <p className="text-xs text-rose-800 mt-0.5 m-0">{message}</p>
          {requestId && (
            <p className="text-[10px] text-rose-600 mt-1 m-0 font-mono">
              Request ID: {requestId}
            </p>
          )}
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-rose-300 bg-white text-rose-800 text-xs font-bold hover:bg-rose-50 transition cursor-pointer shrink-0"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Retry
        </button>
      )}
    </div>
  );
};
