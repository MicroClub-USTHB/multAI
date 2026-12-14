import { createFileRoute } from '@tanstack/react-router';
import { useState } from 'react';
import { z } from 'zod';

import { PageHeader } from '@/components/PageHeader';
import { DriveImportCard } from '@/features/multi/drive-import/components/drive-import-card';
import { EventLogoStep } from '@/features/multi/events/components/event-logo-step';
import { useMultiEventsQuery } from '@/features/multi/events/hooks';
import { EventPicker } from '@/features/multi/media-upload/components/event-picker';
import { UploadDropzone } from '@/features/multi/media-upload/components/upload-dropzone';
import { UploadList } from '@/features/multi/media-upload/components/upload-list';
import { UploadSummary } from '@/features/multi/media-upload/components/upload-summary';
import { useBulkUpload } from '@/features/multi/media-upload/hooks';

export const Route = createFileRoute('/multi/upload')({
  component: RouteComponent,
  validateSearch: z.object({ event: z.string().optional() }),
});

function RouteComponent() {
  const { event } = Route.useSearch();
  const [eventId, setEventId] = useState<string | null>(event ?? null);
  // Events whose logo step is done in this visit (saved, or the server can't store logos yet).
  const [logoDone, setLogoDone] = useState<Set<string>>(new Set());
  const { data: events } = useMultiEventsQuery();
  const selected = events?.find((e) => e.id === eventId) ?? null;
  const logoReady = Boolean(selected && (selected.logoUrl || logoDone.has(selected.id)));
  const {
    items,
    stats,
    isPaused,
    addFiles,
    retryOne,
    retryFailed,
    pauseAll,
    continueAll,
    removeItem,
  } = useBulkUpload(eventId);

  return (
    <div className="space-y-8 p-4 md:p-6">
      <PageHeader
        eyebrow="Staff dashboard"
        title="Upload photos"
        description="Choose the event, then drag in as many photos as you need. Uploads continue in the background."
      />

      <DriveImportCard />

      <section className="space-y-3">
        <h2 className="text-muted-foreground text-xs font-semibold tracking-[0.14em] uppercase">
          1 · Choose an event
        </h2>
        <EventPicker value={eventId} onChange={setEventId} />
      </section>

      {selected ? (
        <section className="space-y-3">
          <h2 className="text-muted-foreground text-xs font-semibold tracking-[0.14em] uppercase">
            2 · Event logo
          </h2>
          <EventLogoStep
            event={selected}
            key={selected.id}
            onReady={() => setLogoDone((done) => new Set(done).add(selected.id))}
          />
        </section>
      ) : null}

      <section className="space-y-3">
        <h2 className="text-muted-foreground text-xs font-semibold tracking-[0.14em] uppercase">
          3 · Add photos
        </h2>
        {!eventId || !logoReady ? (
          <div className="border-border text-muted-foreground rounded-lg border border-dashed p-8 text-center text-sm">
            {!eventId ? 'Pick an event above to start uploading.' : 'Add the event logo above first.'}
          </div>
        ) : (
          <>
            <UploadDropzone onFilesSelected={addFiles} />
            <UploadSummary
              stats={stats}
              isPaused={isPaused}
              onRetryFailed={() => void retryFailed()}
              onPauseAll={pauseAll}
              onContinueAll={continueAll}
            />
            <UploadList items={items} onRetry={retryOne} onRemove={removeItem} />
          </>
        )}
      </section>
    </div>
  );
}
