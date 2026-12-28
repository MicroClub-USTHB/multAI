/**
 * Main colours of an event logo, read in the browser: the image is drawn
 * small, transparent / near-white / near-black / grey pixels are skipped, and
 * the rest are grouped into buckets. Returns up to `count` hex colours, the
 * most common first. Shared rule with the PWA, which tints the event folder
 * glass with the first one.
 */
export async function logoColors(file: Blob, count = 5): Promise<string[]> {
	const url = URL.createObjectURL(file)
	try {
		const img = await new Promise<HTMLImageElement>((resolve, reject) => {
			const el = new Image()
			el.onload = () => resolve(el)
			el.onerror = () => reject(new Error('This file is not an image the browser can read.'))
			el.src = url
		})
		const size = 64
		const canvas = document.createElement('canvas')
		canvas.width = size
		canvas.height = size
		const ctx = canvas.getContext('2d', { willReadFrequently: true })
		if (!ctx) return []
		ctx.drawImage(img, 0, 0, size, size)
		const { data } = ctx.getImageData(0, 0, size, size)

		const buckets = new Map<number, { b: number; g: number; n: number; r: number }>()
		for (let i = 0; i < data.length; i += 4) {
			const [r, g, b, a] = [data[i], data[i + 1], data[i + 2], data[i + 3]]
			if (a < 128) continue
			const max = Math.max(r, g, b)
			const min = Math.min(r, g, b)
			if (max > 240 && min > 240) continue // white
			if (max < 20) continue // black
			if (max - min < 24) continue // grey
			const key = ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4)
			const bucket = buckets.get(key) ?? { b: 0, g: 0, n: 0, r: 0 }
			bucket.r += r
			bucket.g += g
			bucket.b += b
			bucket.n += 1
			buckets.set(key, bucket)
		}

		const picked: [number, number, number][] = []
		for (const bucket of [...buckets.values()].sort((x, y) => y.n - x.n)) {
			const rgb: [number, number, number] = [bucket.r / bucket.n, bucket.g / bucket.n, bucket.b / bucket.n]
			// Skip colours too close to one already picked.
			if (picked.some((p) => Math.hypot(p[0] - rgb[0], p[1] - rgb[1], p[2] - rgb[2]) < 48)) continue
			picked.push(rgb)
			if (picked.length === count) break
		}
		return picked.map(toHex)
	} finally {
		URL.revokeObjectURL(url)
	}
}

function toHex([r, g, b]: [number, number, number]): string {
	return `#${[r, g, b].map((v) => Math.round(v).toString(16).padStart(2, '0')).join('')}`.toUpperCase()
}
