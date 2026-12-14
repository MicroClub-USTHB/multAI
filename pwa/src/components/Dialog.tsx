import { type ReactNode, useEffect, useId, useRef } from 'react'

import { Portal } from './Portal'

/**
 * Centered modal (AlertDialog of the web): title, text and actions. Escape and
 * a tap outside close it; focus moves into it and back to where it was.
 */
export function Dialog({
  children,
  description,
  footer,
  onClose,
  title,
}: {
  children?: ReactNode
  description?: ReactNode
  footer: ReactNode
  onClose: () => void
  title: string
}) {
  const panel = useRef<HTMLDivElement>(null)
  const titleId = useId()
  const descriptionId = useId()

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null
    const first = panel.current?.querySelector<HTMLElement>('input, button:not([disabled])')
    first?.focus()
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      window.removeEventListener('keydown', onKey)
      document.body.style.overflow = overflow
      previous?.focus()
    }
  }, [onClose])

  return (
    <Portal>
      <div className="fixed inset-0 z-50 flex items-end justify-center p-4 sm:items-center">
        <div
          aria-hidden
          className="absolute inset-0 animate-[fade-in_150ms_ease-out] bg-black/60 backdrop-blur-[2px]"
          onClick={onClose}
        />
        <div
          aria-describedby={description ? descriptionId : undefined}
          aria-labelledby={titleId}
          aria-modal
          className="bg-card border-border pb-safe relative max-h-full w-full max-w-sm animate-[rise-in_200ms_ease-out] overflow-y-auto rounded-2xl border p-5 shadow-2xl"
          ref={panel}
          role="dialog"
        >
          <h2 className="text-lg font-semibold tracking-[-0.01em]" id={titleId}>
            {title}
          </h2>
          {description ? (
            <p className="text-muted-foreground mt-1.5 text-sm leading-relaxed" id={descriptionId}>
              {description}
            </p>
          ) : null}
          {children ? <div className="mt-4">{children}</div> : null}
          <div className="mt-5 grid grid-cols-2 gap-2">{footer}</div>
        </div>
      </div>
    </Portal>
  )
}
