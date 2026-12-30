import { AlertCircle, CheckCircle2, X } from 'lucide-react';
import type { EndpointFeedback } from '../../utils/apiFeedback';

interface ApiFeedbackBannerProps {
  feedback: EndpointFeedback | null;
  onDismiss: () => void;
}

export function ApiFeedbackBanner({ feedback, onDismiss }: ApiFeedbackBannerProps) {
  if (!feedback) return null;

  const tone = feedback.tone ?? 'info';
  const containerClass =
    tone === 'success'
      ? 'border-emerald-200 bg-emerald-50/70'
      : tone === 'error'
        ? 'border-red-200 bg-red-50/70'
        : 'border-accent-border bg-accent-soft/60';
  const Icon = tone === 'success' ? CheckCircle2 : AlertCircle;
  const iconColor =
    tone === 'success' ? 'text-emerald-700' : tone === 'error' ? 'text-red-700' : 'text-accent';

  return (
    <div
      role="status"
      className={`rounded-md border px-4 py-3 text-xs text-ink ${containerClass}`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-2.5 min-w-0">
          <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${iconColor}`} aria-hidden="true" />
          <div className="space-y-0.5 min-w-0">
            <div className="font-semibold text-ink">{feedback.title}</div>
            <p className="leading-5 text-ink-secondary">{feedback.message}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onDismiss}
          className="rounded p-1 text-ink-muted hover:bg-white/70 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
          aria-label="Dismiss notification"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
}
