import { api } from '@/shared/api/client';

import type { ProcessingProgress } from './types';

export function getProcessingProgress() {
  return api.get<ProcessingProgress>('/staff/processing');
}
