import { EmptyState } from '@/components/EmptyState'
import { Button, Skeleton } from '@/shared/ui'

import type { PhotoReview, PhotoReviewAction } from '../types'

import { PhotoReviewCard } from './photo-review-card'

const GRID = 'grid gap-4 sm:grid-cols-2 xl:grid-cols-3'

interface PhotoReviewsGridProps {
  reviews: PhotoReview[]
  isLoading: boolean
  isError: boolean
  hasMore: boolean
  isFetchingMore: boolean
  canModerate: boolean
  onLoadMore: () => void
  onDecide: (review: PhotoReview, action: PhotoReviewAction) => void
}

export function PhotoReviewsGrid({
  reviews,
  isLoading,
  isError,
  hasMore,
  isFetchingMore,
  canModerate,
  onLoadMore,
  onDecide,
}: PhotoReviewsGridProps) {
  if (isLoading) {
    return (
      <div className={GRID}>
        {Array.from({ length: 3 }).map((_, i) => (
          <Skeleton key={i} className="h-80 rounded-2xl" />
        ))}
      </div>
    )
  }
  if (isError) {
    return (
      <p role="alert" className="text-destructive py-8 text-center text-sm">
        Failed to load the removal requests.
      </p>
    )
  }
  if (reviews.length === 0) {
    return (
      <EmptyState
        title="No removal requests here"
        description="When someone asks to remove a group photo they are in, it waits here for the team."
      />
    )
  }

  return (
    <div className="space-y-4">
      <div className={GRID}>
        {reviews.map((review) => (
          <PhotoReviewCard
            key={review.id}
            review={review}
            canModerate={canModerate}
            onDecide={onDecide}
          />
        ))}
      </div>
      {hasMore ? (
        <div className="flex justify-center">
          <Button variant="outline" disabled={isFetchingMore} onClick={onLoadMore}>
            {isFetchingMore ? 'Loading…' : 'Load more'}
          </Button>
        </div>
      ) : null}
    </div>
  )
}
