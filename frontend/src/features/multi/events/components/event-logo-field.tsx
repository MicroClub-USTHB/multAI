import { ImageUp, Palette, X } from 'lucide-react';
import { useEffect, useId, useState } from 'react';

import { cn } from '@/shared/utils/helpers';

import { logoColors } from '../utils/logo-colors';

export interface EventLogoValue {
  color: string;
  file: File;
}

// The server takes PNG, JPEG and WebP only (no SVG: it can carry scripts).
const ACCEPT = 'image/png,image/jpeg,image/webp';
const MAX_BYTES = 2 * 1024 * 1024;

/**
 * Event logo picker: drop or choose an image, see it, and pick its main colour
 * among the colours read from it (the first is preselected). The member app
 * tints the event folder glass with that colour.
 */
export function EventLogoField({
  onChange,
  value,
}: {
  onChange: (value: EventLogoValue | null) => void;
  value: EventLogoValue | null;
}) {
  const id = useId();
  const [colors, setColors] = useState<string[]>([]);
  const [preview, setPreview] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);

  useEffect(() => {
    if (!value) {
      setPreview(null);
      return;
    }
    const url = URL.createObjectURL(value.file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [value?.file]);

  const pick = async (file: File | undefined) => {
    setError(null);
    if (!file) return;
    if (!ACCEPT.split(',').includes(file.type)) {
      setError('Use a PNG, JPG or WebP image.');
      return;
    }
    if (file.size > MAX_BYTES) {
      setError('The logo must be under 2 MB.');
      return;
    }
    try {
      const found = await logoColors(file);
      const palette = found.length ? found : ['#0006B1'];
      setColors(palette);
      onChange({ color: palette[0], file });
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <div className='space-y-3'>
      {value && preview ? (
        <div className='border-border bg-card flex items-center gap-4 rounded-lg border p-3'>
          <span
            className='flex size-16 shrink-0 items-center justify-center overflow-hidden rounded-md border'
            style={{ background: `color-mix(in srgb, ${value.color} 14%, white)` }}
          >
            <img alt='Event logo' className='max-h-12 max-w-12 object-contain' src={preview} />
          </span>
          <div className='min-w-0 flex-1'>
            <p className='truncate text-sm font-medium'>{value.file.name}</p>
            <p className='text-muted-foreground mt-0.5 flex items-center gap-1.5 text-xs'>
              <Palette className='size-3.5' />
              Main colour
            </p>
            <div className='mt-1.5 flex flex-wrap gap-1.5' role='radiogroup' aria-label='Main colour'>
              {colors.map((color) => (
                <button
                  aria-checked={value.color === color}
                  aria-label={color}
                  className={cn(
                    'size-7 rounded-full border-2 transition-transform hover:scale-110',
                    value.color === color ? 'border-foreground scale-110' : 'border-white shadow-xs',
                  )}
                  key={color}
                  onClick={() => onChange({ ...value, color })}
                  role='radio'
                  style={{ background: color }}
                  title={color}
                  type='button'
                />
              ))}
            </div>
          </div>
          <button
            aria-label='Remove logo'
            className='text-muted-foreground hover:bg-muted rounded-full p-1.5'
            onClick={() => onChange(null)}
            type='button'
          >
            <X className='size-4' />
          </button>
        </div>
      ) : (
        <label
          className={cn(
            'border-ring bg-muted hover:border-primary/50 flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border border-dashed px-4 py-8 text-center transition-colors',
            dragging && 'border-primary bg-secondary',
          )}
          htmlFor={id}
          onDragLeave={() => setDragging(false)}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            void pick(e.dataTransfer.files[0]);
          }}
        >
          <span className='bg-secondary text-primary flex size-10 items-center justify-center rounded-full'>
            <ImageUp className='size-5' />
          </span>
          <span className='text-sm font-medium'>Drop the event logo here, or click to choose</span>
          <span className='text-muted-foreground text-xs'>PNG, JPG or WebP · under 2 MB · transparent background works best</span>
          <input
            accept={ACCEPT}
            className='sr-only'
            id={id}
            onChange={(e) => {
              void pick(e.target.files?.[0]);
              e.target.value = '';
            }}
            type='file'
          />
        </label>
      )}
      {error ? <p className='text-destructive text-sm'>{error}</p> : null}
    </div>
  );
}
