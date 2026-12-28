import { useMutation, useQueryClient } from '@tanstack/react-query'
import { UserX } from 'lucide-react'
import { useState } from 'react'

import { Dialog } from '../../components/Dialog'
import { Button, ErrorAlert } from '../../components/ui'
import { approvalKeys } from '../approvals/api'
import { notificationKeys } from '../notifications/api'
import { photoKeys, reportNotMe } from './api'

/**
 * "This isn't me", in the photo viewer of a photo the matching gave the
 * member. After a confirmation the photo leaves their photos; the others on
 * it keep it.
 */
export function NotMeButton({ onRemoved, photoId }: { onRemoved: () => void; photoId: string }) {
  const [confirming, setConfirming] = useState(false)
  const queryClient = useQueryClient()
  const report = useMutation({
    mutationFn: () => reportNotMe(photoId),
    onSuccess: async () => {
      setConfirming(false)
      onRemoved()
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: photoKeys.all }),
        queryClient.invalidateQueries({ queryKey: approvalKeys.all }),
        // A group photo's approval notification closes with the report.
        queryClient.invalidateQueries({ queryKey: notificationKeys.all }),
      ])
    },
  })

  return (
    <>
      <button
        className="inline-flex h-12 items-center gap-1.5 rounded-full px-3 text-sm font-medium transition-colors hover:bg-white/10"
        onClick={() => {
          report.reset()
          setConfirming(true)
        }}
        type="button"
      >
        <UserX className="size-5" />
        Not me
      </button>
      {confirming ? (
        <Dialog
          description="It leaves your photos and won't be shown to you again. The others in it keep it."
          footer={
            <>
              <Button
                disabled={report.isPending}
                onClick={() => setConfirming(false)}
                variant="outline"
              >
                Cancel
              </Button>
              <Button
                loading={report.isPending}
                onClick={() => report.mutate()}
                variant="destructive"
              >
                Remove
              </Button>
            </>
          }
          icon={UserX}
          onClose={() => !report.isPending && setConfirming(false)}
          title="This isn't you?"
          tone="destructive"
        >
          {report.error ? (
            <ErrorAlert>
              {report.error instanceof Error
                ? report.error.message
                : "This photo couldn't be removed. Try again."}
            </ErrorAlert>
          ) : null}
        </Dialog>
      ) : null}
    </>
  )
}
