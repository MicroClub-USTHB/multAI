import {
  Button,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/ui'

import type { PhotoReview, PhotoReviewAction } from '../types'

import { requestedBy } from '../utils'

const COPY: Record<
  PhotoReviewAction,
  { title: string; effect: string; confirm: string; busy: string }
> = {
  publish: {
    title: 'Refuse the request?',
    effect: 'The photo is published: everyone in it will see it in their gallery, and will be told the team kept it.',
    confirm: 'Refuse & publish',
    busy: 'Publishing…',
  },
  remove: {
    title: 'Accept the request?',
    effect: "The photo will be deleted for everyone in it. This can't be undone.",
    confirm: 'Accept & delete',
    busy: 'Deleting…',
  },
}

interface PhotoReviewDialogProps {
  decision: { review: PhotoReview; action: PhotoReviewAction } | null
  isBusy: boolean
  error: string | null
  onCancel: () => void
  onConfirm: () => void
}

export function PhotoReviewDialog({
  decision,
  isBusy,
  error,
  onCancel,
  onConfirm,
}: PhotoReviewDialogProps) {
  if (!decision) return null
  const copy = COPY[decision.action]

  return (
    <Dialog open onOpenChange={(open) => !open && !isBusy && onCancel()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{copy.title}</DialogTitle>
          <DialogDescription>
            {requestedBy(decision.review)}. {copy.effect}
          </DialogDescription>
        </DialogHeader>
        {error ? (
          <p role="alert" className="text-destructive text-sm">
            {error}
          </p>
        ) : null}
        <DialogFooter>
          <Button variant="outline" disabled={isBusy} onClick={onCancel}>
            Cancel
          </Button>
          <Button
            variant={decision.action === 'remove' ? 'destructive' : 'default'}
            disabled={isBusy}
            isLoading={isBusy}
            loadingText={copy.busy}
            onClick={onConfirm}
          >
            {copy.confirm}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
