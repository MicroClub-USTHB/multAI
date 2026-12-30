import { createFileRoute } from '@tanstack/react-router'
import { useState } from 'react'

import { PageHeader } from '@/components/PageHeader'
import { DriveDropForm } from '@/features/multi/drive-drop/components/drive-drop-form'
import { DriveDropProgress } from '@/features/multi/drive-drop/components/drive-drop-progress'
import { useDropDriveFolder, useDropProgress } from '@/features/multi/drive-drop/hooks'
import { useUploadEventLogoMutation } from '@/features/multi/events/hooks'
import { useResumeUploadGroupImportMutation } from '@/features/multi/uploads/hooks'

export const Route = createFileRoute('/multi/drop')({
  component: RouteComponent,
})

function RouteComponent() {
  const [groupId, setGroupId] = useState<string | null>(null)
  const drop = useDropDriveFolder()
  const progress = useDropProgress(groupId)
  const saveLogo = useUploadEventLogoMutation()
  const resume = useResumeUploadGroupImportMutation()

  return (
    <div className="space-y-6 p-4 md:p-6">
      <PageHeader
        eyebrow="Admin only"
        title="Drop a Drive"
        description="Paste a folder link. Every photo is imported, checked for faces, and sent to the people in them. There is no review step."
      />

      {groupId ? (
        <DriveDropProgress
          group={progress.data}
          onReset={() => {
            setGroupId(null)
            drop.reset()
            resume.reset()
          }}
          onResume={() => resume.mutate(groupId)}
          isResuming={resume.isPending}
          resumeError={resume.error ? resume.error.message : null}
        />
      ) : (
        <DriveDropForm
          isSubmitting={drop.isPending}
          error={drop.error ? drop.error.message : null}
          onSubmit={(input, logo) =>
            drop.mutate(input, {
              onSuccess: (res) => {
                setGroupId(res.group_id)
                // Mandatory once per event: save the logo on the (new) event.
                if (logo) saveLogo.mutate({ color: logo.color, eventId: res.event_id, file: logo.file })
              },
            })
          }
        />
      )}
    </div>
  )
}
