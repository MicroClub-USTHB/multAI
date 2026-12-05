import { useEffect, useRef, useState } from 'react'

/** True once the element has come near the viewport (and stays true). */
export function useOnScreen<T extends Element>(
  rootMargin = '400px 0px',
): [React.RefObject<null | T>, boolean] {
  const ref = useRef<T>(null)
  const [seen, setSeen] = useState(false)
  useEffect(() => {
    const node = ref.current
    if (!node || seen) return
    if (typeof IntersectionObserver === 'undefined') {
      setSeen(true)
      return
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setSeen(true)
          observer.disconnect()
        }
      },
      { rootMargin },
    )
    observer.observe(node)
    return () => observer.disconnect()
  }, [rootMargin, seen])
  return [ref, seen]
}
