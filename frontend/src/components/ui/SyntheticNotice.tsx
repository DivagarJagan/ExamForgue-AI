import { Info } from 'lucide-react';
import { cn } from '../../utils/format';

interface SyntheticNoticeProps {
  message?: string;
  className?: string;
}

export function SyntheticNotice({
  message = 'Sample CS-301 course records are included for preview. Upload your own documents to generate custom examination papers.',
  className,
}: SyntheticNoticeProps) {
  return (
    <div
      role="note"
      className={cn(
        'flex items-start gap-2.5 rounded-md border border-line bg-subtle/80 px-3.5 py-2.5 text-xs leading-5 text-ink-secondary',
        className,
      )}
    >
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" aria-hidden="true" />
      <span>
        <strong className="font-semibold text-ink">Synthetic Demo Data — </strong>
        {message}
      </span>
    </div>
  );
}
