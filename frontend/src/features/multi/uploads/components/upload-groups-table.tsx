import { EmptyState } from '@/components/EmptyState';
import {
  Badge,
  Button,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/shared/ui'
import { splitTimestamp } from '@/shared/utils/helpers/timestamp'

import type { UploadRequestGroupSummary } from '../types'

import { UploadGroupStatusBadge } from './upload-group-status-badge'

interface UploadGroupsTableProps {
  groups: UploadRequestGroupSummary[]
  onReview: (group: UploadRequestGroupSummary) => void
  canModerate: boolean
  /** Admins only: start a stopped Drive import again. */
  onResume?: (group: UploadRequestGroupSummary) => void
  resumingGroupId?: string | null
}

export function UploadGroupsTable({
  groups,
  onReview,
  canModerate,
  onResume,
  resumingGroupId = null,
}: UploadGroupsTableProps) {
  return (
    <Table>
      <TableHeader className="bg-transparent">
        <TableRow>
          <TableHead className="text-muted-foreground h-9 px-2 text-xs font-medium">
            Folder
          </TableHead>
          <TableHead className="text-muted-foreground h-9 px-2 text-xs font-medium">
            Photos
          </TableHead>
          <TableHead className="text-muted-foreground h-9 px-2 text-xs font-medium">
            Import
          </TableHead>
          <TableHead className="text-muted-foreground h-9 px-2 text-xs font-medium">
            Status
          </TableHead>
          <TableHead className="text-muted-foreground h-9 px-2 text-xs font-medium">
            Created
          </TableHead>
          <TableHead className="text-muted-foreground h-9 px-2 text-right text-xs font-medium">
            Actions
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {groups.length ? (
          groups.map((group) => {
            const [date, time] = splitTimestamp(group.created_at)

            return (
              <TableRow key={group.id} className="border-border/40">
                <TableCell className="px-2 py-2.5 font-mono text-sm">
                  {group.folder_id}
                </TableCell>
                <TableCell className="px-2 py-2.5 text-sm">
                  {group.total_photo_count}
                  {group.failed_photo_count > 0 && (
                    <span className="text-red-400"> ({group.failed_photo_count} failed)</span>
                  )}
                </TableCell>
                <TableCell className="px-2 py-2.5">
                  <Badge variant="outline" className="h-6 rounded-sm bg-transparent px-3 text-xs">
                    {group.processing_status}
                  </Badge>
                </TableCell>
                <TableCell className="px-2 py-2.5">
                  <UploadGroupStatusBadge status={group.status} />
                </TableCell>
                <TableCell className="px-2 py-2.5 text-sm">
                  <div className="text-foreground/90 font-mono leading-tight whitespace-nowrap">
                    <div>{date}</div>
                    <div>{time}</div>
                  </div>
                </TableCell>
                <TableCell className="px-2 py-2.5">
                  <div className="flex justify-end gap-2">
                    {onResume && group.can_resume ? (
                      <Button
                        size="sm"
                        disabled={resumingGroupId !== null}
                        onClick={() => onResume(group)}
                      >
                        {resumingGroupId === group.id ? 'Resuming…' : 'Resume'}
                      </Button>
                    ) : null}
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={group.processing_status !== 'completed' || group.status !== 'pending'}
                      onClick={() => onReview(group)}
                    >
                      {canModerate ? 'Review' : 'View'}
                    </Button>
                  </div>
                </TableCell>
              </TableRow>
            )
          })
        ) : (
          <TableRow>
            <TableCell colSpan={6} className="p-0">
              <EmptyState
                title="Nothing to review"
                description="Upload requests from the team will wait here for approval."
              />
            </TableCell>
          </TableRow>
        )}
      </TableBody>
    </Table>
  )
}
