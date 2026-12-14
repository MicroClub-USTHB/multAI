import { act, renderHook, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { confirmDirectUpload, createDirectGroup, registerDirectBatch } from './api'
import { useBulkUpload } from './hooks'
import { putToPresignedUrlWithRetry } from './upload-client'

vi.mock('./api', () => ({
	DIRECT_UPLOAD_MAX_BATCH_SIZE: 200,
	createDirectGroup: vi.fn(),
	registerDirectBatch: vi.fn(),
	confirmDirectUpload: vi.fn(),
	failDirectUpload: vi.fn(),
	resumeDirectGroup: vi.fn(),
}))
vi.mock('./upload-client', () => ({
	putToPresignedUrlWithRetry: vi.fn(),
	UploadAbortedError: class extends Error {},
}))
vi.mock('./utils/wake-lock', () => ({
	acquireUploadWakeLock: vi.fn(),
	releaseUploadWakeLock: vi.fn(),
}))

const files = () => [new File(['a'], 'a.jpg'), new File(['b'], 'b.jpg')]

const registered = {
	items: [
		{ photo_id: 'photo-a', file_name: 'a.jpg', upload_url: 'https://storage/a' },
		{ photo_id: 'photo-b', file_name: 'b.jpg', upload_url: 'https://storage/b' },
	],
}

const sentTo = () => vi.mocked(putToPresignedUrlWithRetry).mock.calls.map(([url]) => url)

describe('useBulkUpload', () => {
	beforeEach(() => {
		vi.mocked(createDirectGroup).mockResolvedValue({ id: 'group' } as never)
		vi.mocked(registerDirectBatch).mockResolvedValue(registered as never)
		vi.mocked(putToPresignedUrlWithRetry).mockResolvedValue(undefined as never)
		vi.mocked(confirmDirectUpload).mockResolvedValue(undefined as never)
	})

	it('sends the files that are added', async () => {
		const { result } = renderHook(() => useBulkUpload('event'))

		// Not wrapped in act(), so renders come when they would in a browser.
		result.current.addFiles(files())

		await waitFor(() => expect(result.current.stats.success).toBe(2))
		expect(sentTo()).toEqual(['https://storage/a', 'https://storage/b'])
		expect(confirmDirectUpload).toHaveBeenCalledTimes(2)
	})

	it('sends each file once when paused and continued while registering', async () => {
		let answer!: () => void
		vi.mocked(registerDirectBatch).mockReturnValue(
			new Promise((resolve) => {
				answer = () => resolve(registered as never)
			}),
		)
		const { result } = renderHook(() => useBulkUpload('event'))
		await act(async () => result.current.addFiles(files()))
		act(() => result.current.pauseAll())
		await act(async () => answer())

		act(() => result.current.continueAll())

		await waitFor(() => expect(result.current.stats.success).toBe(2))
		expect(sentTo()).toEqual(['https://storage/a', 'https://storage/b'])
	})
})
