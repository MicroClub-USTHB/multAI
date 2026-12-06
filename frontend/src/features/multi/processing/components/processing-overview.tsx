import { Link } from '@tanstack/react-router';
import {
  ArrowRight,
  Images,
  RefreshCw,
  ScanFace,
  TriangleAlert,
  Users,
} from 'lucide-react';
import { useEffect, useState } from 'react';

import { Button, Card, CardContent, Skeleton } from '@/shared/ui';
import { cn } from '@/shared/utils/helpers';

import type { EventProcessing, ProcessingProgress } from '../types';

import { useProcessingProgress } from '../hooks';
import {
  eventPhase,
  formatAgo,
  formatCount,
  formatDuration,
  formatFinishTime,
  overallPhase,
  percent,
} from '../utils';
import { PhaseBadge } from './phase-badge';
import { ProgressBar } from './progress-bar';

const CARD =
  'border-border rounded-2xl border bg-card shadow-[0_1px_0_rgba(0,1,44,0.04),0_24px_48px_-28px_rgba(0,1,44,0.28)]';

/** Live progress of the face analysis, for admins and multimedia team leads. */
export function ProcessingOverview() {
  const query = useProcessingProgress();
  if (!query.canSee) return null;

  return (
    <Card className={`${CARD} py-0`} aria-live="polite">
      <CardContent className="space-y-6 p-5 md:p-6">
        <Header
          progress={query.data}
          updatedAt={query.dataUpdatedAt}
          fetching={query.isFetching}
        />
        {query.isLoading ? (
          <Loading />
        ) : query.isError || !query.data ? (
          <LoadError onRetry={() => void query.refetch()} />
        ) : query.data.events.length === 0 ? (
          <p className="text-muted-foreground text-sm">
            No photos imported yet. Import a Drive folder to an event and its
            progress shows here.
          </p>
        ) : (
          <Body progress={query.data} />
        )}
      </CardContent>
    </Card>
  );
}

function Header({
  progress,
  updatedAt,
  fetching,
}: {
  progress?: ProcessingProgress;
  updatedAt: number;
  fetching: boolean;
}) {
  const now = useNow(5_000);
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div className="flex items-center gap-3">
        <div className="grid size-10 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-[#8E94E8] to-[#5B63E8] text-white">
          <ScanFace className="size-5" />
        </div>
        <div>
          <h2 className="text-base font-semibold tracking-[-0.01em]">
            Photo processing
          </h2>
          <p className="text-muted-foreground text-sm">
            Imported photos and the face analysis, live.
          </p>
        </div>
      </div>
      {progress ? (
        <div className="flex items-center gap-2">
          <PhaseBadge phase={overallPhase(progress)} />
          <span className="text-muted-foreground inline-flex items-center gap-1 text-xs tabular-nums">
            <RefreshCw
              className={cn(
                'size-3',
                fetching && 'animate-spin motion-reduce:animate-none',
              )}
            />
            {formatAgo(updatedAt, now)}
          </span>
        </div>
      ) : null}
    </div>
  );
}

function Body({ progress }: { progress: ProcessingProgress }) {
  const { totals, rate_per_minute: rate } = progress;
  const phase = overallPhase(progress);
  const done = percent(totals.analysed, totals.to_analyse);

  return (
    <>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end">
        <div className="min-w-0 space-y-3">
          <div className="flex flex-wrap items-baseline gap-x-2">
            <span className="text-4xl font-semibold tracking-[-0.035em] tabular-nums">
              {formatCount(totals.analysed)}
            </span>
            <span className="text-muted-foreground text-sm tabular-nums">
              of {formatCount(totals.to_analyse)} photos analysed ·{' '}
              {Math.floor(done)}%
            </span>
          </div>
          <ProgressBar
            analysed={totals.analysed}
            failed={totals.failed}
            total={totals.to_analyse}
            live={phase === 'analysing'}
            className="h-3"
            label="Photos analysed, all events"
          />
        </div>
        <Forecast progress={progress} />
      </div>

      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Metric
          icon={Images}
          label="Imported"
          value={totals.imported}
          hint={
            totals.to_import > 0
              ? `${formatCount(totals.to_import)} still copying`
              : undefined
          }
        />
        <Metric
          icon={RefreshCw}
          label="Waiting"
          value={totals.waiting}
          hint={rate > 0 ? `${formatRate(rate)} photos/min` : undefined}
        />
        <Metric icon={Users} label="Faces found" value={totals.faces} />
        <Metric
          icon={TriangleAlert}
          label="Failed"
          value={totals.failed}
          tone={totals.failed > 0 ? 'danger' : undefined}
        />
      </dl>

      <div>
        <h3 className="text-muted-foreground mb-1 text-xs font-semibold tracking-[0.14em] uppercase">
          By event
        </h3>
        <ul className="divide-border divide-y">
          {progress.events.map((event) => (
            <EventRow
              key={event.event_id}
              event={event}
              rate={rate}
              generatedAt={progress.generated_at}
            />
          ))}
        </ul>
      </div>

      {progress.import_requests_awaiting_review > 0 ? (
        <Link
          to="/multi/requests"
          className="group flex items-center justify-between gap-3 rounded-xl bg-[#5B63E8]/8 px-4 py-3 text-sm transition-colors hover:bg-[#5B63E8]/14 dark:bg-[#5B63E8]/15"
        >
          <span>
            <span className="font-semibold tabular-nums">
              {progress.import_requests_awaiting_review}
            </span>{' '}
            {progress.import_requests_awaiting_review === 1
              ? 'import is'
              : 'imports are'}{' '}
            waiting for review before they are copied.
          </span>
          <ArrowRight className="size-4 shrink-0 transition-transform group-hover:translate-x-0.5" />
        </Link>
      ) : null}
    </>
  );
}

