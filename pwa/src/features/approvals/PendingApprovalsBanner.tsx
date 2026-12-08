import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { ChevronRight, ShieldCheck } from 'lucide-react'

import { approvalsQuery } from './api'

/** Home card that shows up while photos wait for the member's OK. */
export function PendingApprovalsBanner() {
  const pending = useQuery(approvalsQuery('pending'))
  const count = pending.data?.length ?? 0
  if (!count) return null
  return (
    <Link
      className="border-lavender/30 bg-lavender/10 hover:bg-lavender/15 active:bg-lavender/15 flex items-center gap-3 rounded-xl border p-3.5 transition-colors"
      search={{}}
      to="/approvals"
    >
      <span className="bg-lavender/15 text-lavender flex size-10 shrink-0 items-center justify-center rounded-full">
        <ShieldCheck className="size-5" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold">
          {count} photo{count === 1 ? '' : 's'} need{count === 1 ? 's' : ''} your OK
        </span>
        <span className="text-muted-foreground block text-xs">
          You appear in them. Choose if they go public.
        </span>
      </span>
      <ChevronRight className="text-lavender size-4 shrink-0" />
    </Link>
  )
}
