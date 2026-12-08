import { AlertTriangle, Check, Clock3, FolderInput } from 'lucide-react';

import { cn } from '@/shared/utils/helpers';

import type { Phase } from '../utils';

const LABELS: Record<Phase, string> = {
  analysing: 'Analysing now',
  importing: 'Importing',
  queued: 'In queue',
  stalled: 'Stalled',
  done: 'Done',
};

const STYLES: Record<Phase, string> = {
  analysing:
    'bg-[#D9DDFF] text-[#000350] dark:bg-[#0006B1]/25 dark:text-[#D9DDFF]',
  importing:
    'bg-[#0006B1]/10 text-[#0006B1] dark:bg-[#0006B1]/20 dark:text-[#C9CCFF]',
  queued: 'border-border text-muted-foreground border',
  stalled:
    'bg-amber-100 text-amber-900 dark:bg-amber-400/15 dark:text-amber-200',
  done: 'bg-emerald-100 text-emerald-900 dark:bg-emerald-400/15 dark:text-emerald-200',
};

export function PhaseBadge({
  phase,
  className,
}: {
  phase: Phase;
  className?: string;
}) {
  return (
    <span
      className={cn(
        'inline-flex h-6 shrink-0 items-center gap-1.5 rounded-full px-2.5 text-xs font-medium whitespace-nowrap',
        STYLES[phase],
        className,
      )}
    >
      <PhaseIcon phase={phase} />
      {LABELS[phase]}
    </span>
  );
}

function PhaseIcon({ phase }: { phase: Phase }) {
  if (phase === 'analysing') {
    return (
      <span className="relative flex size-2" aria-hidden>
        <span className="absolute inline-flex size-full animate-ping rounded-full bg-[#0006B1] opacity-60 motion-reduce:animate-none" />
        <span className="relative inline-flex size-2 rounded-full bg-[#0006B1]" />
      </span>
    );
  }
  const Icon = {
    importing: FolderInput,
    queued: Clock3,
    stalled: AlertTriangle,
    done: Check,
  }[phase];
  return <Icon className="size-3.5" aria-hidden />;
}
