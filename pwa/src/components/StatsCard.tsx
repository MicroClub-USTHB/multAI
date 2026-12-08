import type { LucideIcon } from 'lucide-react'

import { clsx } from 'clsx'

/** Icon tile colours, all from the login palette (as in the dashboard's stats card). */
const TONES = {
  indigo: 'bg-gradient-to-br from-[#3A40B8] to-[#00012C] text-[#D9DDFF]',
  lavender: 'bg-[#D9DDFF] text-[#00012C]',
  periwinkle: 'bg-gradient-to-br from-[#8E94E8] to-[#5B63E8] text-white',
} as const

/** A figure with its icon (frontend/src/features/common/components/stats-card.tsx). */
export function StatsCard({
  icon: Icon,
  title,
  tone,
  value,
}: {
  icon: LucideIcon
  title: string
  tone: keyof typeof TONES
  value: null | number | string
}) {
  return (
    <div className="border-border bg-card rounded-2xl border p-6 shadow-[0_1px_0_rgba(0,1,44,0.04),0_24px_48px_-28px_rgba(0,1,44,0.28)]">
      <div className={clsx('grid size-10 place-items-center rounded-xl', TONES[tone])}>
        <Icon className="size-5" />
      </div>
      <div className="mt-6 text-4xl font-semibold tracking-[-0.035em] tabular-nums">
        {value ?? <span className="bg-muted inline-block h-9 w-12 animate-pulse rounded-lg" />}
      </div>
      <div className="text-muted-foreground mt-1 text-sm">{title}</div>
    </div>
  )
}
