import { createFileRoute } from '@tanstack/react-router'
import { EmptyState, PageHeader } from '@/components/page'
import { guardPage } from '@/lib/guards'

export const Route = createFileRoute('/_app/customers')({
  beforeLoad: guardPage('/customers'),
  component: CustomersPage,
})

function CustomersPage() {
  return (
    <>
      <PageHeader title="Customers" description="Companies and their contacts." />
      <EmptyState title="Coming soon" description="This page is built in a later step." />
    </>
  )
}
