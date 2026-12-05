import { LogOut } from 'lucide-react'

import { PageHeader } from '../../components/AppShell'
import { Button } from '../../components/ui'
import { useSession } from '../auth/session'

/** Account tab. Profile, theme and sessions come in part 4; sign-out is here already. */
export function AccountPage() {
  const { me, signOut } = useSession()
  const initial = (me?.name ?? me?.email ?? '?').charAt(0).toUpperCase()

  return (
    <>
      <PageHeader title="Account" />
      <div className="rise-in space-y-4 px-6 pb-6">
        <section className="bg-card border-border flex items-center gap-4 rounded-2xl border p-4">
          <span className="bg-secondary text-lavender flex size-12 shrink-0 items-center justify-center rounded-full text-lg font-semibold">
            {initial}
          </span>
          <div className="min-w-0">
            {me?.name ? <p className="truncate font-semibold">{me.name}</p> : null}
            <p className="text-muted-foreground truncate text-sm">{me?.email}</p>
          </div>
        </section>
        <Button className="w-full" onClick={() => void signOut()} variant="outline">
          <LogOut className="size-4" />
          Sign out
        </Button>
      </div>
    </>
  )
}
