import { useCallback, useEffect, useRef, useState } from 'react'

import { fitWithin } from '../../lib/image'

export type CameraState =
  /** The camera API is missing (insecure http origin, old browser): use the file picker. */
  | { kind: 'unavailable' }
  | { kind: 'denied' }
  | { kind: 'error'; message: string }
  | { kind: 'ready' }
  | { kind: 'starting' }

const MAX_DIM = 1600

/**
 * Front camera stream, like the CameraController of face_enrollment_screen.dart
 * (front lens preferred, no audio). The stream is attached to whichever <video>
 * is mounted through `videoRef`, and stopped on unmount.
 */
export function useFrontCamera() {
  const [state, setState] = useState<CameraState>({ kind: 'starting' })
  const stream = useRef<MediaStream | null>(null)
  const video = useRef<HTMLVideoElement | null>(null)

  const start = useCallback(async () => {
    if (!navigator.mediaDevices?.getUserMedia) {
      setState({ kind: 'unavailable' })
      return
    }
    setState({ kind: 'starting' })
    try {
      const media = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: 'user', height: { ideal: 1280 }, width: { ideal: 720 } },
      })
      stream.current?.getTracks().forEach((t) => t.stop())
      stream.current = media
      if (video.current) video.current.srcObject = media
      setState({ kind: 'ready' })
    } catch (error) {
      const name = error instanceof DOMException ? error.name : ''
      if (name === 'NotAllowedError' || name === 'SecurityError') setState({ kind: 'denied' })
      else if (name === 'NotFoundError' || name === 'OverconstrainedError')
        setState({ kind: 'error', message: 'No camera found on this device' })
      else setState({ kind: 'error', message: 'Failed to initialize camera' })
    }
  }, [])

  useEffect(() => {
    void start()
    return () => {
      stream.current?.getTracks().forEach((t) => t.stop())
      stream.current = null
    }
  }, [start])

  /** Callback ref: (re)attaches the stream each time a step mounts its <video>. */
  const videoRef = useCallback((el: HTMLVideoElement | null) => {
    video.current = el
    if (el && stream.current && el.srcObject !== stream.current) el.srcObject = stream.current
  }, [])

  /**
   * Grabs the current frame as a JPEG, flipped horizontally like
   * `_flipImageHorizontally` so the saved photo matches the mirrored preview.
   */
  const capture = useCallback(async (): Promise<Blob> => {
    const el = video.current
    if (!el || !el.videoWidth) throw new Error('Failed to capture photo. Please try again.')
    const { height, width } = fitWithin(el.videoWidth, el.videoHeight, MAX_DIM)
    const canvas = document.createElement('canvas')
    canvas.width = width
    canvas.height = height
    const ctx = canvas.getContext('2d')
    if (!ctx) throw new Error('Failed to capture photo. Please try again.')
    ctx.translate(width, 0)
    ctx.scale(-1, 1)
    ctx.drawImage(el, 0, 0, width, height)
    return new Promise<Blob>((resolve, reject) =>
      canvas.toBlob(
        (blob) =>
          blob ? resolve(blob) : reject(new Error('Failed to capture photo. Please try again.')),
        'image/jpeg',
        0.9,
      ),
    )
  }, [])

  return { capture, retry: start, state, videoRef }
}
