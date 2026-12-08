import { useMutation, useQuery } from '@tanstack/react-query'

import { getUploadGroupDetails } from '@/features/multi/uploads/api'

import { dropDriveFolder } from './api'

export function useDropDriveFolder() {
  return useMutation({ mutationFn: dropDriveFolder })
}

/** Polls the import group until the import and approval have settled. */
export function useDropProgress(groupId: string | null) {
  return useQuery({
    queryKey: ['multi', 'drive-drop', groupId],
    queryFn: () => getUploadGroupDetails(groupId as string, { includePhotos: false }),
    enabled: groupId !== null,
    refetchInterval: (query) => {
      // A failed refetch still has cached data: retry slowly, never give up.
      if (query.state.status === 'error') return 15_000
      const group = query.state.data
      if (!group) return 5000
      const finished =
        group.processing_status === 'failed' ||
        (group.processing_status === 'completed' && group.status !== 'pending')
      return finished ? false : 5000
    },
  })
}
