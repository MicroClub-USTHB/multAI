import type { ReactNode } from 'react'

import { createPortal } from 'react-dom'

/**
 * Renders full-screen layers (viewer, scanner) at the end of <body>. Inside the
 * page they would sit under an animated (transformed) parent, which makes
 * `position: fixed` relative to that parent instead of the screen.
 */
export function Portal({ children }: { children: ReactNode }) {
  return createPortal(children, document.body)
}
