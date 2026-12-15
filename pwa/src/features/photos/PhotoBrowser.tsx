import { useState } from 'react'

import type { Photo } from './api'

import { PhotoGrid } from './PhotoGrid'
import { PhotoViewer } from './PhotoViewer'

/** A paged grid plus the full-screen viewer, shared by the gallery and an event. */
export function PhotoBrowser({
  eventName,
  fetchNextPage,
  hasNextPage,
  isFetchingNextPage,
  isNew,
  photos,
}: {
  eventName?: (photo: Photo) => string | undefined
  fetchNextPage: () => void
  hasNextPage: boolean
  isFetchingNextPage: boolean
  isNew?: (photo: Photo) => boolean
  photos: Photo[]
}) {
  const [openId, setOpenId] = useState<null | string>(null)
  // Track the open photo by id so the viewer stays on it when pages load or a filter changes.
  const openIndex = openId ? photos.findIndex((p) => p.id === openId) : -1

  return (
    <>
      <PhotoGrid
        hasMore={hasNextPage}
        isNew={isNew}
        loadingMore={isFetchingNextPage}
        onLoadMore={fetchNextPage}
        onOpen={(index) => setOpenId(photos[index].id)}
        photos={photos}
      />
      {openIndex >= 0 ? (
        <PhotoViewer
          eventName={eventName}
          index={openIndex}
          onClose={() => setOpenId(null)}
          onIndexChange={(index) => {
            setOpenId(photos[index].id)
            if (index >= photos.length - 3 && hasNextPage && !isFetchingNextPage) fetchNextPage()
          }}
          photos={photos}
        />
      ) : null}
    </>
  )
}
