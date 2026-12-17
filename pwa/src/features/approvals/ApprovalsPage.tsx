import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useSearch } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { Check, CheckCheck, CheckCircle2, History, ImageOff, Info, X, XCircle } from 'lucide-react'
import { useState } from 'react'

import type { Photo } from '../photos/api'

import { PageHeader } from '../../components/AppShell'
import { Dialog } from '../../components/Dialog'
import { EmptyState } from '../../components/EmptyState'
import { Button, ErrorAlert, QueryError, Skeleton } from '../../components/ui'
import { notificationKeys, timeAgo } from '../notifications/api'
import { photoKeys } from '../photos/api'
import { PhotoViewer } from '../photos/PhotoViewer'
import { useThumbnail } from '../photos/thumbnails'
import {
  ACCEPT_ALL_MAX,
  acceptAllMessage,
  type Approval,
  approvalKeys,
  approvalsQuery,
  decide,
  decideAll,
  decisionMessage,
  focusFirst,
  type Removal,
} from './api'
import { RemovalDialog } from './RemovalDialog'

const APPROVAL_GRID = 'grid gap-4 md:grid-cols-2 xl:grid-cols-3'

/** The viewer works on photos; an approval only knows its photo id and date. */
const asPhoto = (a: Approval): Photo => ({
  created_at: a.decided_at ?? new Date().toISOString(),
  day_number: null,
  event_id: '',
  face_count: null,
  id: a.photo_id,
  status: 'pending',
  taken_at: null,
  visibility: 'private',
})

/**
 * Photo approvals (photo_approval_page.dart): photos the member appears in that
 * wait for their OK, then the recent decisions.
 */
export function ApprovalsPage() {
  const { photoId } = useSearch({ strict: false }) as { photoId?: string }
  const pending = useQuery(approvalsQuery('pending'))
  const history = useQuery(approvalsQuery('approved'))
  const [done, setDone] = useState<null | string>(null)
  const [viewing, setViewing] = useState<Approval | null>(null)
  const items = focusFirst(pending.data ?? [], photoId)
  const waitingText = pending.isSuccess
    ? items.length
      ? `${items.length} photo${items.length === 1 ? '' : 's'} waiting for you`
      : 'Nothing waiting for you'
    : null

  return (
    <>
      <PageHeader back="/" subtitle={waitingText ?? undefined} title="Photo approvals" />
      <div className="px-6 pb-6 md:px-8">
        <div className="bg-muted border-border text-muted-foreground flex gap-3 rounded-xl border p-3.5 text-[13px] leading-relaxed md:max-w-3xl">
          <Info className="text-primary mt-0.5 size-4 shrink-0" />
          <p>
            Everyone in a photo must accept before it goes public. If anyone asks to remove it, it
            stays hidden and the team decides whether to publish or remove it.
          </p>
        </div>

        {done ? (
          <p
            aria-live="polite"
            className="border-success/30 bg-success/10 text-success mt-4 flex items-center gap-2 rounded-xl border px-3.5 py-2.5 text-sm md:max-w-3xl"
            role="status"
          >
            <CheckCircle2 className="size-4 shrink-0" />
            {done}
          </p>
        ) : null}

        {items.length > 1 ? (
          <div className="mt-4 flex md:justify-end">
            <AcceptAllButton approvals={items} onDone={setDone} />
          </div>
        ) : null}

        <section aria-label="Waiting for you" className="mt-5">
          {pending.isPending ? (
            <div className={APPROVAL_GRID}>
              <Skeleton className="aspect-[4/5] rounded-2xl" />
            </div>
          ) : pending.isError ? (
            <QueryError message={pending.error.message} onRetry={() => void pending.refetch()} />
          ) : items.length === 0 ? (
            <EmptyState title="All caught up">
              No photos are waiting for your approval. We&apos;ll notify you when there&apos;s one.
            </EmptyState>
          ) : (
            <ul className={APPROVAL_GRID}>
              {items.map((approval) => (
                <li key={approval.id}>
                  <ApprovalCard
                    approval={approval}
                    highlight={approval.photo_id === photoId}
                    onDecided={setDone}
                    onView={() => setViewing(approval)}
                  />
                </li>
              ))}
            </ul>
          )}
        </section>

        {history.data?.length ? (
          <section aria-labelledby="recent-decisions" className="mt-8 md:max-w-3xl">
            <h2
              className="text-muted-foreground mb-3 flex items-center gap-2 text-xs font-semibold tracking-wider uppercase"
              id="recent-decisions"
            >
              <History className="size-3.5" />
              Recent decisions
            </h2>
            <ul className="bg-card border-border divide-border divide-y overflow-hidden rounded-xl border">
              {history.data.slice(0, 10).map((a) => (
                <li key={a.id}>
                  <DecisionRow approval={a} onView={() => setViewing(a)} />
                </li>
              ))}
            </ul>
          </section>
        ) : null}

        {viewing ? (
          <PhotoViewer
            index={0}
            onClose={() => setViewing(null)}
            onIndexChange={() => {}}
            photos={[asPhoto(viewing)]}
          />
        ) : null}
      </div>
    </>
  )
}

/**
 * Accepts every photo on screen at once, after a confirmation. A member found
 * in a whole event can have dozens of group photos waiting for them.
 */
