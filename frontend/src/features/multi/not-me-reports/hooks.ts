import { useInfiniteQuery } from '@tanstack/react-query';

import { listNotMeReports } from './api';

const notMeReportsKey = ['multi', 'not-me-reports'] as const;

export function useNotMeReports(enabled = true) {
  const query = useInfiniteQuery({
    queryKey: notMeReportsKey,
    queryFn: ({ pageParam }) => listNotMeReports(pageParam),
    initialPageParam: 0,
    enabled,
    getNextPageParam: (last, pages) => {
      const loaded = pages.reduce((sum, page) => sum + page.items.length, 0);
      return last.items.length > 0 && loaded < last.total ? loaded : undefined;
    },
  });

  return {
    ...query,
    reports: query.data?.pages.flatMap((page) => page.items) ?? [],
    total: query.data?.pages[0]?.total ?? 0,
  };
}
