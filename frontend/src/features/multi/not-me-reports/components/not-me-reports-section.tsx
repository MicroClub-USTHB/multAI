import { Link } from '@tanstack/react-router';
import { ImageOff } from 'lucide-react';
import { useState } from 'react';

import { eventPhotoImageUrl } from '@/features/multi/event-photos/api';
import { Button, Card, CardContent } from '@/shared/ui';

import type { NotMeReport } from '../types';

import { useNotMeReports } from '../hooks';
import { MATCH_THRESHOLD, matchCloseness } from '../utils';

/**
 * Photos members said are not them. Nothing to decide: the photo already left
 * their photos. Each one is a face matching mistake, kept to tune the match
 * threshold.
 */
export function NotMeReportsSection() {
  const list = useNotMeReports();

  return (
    <div className="space-y-4">
      <p className="text-muted-foreground text-sm">
        Members said these photos are not them. Each photo already left their
        photos and went to whoever looks most like the face next. Distance is
        how close the match was: smaller is closer, and the match threshold is{' '}
        {MATCH_THRESHOLD}.
      </p>
      <Card className="border-border bg-card rounded-2xl border">
        <CardContent>
          {list.isPending ? (
            <p className="text-muted-foreground py-8 text-center text-sm">
              Loading…
            </p>
          ) : list.isError ? (
            <p className="text-destructive py-8 text-center text-sm">
              Unable to load the reports.
            </p>
          ) : list.reports.length === 0 ? (
            <p className="text-muted-foreground py-8 text-center text-sm">
              No reports. No member said a photo was not them.
            </p>
          ) : (
            <div className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                {list.reports.map((report) => (
                  <NotMeReportCard
                    key={`${report.photo_id}-${report.created_at}`}
                    report={report}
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
    </div>
  );
}

function NotMeReportCard({ report }: { report: NotMeReport }) {
  return (
    <article className="border-border flex flex-col overflow-hidden rounded-2xl border">
      <ReportedPhoto report={report} />
      <div className="flex flex-1 flex-col gap-1 p-4">
        <Link
          to="/multi/events/$eventId"
          params={{ eventId: report.event_id }}
          className="text-muted-foreground truncate text-xs underline-offset-2 hover:underline"
        >
          {report.event_name}
        </Link>
        <p className="text-sm font-medium">
          {report.member_name ?? 'A member'} said it is not them
        </p>
        <p className="text-muted-foreground text-xs">
          {report.kind === 'group' ? 'Group photo' : 'Photo of one face'}
          {' · '}
          {matchCloseness(report.distance)}
          {report.distance !== null ? (
            <span className="tabular-nums">
              {' '}
              ({report.distance.toFixed(2)})
            </span>
          ) : null}
        </p>
        <p className="text-muted-foreground mt-auto pt-2 text-xs">
          {new Date(report.created_at).toLocaleString()}
        </p>
      </div>
    </article>
  );
}

function ReportedPhoto({ report }: { report: NotMeReport }) {
  const [failed, setFailed] = useState(false);

  if (failed) {
    return (
      <div className="bg-muted text-muted-foreground flex aspect-[4/3] flex-col items-center justify-center gap-1 text-xs">
        <ImageOff className="size-5" />
        Unavailable
      </div>
    );
  }

  return (
    <a
      href={eventPhotoImageUrl(report.event_id, report.photo_id)}
      target="_blank"
      rel="noreferrer"
      aria-label={`Open the photo from ${report.event_name} full size`}
      className="bg-muted block aspect-[4/3]"
    >
      <img
        src={eventPhotoImageUrl(report.event_id, report.photo_id, 'medium')}
        alt=""
        loading="lazy"
        decoding="async"
        className="size-full object-contain"
        onError={() => setFailed(true)}
      />
    </a>
  );
}
