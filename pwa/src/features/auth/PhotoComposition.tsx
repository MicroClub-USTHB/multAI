import { useState } from 'react'

import { H_PAD, wc } from '../../lib/layout'

/**
 * The header composition of the login and register pages (_LoginPhotoComposition,
 * _RegisterPhotoComposition): a large accent circle partly off-screen top-right,
 * a circular photo overlapping it on the left, and a small translucent dot.
 * All sizes are fractions of the composition height, as in Flutter.
 */
export function PhotoComposition({
  circle,
  dot,
  height,
  image,
  photo,
}: {
  circle: { right: number; size: number; top: number }
  dot: { bottom: number; right: number; size: number }
  height: string
  image: string
  photo: { left: string; size: number; top: number }
}) {
  const [loaded, setLoaded] = useState(false)
  const h = (f: number) => `calc(${height} * ${f})`

  return (
    <div aria-hidden className="relative shrink-0" style={{ height }}>
      <div
        className="bg-primary-accent absolute rounded-full"
        style={{
          height: h(circle.size),
          right: h(-circle.right),
          top: h(-circle.top),
          width: h(circle.size),
        }}
      />
      <img
        alt=""
        className="absolute rounded-full object-cover transition-opacity duration-200 ease-out"
        onLoad={() => setLoaded(true)}
        src={image}
        style={{
          height: h(photo.size),
          left: photo.left,
          opacity: loaded ? 1 : 0,
          top: h(photo.top),
          width: h(photo.size),
        }}
      />
      <div
        className="bg-primary-accent/28 absolute rounded-full"
        style={{
          bottom: h(dot.bottom),
          height: dot.size,
          right: wc(dot.right),
          width: dot.size,
        }}
      />
    </div>
  )
}

/** Values from login_page.dart. */
export const LOGIN_COMPOSITION = {
  circle: { right: 0.07, size: 0.76, top: 0.13 },
  dot: { bottom: 0.08, right: 56, size: 20 },
  photo: { left: '28px', size: 0.7, top: 0.07 },
}

/** Values from register_page.dart. */
export const REGISTER_COMPOSITION = {
  circle: { right: 0.08, size: 0.8, top: 0.14 },
  dot: { bottom: 0.08, right: 52, size: 18 },
  photo: { left: H_PAD, size: 0.74, top: 0.08 },
}
