import { useQuery } from '@tanstack/react-query'
import { clsx } from 'clsx'
import { useEffect, useState } from 'react'

import type { MeUser } from '../auth/api'

import { Mascot } from '../../components/brand/Mascot'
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

/** Profile picture, or the small mascot (Figma ui / Profile) when there is none. */
export function Avatar({ className, user }: { className?: string; user: MeUser | null }) {
  const avatar = useQuery(avatarQuery(user?.avatar_url ?? null))
  const url = useObjectUrl(user?.avatar_url ? avatar.data : undefined)

  return (
    <span
      className={clsx(
        'bg-background flex shrink-0 items-center justify-center overflow-hidden rounded-full font-semibold',
        className,
      )}
    >
      {url ? (
        <img alt="" className="size-full object-cover" src={url} />
      ) : (
        <Mascot className="size-full p-[6%]" float={false} />
      )}
    </span>
  )
}
