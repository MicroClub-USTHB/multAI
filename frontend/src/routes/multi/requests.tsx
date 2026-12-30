import { createFileRoute } from '@tanstack/react-router';
import { useMemo, useState } from 'react';

import type { UploadRequestGroupSummary } from '@/features/multi/uploads/types';

import { PageHeader } from '@/components/PageHeader';
import { NotMeReportsSection } from '@/features/multi/not-me-reports/components/not-me-reports-section';
import { useNotMeReports } from '@/features/multi/not-me-reports/hooks';
import { PhotoFailuresSection } from '@/features/multi/photo-failures/components/photo-failures-section';
import { usePhotoFailures } from '@/features/multi/photo-failures/hooks';
import { PhotoReviewsSection } from '@/features/multi/photo-reviews/components/photo-reviews-section';
import { usePhotoReviews } from '@/features/multi/photo-reviews/hooks';
import { UploadGroupReviewDialog } from '@/features/multi/uploads/components/upload-group-review-dialog';
import { UploadGroupsTable } from '@/features/multi/uploads/components/upload-groups-table';
import {
  useResumeUploadGroupImportMutation,
  useUploadGroups,
} from '@/features/multi/uploads/hooks';
import { useAuth } from '@/hooks/useAuth';
import { Card, CardContent, Tabs, TabsList, TabsTrigger } from '@/shared/ui';

type Section = 'uploads' | 'removals' | 'failed' | 'not-me';

const SECTIONS: Section[] = ['uploads', 'removals', 'failed', 'not-me'];

export const Route = createFileRoute('/multi/requests')({
  // ?section=failed opens the failed photos, e.g. from a notification.
  validateSearch: (search: Record<string, unknown>): { section?: Section } =>
    SECTIONS.includes(search.section as Section)
      ? { section: search.section as Section }
      : {},
  component: RouteComponent,
});

type Filter = 'all' | 'pending' | 'approved' | 'rejected';

const FILTERS: { value: Filter; label: string }[] = [
  { value: 'pending', label: 'Pending' },
  { value: 'approved', label: 'Approved' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'all', label: 'All' },
];

function RouteComponent() {
  const { user } = useAuth();
  const canModerate = user?.role === 'multi_team_lead' || user?.role === 'admin';
  const search = Route.useSearch();
  const [section, setSection] = useState<Section>(search.section ?? 'uploads');
  const { total: removalCount } = usePhotoReviews('pending');
  // Only team leads and admins may see or act on failed photos.
  const { total: failedCount } = usePhotoFailures(canModerate);
  // Matching mistakes members reported: team leads and admins only.
  const { total: notMeCount } = useNotMeReports(canModerate);

  return (
    <div className="space-y-6 p-4 md:p-6">
      <PageHeader
        eyebrow="Staff dashboard"
        title="Requests"
        description="Photo uploads and photo removal requests waiting for a review."
      />
      <Tabs value={section} onValueChange={(value) => setSection(value as Section)}>
        <TabsList>
          <TabsTrigger value="uploads">Uploads</TabsTrigger>
          <TabsTrigger value="removals">
            Removal requests
            <span className="text-muted-foreground ml-1.5 text-xs tabular-nums">
              {removalCount}
            </span>
          </TabsTrigger>
          {canModerate ? (
            <TabsTrigger value="failed">
              Failed photos
              <span className="text-muted-foreground ml-1.5 text-xs tabular-nums">
                {failedCount}
              </span>
            </TabsTrigger>
          ) : null}
          {canModerate ? (
            <TabsTrigger value="not-me">
              Not me
              <span className="text-muted-foreground ml-1.5 text-xs tabular-nums">
                {notMeCount}
              </span>
            </TabsTrigger>
          ) : null}
        </TabsList>
      </Tabs>
      {section === 'uploads' ? (
        <UploadRequests canModerate={canModerate} />
      ) : section === 'failed' && canModerate ? (
        <PhotoFailuresSection />
      ) : section === 'not-me' && canModerate ? (
        <NotMeReportsSection />
      ) : (
        <PhotoReviewsSection canModerate={canModerate} />
      )}
    </div>
  );
}

function UploadRequests({ canModerate }: { canModerate: boolean }) {
  const { user } = useAuth();
  // The resume endpoint is admin only, like Drop a Drive.
  const isAdmin = user?.role === 'admin';
  const { groups, isLoading, isError } = useUploadGroups(
    canModerate ? 'all' : 'my',
  );
  const [reviewingGroupId, setReviewingGroupId] = useState<string | null>(null);
  const resume = useResumeUploadGroupImportMutation();
  const [filter, setFilter] = useState<Filter>(canModerate ? 'pending' : 'all');

  const counts = useMemo(() => {
    const result: Record<Filter, number> = {
      all: groups.length,
      pending: 0,
      approved: 0,
      rejected: 0,
    };
    for (const group of groups) result[group.status] += 1;
    return result;
  }, [groups]);
  const visible = filter === 'all' ? groups : groups.filter((group) => group.status === filter);

  const handleReview = (group: UploadRequestGroupSummary) => {
    setReviewingGroupId(group.id);
  };

  return (
    <div className="space-y-6">
      <Tabs value={filter} onValueChange={(value) => setFilter(value as Filter)}>
        <TabsList>
          {FILTERS.map((item) => (
            <TabsTrigger key={item.value} value={item.value}>
              {item.label}
              <span className="text-muted-foreground ml-1.5 text-xs tabular-nums">
                {counts[item.value]}
              </span>
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      <Card className="border-border rounded-2xl border bg-card shadow-[0_1px_0_rgba(0,3,80,0.04),0_24px_48px_-28px_rgba(0,3,80,0.28)]">
        <CardContent>
          {isLoading ? (
            <div className="text-muted-foreground py-8 text-center text-sm">
              Loading…
            </div>
          ) : isError ? (
            <div className="py-8 text-center text-sm text-red-400">
              Failed to load upload groups.
            </div>
          ) : (
            <>
              {resume.error ? (
                <p className="text-destructive pb-3 text-sm">{resume.error.message}</p>
              ) : null}
              <UploadGroupsTable
                groups={visible}
                onReview={handleReview}
                canModerate={canModerate}
                onResume={isAdmin ? (group) => resume.mutate(group.id) : undefined}
                resumingGroupId={resume.isPending ? (resume.variables ?? null) : null}
              />
            </>
          )}
        </CardContent>
      </Card>

      <UploadGroupReviewDialog
        groupId={reviewingGroupId}
        onOpenChange={(open) => {
          if (!open) setReviewingGroupId(null);
        }}
        canModerate={canModerate}
      />
    </div>
  );
}
