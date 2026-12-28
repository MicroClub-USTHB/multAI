import { useState } from 'react'

import { Card, CardContent, Tabs, TabsList, TabsTrigger } from '@/shared/ui'

import type { PhotoReview, PhotoReviewAction, PhotoReviewStatus } from '../types'

import { useDecidePhotoReview, usePhotoReviews } from '../hooks'
import { PhotoReviewDialog } from './photo-review-dialog'
import { PhotoReviewsGrid } from './photo-reviews-grid'

const FILTERS: { value: PhotoReviewStatus; label: string }[] = [
  { value: 'pending', label: 'Waiting' },
  { value: 'approved', label: 'Photo kept' },
  { value: 'rejected', label: 'Photo deleted' },
]

/** The group photos members asked to remove, with the team's decision on each. */
export function PhotoReviewsSection({ canModerate }: { canModerate: boolean }) {
  const [filter, setFilter] = useState<PhotoReviewStatus>('pending')
  const [decision, setDecision] = useState<{
    review: PhotoReview
    action: PhotoReviewAction
  } | null>(null)
  const list = usePhotoReviews(filter)
  const decide = useDecidePhotoReview()

  const close = () => {
    setDecision(null)
    decide.reset()
  }

  return (
    <div className="space-y-6">
      <Tabs value={filter} onValueChange={(value) => setFilter(value as PhotoReviewStatus)}>
        <TabsList>
          {FILTERS.map((item) => (
            <TabsTrigger key={item.value} value={item.value}>
              {item.label}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      <Card className="border-border bg-card rounded-2xl border">
        <CardContent>
          <PhotoReviewsGrid
            reviews={list.reviews}
            isLoading={list.isPending}
            isError={list.isError}
            hasMore={list.hasNextPage}
            isFetchingMore={list.isFetchingNextPage}
            canModerate={canModerate}
            onLoadMore={() => void list.fetchNextPage()}
            onDecide={(review, action) => setDecision({ review, action })}
          />
        </CardContent>
      </Card>
      <PhotoReviewDialog
        decision={decision}
        isBusy={decide.isPending}
        error={decide.error?.message ?? null}
        onCancel={close}
        onConfirm={() => {
          if (!decision) return
          decide.mutate(
            { reviewId: decision.review.id, action: decision.action },
            { onSuccess: close },
          )
        }}
      />
    </div>
  )
}
