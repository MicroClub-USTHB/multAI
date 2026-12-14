import { cn } from '@/shared/utils/helpers';

import { percent } from '../utils';

interface ProgressBarProps {
  analysed: number;
  failed: number;
  total: number;
  /** Animate the leading edge while photos are being analysed. */
  live?: boolean;
  className?: string;
  label: string;
}

/** Analysed photos in brand periwinkle, failed ones in red, the rest still to go. */
export function ProgressBar({
  analysed,
  failed,
  total,
  live,
  className,
  label,
}: ProgressBarProps) {
  const done = percent(analysed, total);
  const broken = total > 0 ? percent(failed, total) : 0;
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={total}
      aria-valuenow={analysed}
      className={cn(
        'bg-muted flex h-2 overflow-hidden rounded-full',
        className,
      )}
    >
      <div
        className={cn(
          'h-full rounded-full bg-gradient-to-r from-[#4A50E0] to-[#0006B1] transition-[width] duration-700 ease-out',
          live && 'shadow-[0_0_12px_rgba(91,99,232,0.55)]',
        )}
        style={{ width: `${done}%` }}
      />
      {broken > 0 ? (
        <div
          className="h-full bg-red-400 transition-[width] duration-700"
          style={{ width: `${broken}%` }}
        />
      ) : null}
    </div>
  );
}
