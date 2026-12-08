import type { LucideIcon } from 'lucide-react';

import { Card, CardContent } from '@/shared/ui';
import { cn } from '@/shared/utils/helpers';

interface StatsCardProps {
  title: string;
  value: string;
  icon: LucideIcon;
  className?: string;
  /** Icon tile colour, all taken from the login palette. */
  tone?: 'navy' | 'periwinkle' | 'lavender' | 'indigo';
}

const TONES = {
  navy: 'bg-[#0006B1] text-[#D9DDFF] dark:bg-[#D9DDFF] dark:text-[#000350]',
  periwinkle: 'bg-gradient-to-br from-[#4A50E0] to-[#0006B1] text-white',
  lavender: 'bg-[#D9DDFF] text-[#000350]',
  indigo: 'bg-gradient-to-br from-[#0006B1] to-[#0006B1] text-[#D9DDFF]',
} as const;

export function StatsCard({
  title,
  value,
  icon: Icon,
  className = '',
  tone = 'navy',
}: StatsCardProps) {
  return (
    <Card
      className={cn(
        'border-border rounded-2xl border bg-card shadow-[0_1px_0_rgba(0,3,80,0.04),0_24px_48px_-28px_rgba(0,3,80,0.28)]',
        className,
      )}
    >
      <CardContent className='p-6'>
        <div className={cn('grid size-10 place-items-center rounded-xl', TONES[tone])}>
          <Icon className='size-5' />
        </div>
        <div className='mt-6 text-4xl font-semibold tracking-[-0.035em]'>
          {value}
        </div>
        <div className='text-muted-foreground mt-1 text-sm'>{title}</div>
      </CardContent>
    </Card>
  );
}
