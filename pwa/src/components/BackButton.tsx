import { Link, useCanGoBack, useRouter } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'

const CLASS =
  'text-muted-foreground hover:text-foreground hover:bg-accent -ml-2 inline-flex items-center gap-1.5 rounded-md px-2 py-1.5 text-sm font-medium transition-colors'

/** Goes back to the previous screen, or to `fallback` when the page was opened directly. */
export function BackButton({ fallback, label }: { fallback: '/' | '/events'; label: string }) {
  const router = useRouter()
  const canGoBack = useCanGoBack()
  return (
    <div className="py-4">
      {canGoBack ? (
        <button className={CLASS} onClick={() => router.history.back()} type="button">
          <ArrowLeft className="size-4" />
          {label}
        </button>
      ) : (
        <Link className={CLASS} to={fallback}>
          <ArrowLeft className="size-4" />
          {label}
        </Link>
      )}
    </div>
  )
}
