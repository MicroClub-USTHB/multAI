import { Icon } from '../../components/icons'
import { InstallHint } from '../../components/InstallHint'
import { useSession } from '../auth/session'

/**
 * Temporary landing page once the member is signed in and enrolled. In the
 * Flutter app this is the events tab, which comes with part 2 of the PWA.
 */
export function HomePage() {
  const { me, signOut } = useSession()

  return (
    <div className="bg-background pt-safe pb-safe flex min-h-dvh flex-col items-center justify-center px-[var(--hpad)] text-center">
      <div className="bg-success/15 text-success flex size-20 items-center justify-center rounded-full">
        <Icon name="checkCircle" size={48} />
      </div>
      <h1 className="t-headline-medium text-primary-text mt-6 font-bold">You&apos;re all set.</h1>
      <p className="t-body-small text-secondary-text mt-2">
        {me?.email} — your events and photos will appear here.
      </p>
      <button
        className="t-body-small text-primary-accent mt-8 font-semibold"
        onClick={() => void signOut()}
        type="button"
      >
        Sign Out
      </button>
      <InstallHint />
    </div>
  )
}
