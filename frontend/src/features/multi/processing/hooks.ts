import { useQuery } from '@tanstack/react-query';

import { useAuth } from '@/hooks/useAuth';

import { getProcessingProgress } from './api';

export const processingProgressKey = ['multi', 'processing'] as const;

/** Refreshed every 15 s while the page is open, for admins and team leads only. */
export function useProcessingProgress() {
  const { user } = useAuth();
  const canSee = user?.role === 'admin' || user?.role === 'multi_team_lead';

  const query = useQuery({
    queryKey: processingProgressKey,
    queryFn: getProcessingProgress,
    enabled: canSee,
    refetchInterval: 15_000,
  });

  return { ...query, canSee };
}
