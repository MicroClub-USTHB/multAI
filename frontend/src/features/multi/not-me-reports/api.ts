import { api } from '@/shared/api/client';

import type { NotMeReportsPage } from './types';

export const NOT_ME_REPORTS_PAGE_SIZE = 24;

export function listNotMeReports(offset: number) {
  return api.get<NotMeReportsPage>('/staff/not-me-reports', {
    limit: NOT_ME_REPORTS_PAGE_SIZE,
    offset,
  });
}
