import type { LucideIcon } from 'lucide-react'

import { clsx } from 'clsx'
import { type ReactNode, useEffect, useId, useRef } from 'react'

import { Portal } from './Portal'

/**
 * Figma "Alert Dialog": a white card over a blurred primary veil, an optional
 * icon before the title, then text and the actions side by side. Escape and a
 * tap outside close it; focus moves into it and back to where it was.
 */
export function Dialog({
  children,
  description,
  footer,
  icon: Icon,
  onClose,
  title,
  tone = 'default',
}: {
  children?: ReactNode
  description?: ReactNode
  footer: ReactNode
  icon?: LucideIcon
  onClose: () => void
  title: string
  tone?: 'default' | 'destructive' | 'success'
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
      <div className="fixed inset-0 z-50 flex items-center justify-center p-6">
        <div
          aria-hidden
          className="absolute inset-0 animate-[fade-in_200ms_ease-out] bg-[#000350]/35 backdrop-blur-[6px]"
          onClick={onClose}
        />
        <div
          aria-describedby={description ? descriptionId : undefined}
          aria-labelledby={titleId}
          aria-modal
          className="bg-card border-border relative max-h-full w-full max-w-[375px] animate-[dialog-in_240ms_cubic-bezier(0.2,0.8,0.2,1)] overflow-y-auto rounded-lg border p-4 shadow-md"
          ref={panel}
          role="dialog"
        >
          <h2
            className="text-foreground flex items-center gap-2 font-sans text-base font-semibold"
            id={titleId}
          >
            {Icon ? (
              <Icon
                aria-hidden
                className={clsx(
                  'size-5 shrink-0',
                  tone === 'success' && 'text-success',
                  tone === 'destructive' && 'text-destructive',
                )}
              />
            ) : null}
            {title}
          </h2>
          {description ? (
            <p className="text-muted-foreground mt-2 text-sm" id={descriptionId}>
              {description}
            </p>
          ) : null}
          {children ? <div className="mt-4">{children}</div> : null}
          <div className="mt-4 flex gap-2 *:flex-1">{footer}</div>
        </div>
      </div>
    </Portal>
  )
}
