import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { useEffect, useState } from 'react'

import { PageHeader } from '../../components/AppShell'
import { EmptyState } from '../../components/EmptyState'
import { Button, QueryError, Skeleton } from '../../components/ui'
import { markPhotosSeen } from '../../lib/prefs'
import { myEventsQuery } from '../events/api'
import { countKinds, isKind, type PhotoKind } from './api'
import { useNewPhotos } from './newPhotos'
import { PhotoBrowser } from './PhotoBrowser'
import { ordered, PhotoFilters, type PhotoOrder } from './PhotoFilters'
import { PHOTO_GRID } from './PhotoGrid'
import { myPhotosQuery } from './queries'

const EMPTY_TAB: Record<PhotoKind, string> = {
  all: '',
  group: 'No group photos yet',
  public: 'No public photos yet',
  solo: 'No solo photos yet',
}

/**
 * Gallery tab, laid out like Figma's photo list (account page → Favorites):
 * title, the All / Solo / Group / Public row and the 2-column photo grid.
 */
export function GalleryPage() {
  const query = useInfiniteQuery(myPhotosQuery())
  const events = useQuery(myEventsQuery())
  const [kind, setKind] = useState<PhotoKind>('all')
  const [order, setOrder] = useState<PhotoOrder>('newest')
  const fresh = useNewPhotos()
  // Opening the gallery is seeing them: the badges stay until the next visit.
  useEffect(() => {
    if (fresh.newest) markPhotosSeen(fresh.newest)
  }, [fresh.newest])

  const photos = query.data?.pages.flat() ?? []
  const counts = countKinds(photos)
  const shown = ordered(
    photos.filter((p) => isKind(p, kind)),
    order,
  )
  const names = new Map(events.data?.map((e) => [e.id, e.name]))

  return (
    <>
      <PageHeader
        subtitle={
          query.isSuccess && photos.length
            ? `${counts.all}${query.hasNextPage ? '+' : ''} photo${counts.all === 1 ? '' : 's'} of you`
            : undefined
        }
        title="Gallery"
      />
      <div className="px-6 pb-6 md:px-8">
        {query.isPending ? (
          <div className={PHOTO_GRID}>
            {Array.from({ length: 8 }, (_, i) => (
              <Skeleton className="aspect-[3/2] rounded-sm" key={i} />
            ))}
          </div>
        ) : query.isError ? (
          <QueryError message={query.error.message} onRetry={() => void query.refetch()} />
        ) : photos.length === 0 ? (
          <EmptyState
            action={
              <Link to="/">
                <Button tabIndex={-1}>Join an event</Button>
              </Link>
            }
            title="No photos to show here"
          />
        ) : (
          <div className="rise-in">
            <PhotoFilters
              counts={counts}
              kind={kind}
              more={query.hasNextPage}
              onKind={setKind}
              onOrder={setOrder}
              order={order}
            />
            {shown.length === 0 && !query.hasNextPage ? (
              <EmptyState title={EMPTY_TAB[kind]} />
            ) : (
              <PhotoBrowser
                eventName={(photo) => names.get(photo.event_id)}
                fetchNextPage={() => void query.fetchNextPage()}
                hasNextPage={query.hasNextPage}
                isFetchingNextPage={query.isFetchingNextPage}
                isNew={fresh.isNew}
                photos={shown}
              />
            )}
          </div>
        )}
      </div>
    </>
  )
}
