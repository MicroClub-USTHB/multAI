import { clsx } from 'clsx'
import { createContext, type ReactNode, use, useCallback, useRef, useState } from 'react'

/**
 * context.showErrorSnackBar / showSuccessSnackBar (core/extensions/snackbar_extensions.dart):
 * a floating SnackBar, 16px margin, radius 12, bodySmall text; error on colorScheme.error
 * with onError text, success on the primary color with white text. One at a time.
 */

type Snack = { id: number; kind: 'error' | 'success'; message: string }

type SnackbarApi = {
  showError: (message: string) => void
  showSuccess: (message: string) => void
}

const SnackbarContext = createContext<null | SnackbarApi>(null)

const DURATION_MS = 4000

export function SnackbarProvider({ children }: { children: ReactNode }) {
  const [snack, setSnack] = useState<null | Snack>(null)
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  const nextId = useRef(0)

  const show = useCallback((kind: Snack['kind'], message: string) => {
    clearTimeout(timer.current)
    nextId.current += 1
    setSnack({ id: nextId.current, kind, message })
    timer.current = setTimeout(() => setSnack(null), DURATION_MS)
  }, [])

  const api = useRef<SnackbarApi>({
    showError: (message) => show('error', message),
    showSuccess: (message) => show('success', message),
  })

  return (
    <SnackbarContext value={api.current}>
      {children}
      <div
        aria-live="polite"
        className="pb-safe pointer-events-none fixed inset-x-0 bottom-0 z-[60] mx-auto max-w-[480px] p-4"
      >
        {snack ? (
          <div
            className={clsx(
              't-body-small pointer-events-auto rounded-md px-4 py-3.5 shadow-lg',
              snack.kind === 'error' ? 'bg-error text-on-error' : 'bg-primary-accent text-white',
            )}
            key={snack.id}
            role={snack.kind === 'error' ? 'alert' : 'status'}
            style={{ animation: 'snack-in 250ms cubic-bezier(0.215, 0.61, 0.355, 1)' }}
          >
            {snack.message}
          </div>
        ) : null}
      </div>
    </SnackbarContext>
  )
}

export function useSnackbar(): SnackbarApi {
  const api = use(SnackbarContext)
  if (!api) throw new Error('useSnackbar must be used inside <SnackbarProvider>')
  return api
}
