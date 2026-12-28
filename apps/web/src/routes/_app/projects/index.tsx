import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import { Plus } from 'lucide-react'
import { useCallback, useState } from 'react'
import { ListToolbar, SearchInput, StatusFilter } from '@/components/list-toolbar'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { PaginationBar } from '@/components/pagination-bar'
import { NewProjectDialog } from '@/components/project-dialogs'
import { StatusPill } from '@/components/status-pill'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { errorMessage } from '@/lib/api/client'
import { listProjectsOptions } from '@/lib/api/gen/@tanstack/react-query.gen'
import { guardPage } from '@/lib/guards'
import { type ListSearch, listQuery, listSearchSchema, PAGE_SIZE } from '@/lib/list-search'
import { can } from '@/lib/auth'

export const Route = createFileRoute('/_app/projects/')({
  validateSearch: listSearchSchema,
  beforeLoad: guardPage('/projects'),
  component: ProjectsPage,
})

function ProjectsPage() {
  const { user } = Route.useRouteContext()
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const query = listQuery(search)
  const [creating, setCreating] = useState(false)
  const projects = useQuery({ ...listProjectsOptions({ query }), placeholderData: keepPreviousData })

  const setSearch = useCallback(
    (next: Partial<ListSearch>) =>
      void navigate({ search: (prev) => ({ ...prev, page: undefined, ...next }), replace: true }),
    [navigate],
  )
  const onSearch = useCallback((text: string) => setSearch({ search: text || undefined }), [setSearch])

  return (
    <>
      <PageHeader
        title="Projects"
        description={user.ticket_scope === 'ALL' ? 'Every project and its team.' : 'Projects you work on.'}
        actions={
          can(user, 'projects', 'create') && (
            <Button onClick={() => setCreating(true)}>
              <Plus aria-hidden />
              New project
            </Button>
          )
        }
      />
      <ListToolbar>
        <SearchInput label="Search projects or customers" value={query.search} onChange={onSearch} />
        <StatusFilter
          value={query.status}
          onChange={(status) => setSearch({ status: status === 'active' ? undefined : status })}
        />
      </ListToolbar>

      {projects.isPending ? (
        <ListSkeleton />
      ) : projects.isError ? (
        <ErrorState message={errorMessage(projects.error)} onRetry={() => void projects.refetch()} />
      ) : projects.data.items.length === 0 ? (
        <EmptyState
          title={query.search ? `No projects match "${query.search}"` : 'No projects yet'}
          description={
            query.search
              ? 'Try another name, or change the status filter.'
              : can(user, 'projects', 'create')
                ? 'Add one with New project, then put Support staff on its team.'
                : 'Ask an Admin to add you to a project team.'
          }
        />
      ) : (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Project</TableHead>
                <TableHead className="hidden sm:table-cell">Customer</TableHead>
                <TableHead className="hidden text-right sm:table-cell">Team</TableHead>
                <TableHead className="w-0">Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {projects.data.items.map((p) => (
                <TableRow key={p.id}>
                  <TableCell className="max-w-0 w-full">
                    <Link
                      to="/projects/$projectId"
                      params={{ projectId: p.id }}
                      className="block truncate font-medium hover:underline"
                    >
                      {p.name}
                    </Link>
                    <span className="block truncate text-xs text-muted-foreground sm:hidden">
                      {p.customer_name}
                    </span>
                  </TableCell>
                  <TableCell className="hidden sm:table-cell">{p.customer_name}</TableCell>
                  <TableCell className="hidden text-right tabular-nums sm:table-cell">
                    {p.member_count}
                  </TableCell>
                  <TableCell>
                    <StatusPill active={p.is_active} />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      {projects.data && (
        <PaginationBar
          page={query.page}
          pageSize={PAGE_SIZE}
          total={projects.data.total}
          onPage={(page) => void navigate({ search: (prev) => ({ ...prev, page }) })}
        />
      )}
      <NewProjectDialog open={creating} onOpenChange={setCreating} />
    </>
  )
}
