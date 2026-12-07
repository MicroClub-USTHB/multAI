import { Camera, X } from 'lucide-react'
import QrScannerLib from 'qr-scanner'
import { useEffect, useRef, useState } from 'react'

import { Portal } from '../../components/Portal'
import { Button, Spinner } from '../../components/ui'

type Status = 'error' | 'no-camera' | 'scanning' | 'starting'

/**
 * Full-screen QR reader (qr_scan_screen.dart): back camera, returns the first
 * code read. Where the page can't open the camera (plain http on a phone), it
 * offers to take a photo of the code instead and decodes that.
 */
export function QrScanner({
  onClose,
  onResult,
}: {
  onClose: () => void
  onResult: (value: string) => void
}) {
  const videoRef = useRef<HTMLVideoElement>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const done = useRef(false)
  const [status, setStatus] = useState<Status>('starting')
  const [photoError, setPhotoError] = useState<null | string>(null)
  const [decoding, setDecoding] = useState(false)

  const finish = (value: string) => {
    if (done.current || !value) return
    done.current = true
    onResult(value)
  }
  const finishRef = useRef(finish)
  useEffect(() => {
    finishRef.current = finish
  })

  useEffect(() => {
    const video = videoRef.current
    if (!video) return
    if (!navigator.mediaDevices?.getUserMedia) {
      setStatus('no-camera')
      return
    }
    const scanner = new QrScannerLib(video, (result) => finishRef.current(result.data), {
      highlightCodeOutline: true,
      maxScansPerSecond: 8,
      preferredCamera: 'environment',
      returnDetailedScanResult: true,
    })
    scanner
      .start()
      .then(() => setStatus('scanning'))
      .catch(() => setStatus('error'))
    return () => {
      scanner.stop()
      scanner.destroy()
    }
  }, [])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const decodePhoto = async (file: File) => {
    setDecoding(true)
    setPhotoError(null)
    try {
      const result = await QrScannerLib.scanImage(file, { returnDetailedScanResult: true })
      finish(result.data)
    } catch {
      setPhotoError('No QR code found in that photo. Try again, closer and in focus.')
    } finally {
      setDecoding(false)
    }
  }

  const cameraBlocked = status === 'error' || status === 'no-camera'

  return (
    <Portal>
      <div
        aria-label="Scan the event QR code"
        aria-modal
        className="bg-navy text-paper fixed inset-0 z-50 flex flex-col"
        role="dialog"
      >
        <header className="pt-safe flex items-center justify-between px-4">
          <p className="px-2 py-4 font-semibold">Scan QR code</p>
          <button aria-label="Close" className="rounded-lg p-2" onClick={onClose} type="button">
            <X className="size-6" />
          </button>
        </header>

        {/* Full screen on a phone; on a wider screen the webcam sits in a framed box. */}
        <div className="relative flex-1 overflow-hidden md:mx-auto md:my-6 md:aspect-[4/3] md:w-full md:max-w-2xl md:flex-none md:rounded-2xl md:border md:border-white/10">
          {/* playsInline keeps iOS from opening its own full-screen player. */}
          <video
            className={cameraBlocked ? 'hidden' : 'h-full w-full object-cover'}
            muted
            playsInline
            ref={videoRef}
          />
          {status === 'starting' ? (
            <div className="text-lavender/70 absolute inset-0 flex items-center justify-center">
              <Spinner className="size-6" />
            </div>
          ) : null}
          {status === 'scanning' ? (
            <div
              aria-hidden
              className="absolute top-1/2 left-1/2 size-60 -translate-x-1/2 -translate-y-1/2 rounded-2xl border-2 border-white/80 shadow-[0_0_0_100vmax_rgb(0_1_44/0.55)]"
            />
          ) : null}
          {cameraBlocked ? (
            <div className="absolute inset-0 flex flex-col items-center justify-center px-8 text-center">
              <span className="bg-lavender/10 text-lavender rounded-full p-4">
                <Camera className="size-7" />
              </span>
              <p className="mt-5 text-lg font-semibold">
                {status === 'error' ? 'Camera access is blocked' : 'Use a photo of the code'}
              </p>
              <p className="text-lavender/60 mt-2 text-sm leading-relaxed">
                {status === 'error'
                  ? 'Allow the camera for this site, or use a photo or screenshot of the QR code instead.'
                  : 'Your browser can’t open the camera here. Take or choose a photo of the QR code and we’ll read it.'}
              </p>
              <Button
                className="mt-6 px-5"
                loading={decoding}
                onClick={() => fileInput.current?.click()}
              >
                <Camera className="size-4" />
                Choose a photo
              </Button>
              {photoError ? <p className="text-destructive mt-4 text-sm">{photoError}</p> : null}
              <input
                accept="image/*"
                capture="environment"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0]
                  e.target.value = ''
                  if (file) void decodePhoto(file)
                }}
                ref={fileInput}
                type="file"
              />
            </div>
          ) : null}
        </div>

        <p className="pb-safe text-lavender/60 px-6 py-5 text-center text-sm">
          Point your camera at the QR code shown at the event, or close this and type its code.
        </p>
      </div>
    </Portal>
  )
}
