import { Card, CardContent } from '@/shared/ui';

import { useProcessingProgress } from '../hooks';
import { eventPhase, formatCount, formatFinishTime, percent } from '../utils';
import { PhaseBadge } from './phase-badge';
import { ProgressBar } from './progress-bar';

/** One event's import and face analysis, on the event page. */
export function EventProcessing({ eventId }: { eventId: string }) {
  const { data, canSee } = useProcessingProgress();
  const event = data?.events.find((item) => item.event_id === eventId);
  if (!canSee || !data || !event) return null;

  const phase = eventPhase(event, data.rate_per_minute);
  const rate = data.rate_per_minute;

  return (
    <Card className="border-border bg-card rounded-2xl border py-0">
      <CardContent className="space-y-3 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <h2 className="text-sm font-semibold">Face analysis</h2>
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
          <span>{formatCount(event.faces)} faces found</span>
          {event.failed > 0 ? (
            <span className="text-red-700 dark:text-red-300">
              {formatCount(event.failed)} failed
            </span>
          ) : null}
          {phase === 'analysing' && rate > 0 ? (
            <span className="text-foreground">
              done around{' '}
              {formatFinishTime(
                new Date(data.generated_at),
                event.waiting / rate,
              )}
            </span>
          ) : null}
          {phase === 'queued' ? (
            <span>starts after the photos ahead of it in the queue</span>
          ) : null}
        </p>
      </CardContent>
    </Card>
  );
}
