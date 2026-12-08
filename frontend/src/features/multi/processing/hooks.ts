import { useQuery } from '@tanstack/react-query';

import { useAuth } from '@/hooks/useAuth';

import { getProcessingProgress } from './api';

export const processingProgressKey = ['multi', 'processing'] as const;

/** Refreshed every 15 s while work is running, every 60 s when idle. */
export function useProcessingProgress() {
  const { user } = useAuth();
  const canSee = user?.role === 'admin' || user?.role === 'multi_team_lead';

  const query = useQuery({
    queryKey: processingProgressKey,
    queryFn: getProcessingProgress,
    enabled: canSee,
    refetchInterval: (query) => {
      const data = query.state.data;
      const busy =
        data?.events.some(
          (e) => e.is_analysing || e.waiting > 0 || e.to_import > 0,
        ) ?? true;
      return busy ? 15_000 : 60_000;
    },
  });

  return { ...query, canSee };
}
