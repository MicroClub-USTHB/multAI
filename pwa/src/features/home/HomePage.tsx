import { CircleCheck } from 'lucide-react'

import { InstallHint } from '../../components/InstallHint'
import { Button } from '../../components/ui'
import { useSession } from '../auth/session'

/**
 * Landing page once the member is signed in and enrolled. It stands in for the
 * gallery and the tab bar, which come in the next parts of the PWA.
 */
export function HomePage() {
  const { me, signOut } = useSession()

  return (
    <div className="pt-safe pb-safe mx-auto flex min-h-dvh max-w-md flex-col items-center justify-center gap-4 px-6 text-center">
      <div className="bg-success/10 text-success flex size-16 items-center justify-center rounded-3xl">
        <CircleCheck className="size-8" />
      </div>
      <h1 className="text-2xl font-bold">Tout est prêt{me?.name ? `, ${me.name}` : ''} !</h1>
      <p className="text-muted text-sm">
        Ton compte ({me?.email}) et ton visage sont enregistrés. Tes photos des événements
        apparaîtront bientôt ici.
      </p>
      <Button className="mt-4" onClick={() => void signOut()} variant="secondary">
        Se déconnecter
      </Button>
      <InstallHint />
    </div>
  )
}
