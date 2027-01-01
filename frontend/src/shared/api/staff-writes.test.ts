import { afterEach, describe, expect, it, vi } from 'vitest'

import { api } from '@/shared/api/client'
import { apiDelete, apiPatch, apiPost, apiPut } from '@/shared/utils/api-client'

// The API refuses a write made with the staff cookie alone, so every write helper
// of both clients must send the header.
const writes: [string, () => Promise<unknown>][] = [
	['api.post', () => api.post('/x', { a: 1 })],
	['api.post without a body', () => api.post('/x')],
	['api.patch', () => api.patch('/x', {})],
	['api.put', () => api.put('/x', {})],
	['api.delete', () => api.delete('/x')],
	['apiPost', () => apiPost('/x', {})],
	['apiPost with a file', () => apiPost('/x', new FormData())],
	['apiPatch', () => apiPatch('/x', {})],
	['apiPut', () => apiPut('/x', {})],
	['apiDelete', () => apiDelete('/x')],
]

describe('staff writes', () => {
	afterEach(() => vi.unstubAllGlobals())

	it.each(writes)('%s sends X-Requested-With', async (_name, write) => {
		const fetchMock = vi.fn<typeof fetch>(async () => new Response('{}'))
		vi.stubGlobal('fetch', fetchMock)

		await write()

		const headers = new Headers(fetchMock.mock.calls[0][1]?.headers)
		expect(headers.get('X-Requested-With')).toBe('multai-web')
	})
})