function Forecast({ progress }: { progress: ProcessingProgress }) {
  const {
    totals,
    rate_per_minute: rate,
    remaining_minutes: remaining,
  } = progress;
  const box = 'rounded-xl px-4 py-3 lg:min-w-60 lg:text-right';

  if (totals.waiting === 0) {
    return (
      <div className={cn(box, 'bg-emerald-50 dark:bg-emerald-400/10')}>
        <p className="text-sm font-semibold text-emerald-900 dark:text-emerald-200">
          Every photo is analysed
        </p>
        <p className="text-muted-foreground text-xs">
          New imports start on their own.
        </p>
      </div>
    );
  }
  if (remaining === null) {
    return (
      <div className={cn(box, 'bg-amber-50 dark:bg-amber-400/10')}>
        <p className="text-sm font-semibold text-amber-900 dark:text-amber-200">
          No photo analysed in the last 10 minutes
        </p>
        <p className="text-muted-foreground text-xs">
          {formatCount(totals.waiting)} waiting. If this lasts, check the photo
          worker.
        </p>
      </div>
    );
  }
  return (
    <div
      className={cn(
        box,
        'bg-[#00012C] text-[#D9DDFF] dark:bg-[#D9DDFF] dark:text-[#00012C]',
      )}
    >
      <p className="text-xs opacity-70">Done around</p>
      <p className="text-2xl font-semibold tracking-[-0.02em] tabular-nums">
        {formatFinishTime(new Date(progress.generated_at), remaining)}
      </p>
      <p className="text-xs tabular-nums opacity-70">
        in {formatDuration(remaining)} · {formatRate(rate)} photos/min
      </p>
    </div>
  );
}

function Metric({
  icon: Icon,
  label,
  value,
  hint,
  tone,
}: {
  icon: typeof Images;
  label: string;
  value: number;
  hint?: string;
  tone?: 'danger';
}) {
  return (
    <div
      className={cn(
        'bg-muted/50 rounded-xl px-4 py-3',
        tone === 'danger' && 'bg-red-50 dark:bg-red-400/10',
      )}
    >
      <dt className="text-muted-foreground flex items-center gap-1.5 text-xs">
        <Icon className="size-3.5" aria-hidden />
        {label}
      </dt>
      <dd
        className={cn(
          'mt-1 text-xl font-semibold tracking-[-0.02em] tabular-nums',
          tone === 'danger' && 'text-red-700 dark:text-red-300',
        )}
      >
        {formatCount(value)}
      </dd>
      {hint ? (
        <dd className="text-muted-foreground text-xs tabular-nums">{hint}</dd>
      ) : null}
    </div>
  );
}

function EventRow({
  event,
  rate,
  generatedAt,
}: {
  event: EventProcessing;
  rate: number;
  generatedAt: string;
}) {
  const phase = eventPhase(event, rate);
  return (
    <li className="space-y-2 py-4 first:pt-3 last:pb-0">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5">
        <div className="flex min-w-0 items-center gap-2.5">
          <Link
            to="/multi/events/$eventId"
            params={{ eventId: event.event_id }}
            className="truncate font-medium hover:underline"
          >
            {event.name}
          </Link>
          <PhaseBadge phase={phase} />
        </div>
        <span className="text-muted-foreground text-sm tabular-nums">
          <span className="text-foreground font-medium">
            {formatCount(event.analysed)}
          </span>{' '}
          / {formatCount(event.to_analyse)} ·{' '}
          {Math.floor(percent(event.analysed, event.to_analyse))}%
        </span>
      </div>
      <ProgressBar
        analysed={event.analysed}
        failed={event.failed}
        total={event.to_analyse}
        live={phase === 'analysing'}
        label={`Photos analysed, ${event.name}`}
      />
      <p className="text-muted-foreground flex flex-wrap gap-x-3 gap-y-0.5 text-xs tabular-nums">
        <span>{formatCount(event.imported)} imported</span>
        {event.to_import > 0 ? (
          <span>{formatCount(event.to_import)} still copying</span>
        ) : null}
        {event.waiting > 0 ? (
          <span>{formatCount(event.waiting)} waiting</span>
        ) : null}
        <span>{formatCount(event.faces)} faces</span>
        {event.failed > 0 ? (
          <span className="text-red-700 dark:text-red-300">
            {formatCount(event.failed)} failed
          </span>
        ) : null}
        {event.rejected > 0 ? (
          <span>{formatCount(event.rejected)} rejected</span>
        ) : null}
        {phase === 'analysing' && rate > 0 ? (
          <span className="text-foreground">
            done around{' '}
            {formatFinishTime(new Date(generatedAt), event.waiting / rate)}
          </span>
        ) : null}
      </p>
    </li>
  );
}

function Loading() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-12 w-2/3 rounded-xl" />
      <Skeleton className="h-3 w-full rounded-full" />
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {Array.from({ length: 4 }, (_, index) => (
          <Skeleton key={index} className="h-20 rounded-xl" />
        ))}
      </div>
    </div>
  );
}

function LoadError({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-red-50 px-4 py-3 text-sm dark:bg-red-400/10">
      <span className="text-red-800 dark:text-red-200">
        The progress could not be loaded.
      </span>
      <Button variant="outline" size="sm" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}

const formatRate = (rate: number) =>
  (rate >= 10 ? Math.round(rate) : rate.toFixed(1)).toString();

/** The current time, ticking, so "x s ago" stays true between refreshes. */
function useNow(intervalMs: number) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), intervalMs);
    return () => window.clearInterval(timer);
  }, [intervalMs]);
  return now;
}
