import { cn } from '../../utils/format';

type Tone = 'emerald' | 'amber' | 'red' | 'indigo' | 'neutral';

interface StatusDotProps {
  tone: Tone;
  label?: string;
  className?: string;
}

const toneClasses: Record<Tone, string> = {
  emerald: 'bg-emerald-600',
  amber: 'bg-amber-600',
  red: 'bg-red-600',
  indigo: 'bg-accent',
  neutral: 'bg-ink-muted',
};

export function StatusDot({ tone, label, className }: StatusDotProps) {
  return (
    <span className={cn('inline-flex items-center gap-1.5', className)}>
      <span
        className={cn('h-1.5 w-1.5 rounded-full shrink-0', toneClasses[tone])}
        aria-hidden="true"
      />
      {label ? <span className="text-xs text-ink-secondary">{label}</span> : null}
    </span>
  );
}
