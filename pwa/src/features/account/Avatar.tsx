import { useQuery } from '@tanstack/react-query'
import { clsx } from 'clsx'
import { useEffect, useState } from 'react'

import type { MeUser } from '../auth/api'

import { avatarQuery } from './api'

function useObjectUrl(blob: Blob | undefined): null | string {
  const [url, setUrl] = useState<null | string>(null)
  useEffect(() => {
    if (!blob) {
      setUrl(null)
      return
    }
    const next = URL.createObjectURL(blob)
    setUrl(next)
    return () => URL.revokeObjectURL(next)
  }, [blob])
  return url
}

/** Profile picture, or the first letter of the name or e-mail. */
export function Avatar({ className, user }: { className?: string; user: MeUser | null }) {
  const avatar = useQuery(avatarQuery(user?.avatar_url ?? null))
  const url = useObjectUrl(user?.avatar_url ? avatar.data : undefined)
  const initial = (user?.name || user?.email || '?').charAt(0).toUpperCase()

  return (
    <span
      className={clsx(
        'bg-secondary text-lavender flex shrink-0 items-center justify-center overflow-hidden rounded-full font-semibold',
        className,
      )}
    >
      {url ? <img alt="" className="size-full object-cover" src={url} /> : initial}
    </span>
  )
}
