import { CircleAlert, CircleCheck } from 'lucide-react';
import { useState } from 'react';

import { Button } from '@/shared/ui';

import type { MultiEvent } from '../types';

import { useUploadEventLogoMutation } from '../hooks';
import { EventLogoField, type EventLogoValue } from './event-logo-field';

/**
 * Mandatory, once per event: before its first photos, an event needs its logo.
 * Shows the saved logo when there is one. `onReady` fires once the logo is
 * saved (or when the backend cannot store logos yet, issue #143).
 */
export function EventLogoStep({
  event,
  onReady,
}: {
  event: MultiEvent;
  onReady: () => void;
}) {
  const [value, setValue] = useState<EventLogoValue | null>(null);
  const [unsupported, setUnsupported] = useState(false);
  const save = useUploadEventLogoMutation();

  if (event.logoUrl) {
    return (
      <div className='border-border bg-card flex items-center gap-3 rounded-lg border p-3'>
        <span
          className='flex size-12 items-center justify-center overflow-hidden rounded-md border'
          style={{ background: `color-mix(in srgb, ${event.logoColor ?? '#0006B1'} 14%, white)` }}
        >
          <img alt='' className='max-h-9 max-w-9 object-contain' src={event.logoUrl} />
        </span>
        <p className='flex-1 text-sm font-medium'>{event.name} has its logo.</p>
        <CircleCheck className='size-5 text-success' />
      </div>
    );
  }

  return (
    <div className='space-y-3'>
      <p className='text-muted-foreground text-sm'>
        <span className='text-foreground font-medium'>{event.name}</span> has no logo yet. Add it
        once: members see it on the event and its main colour tints the event folder.
      </p>
      <EventLogoField onChange={setValue} value={value} />
      {unsupported ? (
        <p className='text-warning flex items-center gap-2 text-sm'>
          <CircleAlert className='size-4' />
          The server can’t store logos yet. You can upload photos now; add the logo again later.
        </p>
      ) : null}
      {save.isError ? <p className='text-destructive text-sm'>{save.error.message}</p> : null}
      <Button
        disabled={!value || save.isPending}
        onClick={() =>
          value &&
          save.mutate(
            { color: value.color, eventId: event.id, file: value.file },
            {
              onSuccess: (saved) => {
                if (!saved) setUnsupported(true);
                onReady();
              },
            },
          )
        }
      >
        {save.isPending ? 'Saving…' : 'Save logo and continue'}
      </Button>
    </div>
  );
}
