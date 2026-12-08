import { env } from '@/env';
import { mcButtonVariants, McidMark, mcidButtonVariants } from '@/shared/ui';
import { cn } from '@/shared/utils/helpers';

export function LoginForm({
  className,
  ...props
}: React.ComponentProps<'div'>) {
  const apiBase = (env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '');
  const mcdiLoginUrl = `${apiBase}/admin/auth/mcdi/login`;

  return (
    <div className={cn('flex flex-col', className)} {...props}>
      <h2 className='text-[2rem] font-semibold leading-tight tracking-[-0.03em]'>
        Sign in
      </h2>
      <p className='mt-2 text-[15px] leading-relaxed text-[#000350]/60'>
        Use your MicroClub Digital Identity to continue.
      </p>

      {/* McMcidButton's styles on a real <a>: it navigates, so it must be announced as a link.
          Rendering McMcidButton itself as an <a> (render + nativeButton={false}) gives it role="button". */}
      <a
        href={mcdiLoginUrl}
        data-slot='mcid-button'
        className={cn(
          mcButtonVariants({ size: 'lg', icon: 'leading' }),
          mcidButtonVariants(),
          'mt-8 min-h-12 w-full',
        )}
      >
        <span
          data-slot='leading-icon'
          className='size-4 shrink-0 [&_svg]:size-full'
        >
          <McidMark />
        </span>
        Continue with MCID
      </a>

      <div className='my-7 h-px bg-[#0006B1]/10' />

      <dl className='space-y-3 text-sm'>
        <div className='flex justify-between gap-4'>
          <dt className='text-[#000350]/50'>Access</dt>
          <dd className='font-medium'>Admin, Multi, Team lead</dd>
        </div>
        <div className='flex justify-between gap-4'>
          <dt className='text-[#000350]/50'>You'll be sent to</dt>
          <dd className='font-medium'>MCDI, then back here</dd>
        </div>
      </dl>
    </div>
  );
}
