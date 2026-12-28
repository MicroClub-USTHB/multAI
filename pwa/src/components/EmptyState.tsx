import type { ReactNode } from 'react'

import { Mascot } from './brand/Mascot'

/** Figma empty state (event page): the sad mascot, a muted line and an action. */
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
      <Mascot className="h-[72px] w-auto" mood="sad" />
      <p className="text-muted-foreground mt-5 text-sm">{title}</p>
      {children ? (
        <p className="text-muted-foreground mt-1.5 max-w-xs text-sm leading-relaxed">{children}</p>
      ) : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  )
}
