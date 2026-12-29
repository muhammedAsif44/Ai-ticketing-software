import { createFileRoute, Link } from '@tanstack/react-router'
import { ArrowUpRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { PageHeader } from '@/components/page'
import { TicketProgress } from '@/components/ticket-progress'
import { buttonVariants } from '@/components/ui/button'
import type { CurrentUser } from '@/lib/api/gen'
import { type AppPath, can, canSee } from '@/lib/auth'
import { guardPage } from '@/lib/guards'

export const Route = createFileRoute('/_app/help')({
  beforeLoad: guardPage('/help'),
  component: HelpPage,
})

type Topic = {
  id: string
  title: string
  body: ReactNode
  /** Page to open from this topic, shown only when the user may open it. */
  link?: { to: AppPath; label: string }
  show: (user: CurrentUser) => boolean
}

const staff = (user: CurrentUser) => user.role !== 'CUSTOMER'

const STAFF_TOPICS: Topic[] = [
  {
    id: 'life',
    title: 'How a ticket moves',
    show: staff,
    link: { to: '/tickets', label: 'Open tickets' },
    body: (
      <>
        <TicketProgress status="IN_PROGRESS" customer={false} />
        <ol className="list-decimal space-y-1 pl-5">
          <li>
            <b>New</b>: a customer raised it on the portal or by email. Nobody owns it yet.
          </li>
          <li>
            <b>Assigned</b>: someone owns it. Press <i>Assign to me</i> or <i>Change</i> on the ticket.
          </li>
          <li>
            <b>In progress</b>: the owner pressed <i>Start work</i>. Use <i>Wait for customer</i> when you need an
            answer from them. Their reply moves it back to In progress by itself.
          </li>
          <li>
            <b>Resolved</b>: you pressed <i>Resolve</i>. The customer is asked to confirm the fix.
          </li>
          <li>
            <b>Closed</b>: the customer confirmed. They can rate the help, or reopen it if the problem comes back.
          </li>
        </ol>
        <p>Every ticket page shows this bar and a green Next step box that says what to do now.</p>
      </>
    ),
  },
  {
    id: 'work',
    title: 'Working on a ticket',
    show: (user) => staff(user) && can(user, 'tickets', 'update'),
    body: (
      <ul className="list-disc space-y-1 pl-5">
        <li>
          <b>Reply</b> goes to the customer by email and on the portal.
        </li>
        <li>
          <b>Internal note</b> is for the team only. Customers never see it.
        </li>
        <li>
          <b>Saved replies</b>: insert a ready answer from the reply box.
        </li>
        <li>
          <b>Edit</b> changes title, priority, type and tags. <b>Merge</b> folds a duplicate into another ticket.
        </li>
        <li>The tabs on the Tickets page show how many tickets wait in each view. Start with Overdue.</li>
      </ul>
    ),
  },
  {
    id: 'email',
    title: 'Customer emails',
    show: (user) => staff(user) && can(user, 'tickets', 'update'),
    link: { to: '/email-review', label: 'Open Email review' },
    body: (
      <ul className="list-disc space-y-1 pl-5">
        <li>Customers write to your support address. Only saved customer contacts are read.</li>
        <li>If their company has one active project, a ticket is made right away.</li>
        <li>A reply to one of our ticket emails is added to that ticket.</li>
        <li>
          If the company has several projects, or none, the email waits in <b>Email review</b>. Choose the project and
          press <i>Create ticket</i>, or <i>Dismiss</i> it.
        </li>
      </ul>
    ),
  },
  {
    id: 'customers',
    title: 'Customers and projects',
    show: (user) => staff(user) && can(user, 'customers', 'read'),
    link: { to: '/customers', label: 'Open customers' },
    body: (
      <ul className="list-disc space-y-1 pl-5">
        <li>A customer is a client company. Its contacts are the people who sign in and raise tickets.</li>
        <li>Each ticket belongs to one project. Add staff to a project team so they can work on its tickets.</li>
        <li>Deactivating a company or contact stops sign-in but keeps every ticket and message.</li>
      </ul>
    ),
  },
  {
    id: 'access',
    title: 'Users, roles and permissions',
    show: (user) => can(user, 'users', 'read') || can(user, 'roles', 'read'),
    link: { to: '/settings/roles', label: 'Open roles' },
    body: (
      <ul className="list-disc space-y-1 pl-5">
        <li>A role is a set of rights: View, Add, Edit and Delete for each area, like a door-access list.</li>
        <li>
          <i>Tickets they see</i> decides whether a role sees every ticket or only tickets in projects they are on.
        </li>
        <li>Built-in roles cannot change. Press Make a copy to start a custom role from one.</li>
        <li>Give a person a role on the Users page.</li>
      </ul>
    ),
  },
  {
    id: 'rules',
    title: 'Ticket rules and due times',
    show: (user) => staff(user) && can(user, 'settings', 'read'),
    link: { to: '/settings/ticket-rules', label: 'Open ticket rules' },
    body: (
      <p>
        Set working hours and how long each priority may take. Due times count working time only. A ticket past its due
        time shows in the Overdue tab and on the dashboard.
      </p>
    ),
  },
  {
    id: 'notify',
    title: 'Notifications',
    show: staff,
    body: (
      <p>
        The bell at the top right lists what changed on your tickets: new tickets, new replies, assignments, fixes and
        reopened tickets. The important ones are also sent by email.
      </p>
    ),
  },
]

const CUSTOMER_TOPICS: Topic[] = [
  {
    id: 'raise',
    title: 'Ask for help',
    show: (user) => can(user, 'tickets', 'create'),
    link: { to: '/tickets', label: 'Open my tickets' },
    body: (
      <p>
        Press <i>New ticket</i>, choose the project, and describe the problem. You can add screenshots. You can also
        send an email to our support address and it becomes a ticket.
      </p>
    ),
  },
  {
    id: 'follow',
    title: 'Follow your ticket',
    show: () => true,
    body: (
      <>
        <TicketProgress status="IN_PROGRESS" customer />
        <p>
          Each ticket shows where it is. When it says <b>Waiting for you</b>, the team needs an answer: reply on the
          ticket or to our email.
        </p>
      </>
    ),
  },
  {
    id: 'finish',
    title: 'Confirm the fix',
    show: () => true,
    body: (
      <p>
        When the team marks it fixed, press <i>Yes, it's fixed</i> to close it, or <i>Still not fixed</i> to send it
        back. After it closes you can rate the help, or reopen it if the problem returns.
      </p>
    ),
  },
]

function HelpPage() {
  const { user } = Route.useRouteContext()
  const topics = (staff(user) ? STAFF_TOPICS : CUSTOMER_TOPICS).filter((topic) => topic.show(user))
  return (
    <>
      <PageHeader
        title="Help & guide"
        description={
          staff(user)
            ? 'How tickets, email and settings work, in short. Each part links to its page.'
            : 'How to ask for help and follow your tickets.'
        }
      />
      <nav aria-label="On this page" className="-mx-1 flex gap-1 overflow-x-auto px-1 pb-1">
        {topics.map((topic) => (
          <a
            key={topic.id}
            href={`#${topic.id}`}
            className="inline-flex h-9 shrink-0 items-center rounded-lg border bg-card px-3 text-sm outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring"
          >
            {topic.title}
          </a>
        ))}
      </nav>
      <div className="grid gap-4 lg:grid-cols-2">
        {topics.map((topic) => (
          <section
            key={topic.id}
            id={topic.id}
            aria-labelledby={`${topic.id}-title`}
            className="flex scroll-mt-20 flex-col gap-3 rounded-xl border bg-card p-4 sm:p-5"
          >
            <h2 id={`${topic.id}-title`} className="font-semibold">
              {topic.title}
            </h2>
            <div className="max-w-[70ch] space-y-3 text-sm leading-relaxed text-muted-foreground [&_b]:font-medium [&_b]:text-foreground">
              {topic.body}
            </div>
            {topic.link && canSee(user, topic.link.to) && (
              <Link
                to={topic.link.to}
                className={buttonVariants({ variant: 'outline', size: 'sm', className: 'mt-auto self-start' })}
              >
                {topic.link.label}
                <ArrowUpRight aria-hidden />
              </Link>
            )}
          </section>
        ))}
      </div>
    </>
  )
}
