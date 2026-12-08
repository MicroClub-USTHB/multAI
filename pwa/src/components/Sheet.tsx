import { type ReactNode, useEffect, useId } from 'react'

import { Portal } from './Portal'

/**
 * Figma bottom sheet (event page "Sort by", account "Edit profile"): a grab
 * handle, a title, the content and a footer. On wide screens it is a centred
 * card. Escape and a tap outside close it.
 */
export function Sheet({
  children,
  description,
  footer,
  onClose,
  title,
}: {
  children: ReactNode
  description?: ReactNode
  footer?: ReactNode
  onClose: () => void
  title: string
}) {
  const titleId = useId()

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      window.removeEventListener('keydown', onKey)
      document.body.style.overflow = overflow
    }
  }, [onClose])

  return (
    <Portal>
      <div className="fixed inset-0 z-50 flex items-end justify-center md:items-center md:p-6">
        <div
          aria-hidden
          className="absolute inset-0 animate-[fade-in_200ms_ease-out] bg-[#000350]/30 backdrop-blur-[4px]"
          onClick={onClose}
        />
        <div
          aria-labelledby={titleId}
          aria-modal
          className="bg-card border-border pb-safe relative max-h-[85dvh] w-full animate-[sheet-up_320ms_cubic-bezier(0.16,1,0.3,1)] overflow-y-auto rounded-t-2xl border-t px-2 shadow-md md:max-w-md md:animate-[dialog-in_240ms_cubic-bezier(0.2,0.8,0.2,1)] md:rounded-2xl md:border md:pb-0"
          role="dialog"
        >
          <div
            aria-hidden
            className="bg-muted-foreground/60 mx-auto mt-4 h-1 w-14 rounded-full md:hidden"
          />
          <div className="px-2 pt-6 pb-2">
            <h2 className="text-foreground font-sans text-lg font-semibold" id={titleId}>
              {title}
            </h2>
            {description ? (
              <p className="text-muted-foreground mt-1 text-sm">{description}</p>
            ) : null}
          </div>
          <div className="px-2 py-2">{children}</div>
          {footer ? <div className="px-2 pt-4 pb-6">{footer}</div> : null}
        </div>
      </div>
    </Portal>
  )
}
