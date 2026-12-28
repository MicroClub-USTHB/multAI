import { useState } from 'react'

import {
  Button,
  Card,
  CardContent,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/ui'

import type { PhotoFailure, PhotoFailureAction } from '../types'

import { useDecidePhotoFailure, usePhotoFailures } from '../hooks'
import { PhotoFailureCard } from './photo-failure-card'

const COPY: Record<
  PhotoFailureAction,
  { title: string; effect: string; confirm: string; busy: string }
> = {
  retry: {
    title: 'Retry this photo?',
    effect: 'It goes back into face matching. If it fails again, it comes back here.',
    confirm: 'Retry',
    busy: 'Sending…',
  },
  remove: {
    title: 'Remove this photo?',
    effect: "It will be deleted for good. This can't be undone.",
    confirm: 'Remove photo',
    busy: 'Removing…',
  },
}

/** Photos face matching gave up on: they stay here until a team lead acts. */
export function PhotoFailuresSection() {
  const [decision, setDecision] = useState<{
    failure: PhotoFailure
    action: PhotoFailureAction
  } | null>(null)
  const list = usePhotoFailures()
  const decide = useDecidePhotoFailure()

  const close = () => {
    setDecision(null)
    decide.reset()
  }
  const copy = decision ? COPY[decision.action] : null

  return (
    <div className="space-y-6">
      <Card className="border-border bg-card rounded-2xl border">
        <CardContent>
          {list.isPending ? (
            <p className="text-muted-foreground py-8 text-center text-sm">Loading…</p>
          ) : list.isError ? (
            <p className="text-destructive py-8 text-center text-sm">
              Unable to load failed photos.
            </p>
          ) : list.failures.length === 0 ? (
            <p className="text-muted-foreground py-8 text-center text-sm">
              No failed photos. Every photo went through face matching.
            </p>
          ) : (
            <div className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                {list.failures.map((failure) => (
                  <PhotoFailureCard
                    key={failure.id}
                    failure={failure}
                    onDecide={(f, action) => setDecision({ failure: f, action })}
                  />
                ))}
              </div>
              {list.hasNextPage ? (
                <div className="flex justify-center">
                  <Button
                    variant="outline"
                    disabled={list.isFetchingNextPage}
                    onClick={() => void list.fetchNextPage()}
                  >
                    {list.isFetchingNextPage ? 'Loading…' : 'Load more'}
                  </Button>
                </div>
              ) : null}
            </div>
          )}
        </CardContent>
      </Card>
      {decision && copy ? (
        <Dialog open onOpenChange={(open) => !open && !decide.isPending && close()}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{copy.title}</DialogTitle>
              <DialogDescription>
                From {decision.failure.event_name}. {copy.effect}
              </DialogDescription>
            </DialogHeader>
            {decide.error ? (
              <p className="text-destructive text-sm">{decide.error.message}</p>
            ) : null}
            <DialogFooter>
              <Button variant="outline" disabled={decide.isPending} onClick={close}>
                Cancel
              </Button>
              <Button
                variant={decision.action === 'remove' ? 'destructive' : 'default'}
                disabled={decide.isPending}
                onClick={() =>
                  decide.mutate(
                    { failureId: decision.failure.id, action: decision.action },
                    { onSuccess: close },
                  )
                }
              >
                {decide.isPending ? copy.busy : copy.confirm}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      ) : null}
    </div>
  )
}
