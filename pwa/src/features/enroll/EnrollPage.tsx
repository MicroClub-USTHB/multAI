import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { Camera, Plus, ScanFace, X } from 'lucide-react'
import { type ChangeEvent, useEffect, useRef, useState } from 'react'

import { Button, ErrorNotice } from '../../components/ui'
import { meKey } from '../auth/api'
import { useSession } from '../auth/session'
import { enrollFace, MAX_PHOTOS, MIN_PHOTOS, prepareFacePhoto } from './api'

type Shot = { blob: Blob; id: string; url: string }

const tips = [
  'Visage bien éclairé, sans lunettes de soleil ni masque.',
  'Une seule personne sur la photo.',
  'Varie un peu : de face, légèrement à gauche, légèrement à droite.',
]

export function EnrollPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { signOut } = useSession()
  const inputRef = useRef<HTMLInputElement>(null)
  const [shots, setShots] = useState<Shot[]>([])
  const [preparing, setPreparing] = useState(false)
  const [prepareError, setPrepareError] = useState<null | string>(null)

  // Free the preview object URLs when the page goes away.
  const shotsRef = useRef(shots)
  useEffect(() => {
    shotsRef.current = shots
  }, [shots])
  useEffect(() => () => shotsRef.current.forEach((s) => URL.revokeObjectURL(s.url)), [])

  const mutation = useMutation({
    mutationFn: () => enrollFace(shots.map((s) => s.blob)),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: meKey })
      await navigate({ replace: true, to: '/' })
    },
  })

  const onFiles = async (event: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files ?? []).slice(0, MAX_PHOTOS - shots.length)
    event.target.value = ''
    if (files.length === 0) return
    setPreparing(true)
    setPrepareError(null)
    try {
      const added: Shot[] = []
      for (const file of files) {
        const blob = await prepareFacePhoto(file)
        added.push({ blob, id: crypto.randomUUID(), url: URL.createObjectURL(blob) })
      }
      setShots((current) => [...current, ...added].slice(0, MAX_PHOTOS))
    } catch {
      setPrepareError("Cette image n'a pas pu être lue. Essaie une autre photo (JPEG ou PNG).")
    } finally {
      setPreparing(false)
    }
  }

  const remove = (id: string) =>
    setShots((current) => {
      const shot = current.find((s) => s.id === id)
      if (shot) URL.revokeObjectURL(shot.url)
      return current.filter((s) => s.id !== id)
    })

  const missing = Math.max(0, MIN_PHOTOS - shots.length)

  return (
    <div className="pt-safe pb-safe mx-auto flex min-h-dvh max-w-md flex-col px-6">
      <div className="flex flex-col items-center gap-3 pt-10 pb-6 text-center">
        <div className="bg-brand/10 text-brand flex size-16 items-center justify-center rounded-3xl">
          <ScanFace className="size-8" />
        </div>
        <h1 className="text-2xl font-bold">Enregistre ton visage</h1>
        <p className="text-muted text-sm">
          Prends {MIN_PHOTOS} à {MAX_PHOTOS} selfies. Ils servent uniquement à te reconnaître sur
          les photos des événements.
        </p>
      </div>

      <ul className="bg-surface-2 mb-6 flex flex-col gap-2 rounded-2xl p-4 text-sm">
        {tips.map((tip) => (
          <li className="flex gap-2" key={tip}>
            <span className="text-brand">•</span>
            {tip}
          </li>
        ))}
      </ul>

      <div className="grid grid-cols-3 gap-3">
        {shots.map((shot, index) => (
          <div
            className="bg-surface-2 relative aspect-square overflow-hidden rounded-2xl"
            key={shot.id}
          >
            <img alt={`Selfie ${index + 1}`} className="size-full object-cover" src={shot.url} />
            <button
              aria-label={`Retirer le selfie ${index + 1}`}
              className="absolute top-1.5 right-1.5 rounded-full bg-black/60 p-1 text-white"
              onClick={() => remove(shot.id)}
              type="button"
            >
              <X className="size-4" />
            </button>
          </div>
        ))}
        {shots.length < MAX_PHOTOS ? (
          <button
            className="border-line text-muted flex aspect-square flex-col items-center justify-center gap-1 rounded-2xl border-2 border-dashed"
            disabled={preparing}
            onClick={() => inputRef.current?.click()}
            type="button"
          >
            {shots.length === 0 ? <Camera className="size-7" /> : <Plus className="size-7" />}
            <span className="text-xs">{preparing ? '…' : 'Ajouter'}</span>
          </button>
        ) : null}
      </div>

      {/* capture="user" opens the front camera on phones; desktop gets a file picker. */}
      <input
        accept="image/*"
        capture="user"
        className="hidden"
        multiple
        onChange={onFiles}
        ref={inputRef}
        type="file"
      />

      <div className="mt-6 flex flex-col gap-3">
        <ErrorNotice message={prepareError ?? mutation.error?.message} />
        <Button
          disabled={missing > 0 || preparing}
          loading={mutation.isPending}
          onClick={() => mutation.mutate()}
        >
          {missing > 0 ? `Encore ${missing} photo${missing > 1 ? 's' : ''}` : 'Valider mes photos'}
        </Button>
        <Button onClick={() => void signOut()} variant="ghost">
          Se déconnecter
        </Button>
      </div>
    </div>
  )
}
