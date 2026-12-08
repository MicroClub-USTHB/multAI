import { clsx } from 'clsx'
import { ArrowDownWideNarrow, ArrowUpNarrowWide } from 'lucide-react'

import type { PhotoKind } from './api'

const KINDS: { kind: PhotoKind; label: string }[] = [
  { kind: 'all', label: 'All' },
  { kind: 'solo', label: 'Solo' },
  { kind: 'group', label: 'Group' },
  { kind: 'public', label: 'Public' },
]

export type PhotoOrder = 'newest' | 'oldest'

/**
 * Figma photo filter row (event page, Favorites): All / Solo / Group / Public
 * with counts in a muted strip, and the order button on the right.
 */
export function PhotoFilters({
  counts,
  kind,
  more = false,
  onKind,
  onOrder,
  order,
}: {
  counts: Record<PhotoKind, number>
  kind: PhotoKind
  /** More pages to load: counts are "at least". */
  more?: boolean
  onKind: (kind: PhotoKind) => void
  onOrder: (order: PhotoOrder) => void
  order: PhotoOrder
}) {
  const OrderIcon = order === 'newest' ? ArrowDownWideNarrow : ArrowUpNarrowWide
  return (
    <div className="mb-4 flex items-center gap-2">
      <div
        aria-label="Filter photos"
        className="bg-muted flex min-w-0 flex-1 items-center gap-1 overflow-x-auto rounded-lg px-1.5 py-1 md:flex-none"
        role="tablist"
      >
        {KINDS.map((tab) => (
          <button
            aria-selected={kind === tab.kind}
            className={clsx(
              'h-7 shrink-0 rounded-md border px-2 text-xs font-medium whitespace-nowrap transition-colors sm:text-sm',
              kind === tab.kind
                ? 'bg-accent border-border text-accent-foreground'
                : 'text-foreground hover:bg-background border-transparent',
            )}
            key={tab.kind}
            onClick={() => onKind(tab.kind)}
            role="tab"
            type="button"
          >
            {tab.label} ({counts[tab.kind]}
            {more ? '+' : ''})
          </button>
        ))}
      </div>
      <button
        aria-label={
          order === 'newest' ? 'Newest first. Show oldest first' : 'Oldest first. Show newest first'
        }
        className="text-primary hover:bg-muted flex size-9 shrink-0 items-center justify-center rounded-full transition-colors"
        onClick={() => onOrder(order === 'newest' ? 'oldest' : 'newest')}
        title={order === 'newest' ? 'Newest first' : 'Oldest first'}
        type="button"
      >
        <OrderIcon className="size-5" />
      </button>
    </div>
  )
}

/** Photos come newest first from the API; oldest-first just reverses the loaded ones. */
export function ordered<T>(photos: T[], order: PhotoOrder): T[] {
  return order === 'newest' ? photos : [...photos].reverse()
}
