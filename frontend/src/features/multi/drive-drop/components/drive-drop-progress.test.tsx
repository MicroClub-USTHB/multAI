import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import type { UploadRequestGroup } from '@/features/multi/uploads/types';

import { DriveDropProgress } from './drive-drop-progress';

function group(overrides: Partial<UploadRequestGroup> = {}): UploadRequestGroup {
  return {
    id: 'g1',
    event_id: 'e1',
    folder_id: 'f1',
    status: 'pending',
    processing_status: 'failed',
    total_photo_count: 45,
    batch_count: 1,
    processed_photo_count: 20,
    failed_photo_count: 25,
    created_at: '2026-12-30T10:00:00Z',
    approved_at: null,
    rejection_reason: null,
    error_message: 'Stopped after 20 of 45 photos, which are kept: storage down',
    can_resume: true,
    requested_by: 's1',
    approved_by: null,
    requests: [],
    ...overrides,
  };
}

function renderProgress(value: UploadRequestGroup, resumeError: string | null = null) {
  const onResume = vi.fn();
  render(
    <DriveDropProgress
      group={value}
      onReset={vi.fn()}
      onResume={onResume}
      isResuming={false}
      resumeError={resumeError}
    />,
  );
  return onResume;
}

describe('DriveDropProgress', () => {
  it('offers to resume a stopped import and says what is kept', () => {
    const onResume = renderProgress(group());

    expect(screen.getByText(/Stopped after 20 of 45 photos/)).toBeTruthy();
    expect(screen.getByText(/The 20 photos already copied are kept/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Resume import' }));
    expect(onResume).toHaveBeenCalledOnce();
  });

  it('does not offer it when the import cannot be resumed', () => {
    renderProgress(group({ can_resume: false }));

    expect(screen.queryByRole('button', { name: 'Resume import' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Drop another folder' })).toBeTruthy();
  });

  it('shows why a resume was refused', () => {
    renderProgress(group(), 'This import was already resumed');

    expect(screen.getByText('This import was already resumed')).toBeTruthy();
  });
});
