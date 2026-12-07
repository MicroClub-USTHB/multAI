import type { ReactNode } from 'react'

import { Mascot } from './brand/Mascot'

/** Friendly empty screen with the web mascot. */
export function EmptyState({
  action,
  children,
  title,
}: {
  action?: ReactNode
  children?: ReactNode
  title: string
}) {
  return (
    <div className="rise-in flex flex-col items-center px-6 py-12 text-center">
      <Mascot className="h-20 w-auto" />
      <p className="mt-5 text-lg font-semibold tracking-[-0.02em]">{title}</p>
      {children ? (
        <p className="text-muted-foreground mt-1.5 max-w-xs text-sm leading-relaxed">{children}</p>
      ) : null}
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  )
}
