import { Mascot } from '@/components/Mascot';
import { cn } from '@/shared/utils/helpers';

interface BrandSplashProps {
  /** Spoken to screen readers only; the screen shows the animation, not text. */
  label?: string;
  className?: string;
}

/**
 * Full-screen splash, the same as the member PWA: the Figma mascot hops over
 * its shadow on the lavender gradient. Still under reduced motion.
 */
export function BrandSplash({ label = 'Loading', className }: BrandSplashProps) {
  return (
    <div
      role='status'
      aria-live='polite'
      className={cn(
        'flex min-h-screen flex-col items-center justify-center gap-8 bg-gradient-to-b from-secondary to-background',
        className,
      )}
    >
      <span className='sr-only'>{label}</span>
      <div aria-hidden className='flex flex-col items-center'>
        <div className='splash-hop'>
          <Mascot className='h-36 w-auto' float={false} />
        </div>
        <div className='splash-shadow' />
      </div>
      <p aria-hidden className='splash-word text-2xl font-semibold text-primary'>
        MultiAi
      </p>
    </div>
  );
}
