import { createFileRoute } from '@tanstack/react-router'
import { EmptyState, PageHeader } from '@/components/page'
import { guardPage } from '@/lib/guards'

export const Route = createFileRoute('/_app/projects')({
  beforeLoad: guardPage('/projects'),
  component: ProjectsPage,
})

function ProjectsPage() {
  return (
    <>
      <PageHeader title="Projects" description="Projects and their teams." />
      <EmptyState title="Coming soon" description="This page is built in a later step." />
    </>
  )
}
