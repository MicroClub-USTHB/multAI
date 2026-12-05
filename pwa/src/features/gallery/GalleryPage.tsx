import { PageHeader } from '../../components/AppShell'
import { EmptyState } from '../../components/EmptyState'

/** Gallery tab: all the member's photos. Built in part 3 (photos). */
export function GalleryPage() {
  return (
    <>
      <PageHeader title="Gallery" />
      <EmptyState title="Your photos, all in one place">
        Every photo you&apos;re in, across all your events, will be here soon.
      </EmptyState>
    </>
  )
}
