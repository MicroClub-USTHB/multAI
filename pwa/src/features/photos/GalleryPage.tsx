import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { useState } from 'react'

import { PageHeader } from '../../components/AppShell'
import { EmptyState } from '../../components/EmptyState'
import { Button, QueryError, Skeleton } from '../../components/ui'
import { myEventsQuery } from '../events/api'
import { countKinds, isKind, type PhotoKind } from './api'
import { PhotoBrowser } from './PhotoBrowser'
import { PHOTO_GRID } from './PhotoGrid'
import { myPhotosQuery } from './queries'

const TABS: { kind: PhotoKind; label: string }[] = [
  { kind: 'all', label: 'All' },
  { kind: 'solo', label: 'Solo' },
  { kind: 'group', label: 'Group' },
]

const EMPTY_TAB: Record<PhotoKind, string> = {
  all: '',
  group: 'No group photos yet. Photos with you and others will show up here.',
  solo: 'No solo photos yet. Photos with only you in them will show up here.',
}

/** Gallery tab (gallery_screen.dart): every photo the member is in, with All / Solo / Group. */
export function GalleryPage() {
  const query = useInfiniteQuery(myPhotosQuery())
  const events = useQuery(myEventsQuery())
  const [kind, setKind] = useState<PhotoKind>('all')

  const photos = query.data?.pages.flat() ?? []
  const counts = countKinds(photos)
  const shown = photos.filter((p) => isKind(p, kind))
  const more = query.hasNextPage ? '+' : ''
  const names = new Map(events.data?.map((e) => [e.id, e.name]))

  return (
    <>
      <PageHeader
        subtitle={
          query.isSuccess && photos.length
            ? `${counts.all}${more} photo${counts.all === 1 ? '' : 's'} of you`
            : undefined
        }
        title="Gallery"
      />
      <div className="px-6 pb-6">
        {query.isPending ? (
          <div className={PHOTO_GRID}>
            {Array.from({ length: 12 }, (_, i) => (
              <Skeleton className="aspect-square rounded-lg" key={i} />
            ))}
          </div>
        ) : query.isError ? (
          <QueryError message={query.error.message} onRetry={() => void query.refetch()} />
        ) : photos.length === 0 ? (
          <EmptyState
            action={
              <Link to="/">
                <Button tabIndex={-1} variant="outline">
                  Join an event
                </Button>
              </Link>
            }
            title="No photos yet"
          >
            Once you&apos;re recognised in an event&apos;s photos, they&apos;ll show up here.
          </EmptyState>
        ) : (
          <div className="rise-in">
            <div
              aria-label="Filter photos"
              className="bg-secondary/60 border-border mb-4 grid grid-cols-3 gap-1 rounded-xl border p-1 sm:max-w-sm"
              role="tablist"
            >
              {TABS.map((tab) => (
                <button
                  aria-selected={kind === tab.kind}
                  className={clsx(
                    'flex h-9 items-center justify-center gap-1.5 rounded-lg text-sm font-medium transition-colors',
                    kind === tab.kind
                      ? 'bg-card text-foreground shadow-sm'
                      : 'text-muted-foreground hover:text-foreground',
                  )}
                  key={tab.kind}
                  onClick={() => setKind(tab.kind)}
                  role="tab"
                  type="button"
                >
                  {tab.label}
                  <span
                    className={clsx(
                      'text-xs tabular-nums',
                      kind === tab.kind ? 'text-lavender' : 'text-muted-foreground/70',
                    )}
                  >
                    {counts[tab.kind]}
                    {more}
                  </span>
                </button>
              ))}
            </div>

            {shown.length === 0 && !query.hasNextPage ? (
              <p className="text-muted-foreground py-12 text-center text-sm">{EMPTY_TAB[kind]}</p>
            ) : (
              <PhotoBrowser
                eventName={(photo) => names.get(photo.event_id)}
                fetchNextPage={() => void query.fetchNextPage()}
                hasNextPage={query.hasNextPage}
                isFetchingNextPage={query.isFetchingNextPage}
                photos={shown}
              />
            )}
          </div>
        )}
      </div>
    </>
  )
}