function AcceptAllButton({
  approvals,
  onDone,
}: {
  approvals: Approval[]
  onDone: (message: string) => void
}) {
  const queryClient = useQueryClient()
  const [confirming, setConfirming] = useState(false)
  const photoIds = approvals.slice(0, ACCEPT_ALL_MAX).map((a) => a.photo_id)
  const count = photoIds.length
  const mutation = useMutation({
    mutationFn: () => decideAll(photoIds),
    onSuccess: async (results) => {
      setConfirming(false)
      onDone(acceptAllMessage(results))
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: approvalKeys.all }),
        queryClient.invalidateQueries({ queryKey: photoKeys.all }),
        queryClient.invalidateQueries({ queryKey: notificationKeys.all }),
      ])
    },
  })
  const busy = mutation.isPending

  return (
    <>
      <Button
        className="w-full md:w-auto"
        onClick={() => {
          mutation.reset()
          setConfirming(true)
        }}
        variant="secondary"
      >
        <CheckCheck className="size-4" />
        Accept all ({count})
      </Button>
      {confirming ? (
        <Dialog
          description={`Each one goes public once everyone in it accepts. If one of them shouldn't be shared, cancel and use Request removal on it first.`}
          footer={
            <>
              <Button disabled={busy} onClick={() => setConfirming(false)} variant="outline">
                Cancel
              </Button>
              <Button disabled={busy} loading={busy} onClick={() => mutation.mutate()}>
                Accept {count} photos
              </Button>
            </>
          }
          icon={CheckCheck}
          onClose={() => !busy && setConfirming(false)}
          title={`Accept all ${count} photos?`}
        >
          {mutation.isError ? <ErrorAlert>{mutation.error.message}</ErrorAlert> : null}
        </Dialog>
      ) : null}
    </>
  )
}

function PhotoThumb({ className, photoId }: { className: string; photoId: string }) {
  const { error, url } = useThumbnail(photoId, true)
  return (
    <span className={clsx('bg-secondary relative block overflow-hidden', className)}>
      {url ? (
        <img alt="" className="size-full animate-[fade-in_300ms_ease-out] object-cover" src={url} />
      ) : error ? (
        <ImageOff className="text-muted-foreground absolute inset-0 m-auto size-5" />
      ) : (
        <span className="bg-muted/60 absolute inset-0 animate-pulse" />
      )}
    </span>
  )
}

function ApprovalCard({
  approval,
  highlight,
  onDecided,
  onView,
}: {
  approval: Approval
  highlight: boolean
  onDecided: (message: string) => void
  onView: () => void
}) {
  const queryClient = useQueryClient()
  const [asking, setAsking] = useState(false)
  const mutation = useMutation({
    mutationFn: (removal: Removal | undefined) => decide(approval.photo_id, removal),
    onSuccess: async (status, removal) => {
      setAsking(false)
      onDecided(decisionMessage(removal ? 'rejected' : 'approved', status))
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: approvalKeys.all }),
        queryClient.invalidateQueries({ queryKey: photoKeys.all }),
        queryClient.invalidateQueries({ queryKey: notificationKeys.all }),
      ])
    },
  })
  const busy = mutation.isPending

  return (
    <article
      className={clsx(
        'bg-card overflow-hidden rounded-2xl border',
        highlight ? 'border-primary/40 ring-ring ring-3' : 'border-border',
      )}
    >
      <button
        aria-label="View the photo full screen"
        className="block w-full"
        onClick={onView}
        type="button"
      >
        <PhotoThumb className="aspect-[4/3] w-full" photoId={approval.photo_id} />
      </button>
      <div className="p-4">
        <p className="text-primary text-[11px] font-semibold tracking-wider uppercase">
          Photo approval
        </p>
        <h2 className="mt-1 font-semibold">You appear in this photo</h2>
        <p className="text-muted-foreground mt-0.5 text-sm">
          Can the others in it see it too?
          {approval.decided_at ? ` · ${timeAgo(approval.decided_at)}` : ''}
        </p>
        {mutation.isError && !asking ? (
          <ErrorAlert className="mt-3">{mutation.error.message}</ErrorAlert>
        ) : null}
        <div className="mt-4 grid grid-cols-2 gap-2">
          <Button disabled={busy} onClick={() => setAsking(true)} variant="destructive">
            <X className="size-4" />
            Request removal
          </Button>
          <Button
            loading={busy && !mutation.variables}
            disabled={busy}
            onClick={() => mutation.mutate(undefined)}
          >
            {busy && !mutation.variables ? null : <Check className="size-4" />}
            Accept
          </Button>
        </div>
      </div>

      {asking ? (
        <RemovalDialog
          busy={busy}
          error={mutation.error?.message ?? null}
          onClose={() => !busy && setAsking(false)}
          onSubmit={(removal) => mutation.mutate(removal)}
        />
      ) : null}
    </article>
  )
}

function DecisionRow({ approval, onView }: { approval: Approval; onView: () => void }) {
  const approved = approval.decision === 'approved'
  const Icon = approved ? CheckCircle2 : XCircle
  return (
    <button
      className="hover:bg-accent active:bg-accent flex w-full items-center gap-3 px-3.5 py-3 text-left"
      onClick={onView}
      type="button"
    >
      <PhotoThumb className="size-10 rounded-lg" photoId={approval.photo_id} />
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-medium">
          {approved ? 'Approved' : 'Removal requested'}
        </span>
        {approval.decided_at ? (
          <span className="text-muted-foreground block text-xs">
            {timeAgo(approval.decided_at)}
          </span>
        ) : null}
      </span>
      <Icon className={clsx('size-4', approved ? 'text-success' : 'text-destructive')} />
    </button>
  )
}
