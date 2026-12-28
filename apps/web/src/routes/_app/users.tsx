import { useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { errorMessage } from '@/lib/api/client'
import { listUsersOptions } from '@/lib/api/gen/@tanstack/react-query.gen'
import { ROLE_LABEL } from '@/lib/auth'
import { guardPage } from '@/lib/guards'

export const Route = createFileRoute('/_app/users')({
  beforeLoad: guardPage('/users'),
  component: UsersPage,
})

function UsersPage() {
  const users = useQuery(listUsersOptions())

  return (
    <>
      <PageHeader title="Users" description="Everyone who can sign in. Admins only." />
      {users.isPending ? (
        <ListSkeleton />
      ) : users.isError ? (
        <ErrorState message={errorMessage(users.error)} onRetry={() => void users.refetch()} />
      ) : users.data.items.length === 0 ? (
        <EmptyState title="No users" />
      ) : (
        <ul className="divide-y rounded-xl border" aria-label="Users">
          {users.data.items.map((u) => (
            <li key={u.id} className="flex flex-col gap-1 p-4 sm:flex-row sm:items-center">
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium">{u.full_name}</p>
                <p className="truncate text-sm text-muted-foreground">{u.email}</p>
              </div>
              <div className="flex items-center gap-3 text-sm">
                <span>{ROLE_LABEL[u.role]}</span>
                <span className={u.is_active ? 'text-emerald-700 dark:text-emerald-400' : 'text-muted-foreground'}>
                  {u.is_active ? 'Active' : 'Disabled'}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
