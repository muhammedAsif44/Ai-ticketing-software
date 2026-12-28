import { createFileRoute } from '@tanstack/react-router'
import { EmptyState, PageHeader } from '@/components/page'
import { guardPage } from '@/lib/guards'

export const Route = createFileRoute('/_app/settings')({
  beforeLoad: guardPage('/settings'),
  component: SettingsPage,
})

function SettingsPage() {
  return (
    <>
      <PageHeader title="Settings" description="Priorities, saved replies and other settings." />
      <EmptyState title="Coming soon" description="This page is built in a later step." />
    </>
  )
}
