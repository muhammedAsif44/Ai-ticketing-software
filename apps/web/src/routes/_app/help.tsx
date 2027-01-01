import { t } from '@/lib/i18n'
import { createFileRoute, Link } from '@tanstack/react-router'
import { ArrowUpRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { PageHeader } from '@/components/page'
import { RichText } from '@/components/rich-text'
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
    title: t('How a ticket moves'),
    show: staff,
    link: { to: '/tickets', label: t('Open tickets') },
    body: (
      <>
        <TicketProgress status="IN_PROGRESS" customer={false} />
        <ol className="list-decimal space-y-1 ps-5">
          <li>
            <RichText text={t('<b>New</b>: someone raised it on the portal or by email. Nobody owns it yet.')} />
          </li>
          <li>
            <RichText text={t('<b>Assigned</b>: someone owns it. Press <i>Assign to me</i> or <i>Change</i> on the ticket.')} />
          </li>
          <li>
            <RichText text={t('<b>In progress</b>: the owner pressed <i>Start work</i>. Use <i>Wait for user</i> when you need an answer from them. Their reply moves it back to In progress by itself.')} />
          </li>
          <li>
            <RichText text={t('<b>Resolved</b>: you pressed <i>Resolve</i>. The requester is asked to confirm the fix.')} />
          </li>
          <li>
            <RichText text={t('<b>Closed</b>: the requester confirmed. They can rate the help, or reopen it if the problem comes back.')} />
          </li>
        </ol>
        <p>{t('Every ticket page shows this bar and a green Next step box that says what to do now.')}</p>
      </>
    ),
  },
  {
    id: 'work',
    title: t('Working on a ticket'),
    show: (user) => staff(user) && can(user, 'tickets', 'update'),
    body: (
      <ul className="list-disc space-y-1 ps-5">
        <li>
            <RichText text={t('<b>Reply</b> goes to the requester by email and on the portal.')} />
          </li>
        <li>
            <RichText text={t('<b>Internal note</b> is for staff only. Requesters never see it.')} />
          </li>
        <li>
            <RichText text={t('<b>Saved replies</b>: insert a ready answer from the reply box.')} />
          </li>
        <li>
            <RichText text={t('<b>Edit</b> changes title, category, impact, urgency, department, location and tags. <b>Merge</b> folds a duplicate into another ticket.')} />
          </li>
        <li>{t('The tabs on the Tickets page show how many tickets wait in each view. Start with Overdue.')}</li>
      </ul>
    ),
  },
  {
    id: 'priority',
    title: t('Priority, impact and urgency'),
    show: (user) => staff(user) && can(user, 'tickets', 'update'),
    link: { to: '/settings/priority-matrix', label: t('Open the priority matrix') },
    body: (
      <ul className="list-disc space-y-1 ps-5">
        <li>{t('Impact is how many people are affected. Urgency is how soon they need it. Together they set the priority.')}</li>
        <li>{t('Tickets from requesters and from email start at Medium for both. Check them when you pick up a ticket.')}</li>
        <li>
          <RichText text={t('Need another priority? Press <i>Change</i> next to it and give a reason. It stays until someone goes back to the matrix.')} />
        </li>
        <li>{t('A change to the matrix is used for new tickets and later edits. Existing tickets keep their priority.')}</li>
      </ul>
    ),
  },
  {
    id: 'setup',
    title: t('Categories, services and tags'),
    show: (user) => staff(user) && can(user, 'ticket_setup', 'read'),
    link: { to: '/settings/categories', label: t('Open categories') },
    body: (
      <ul className="list-disc space-y-1 ps-5">
        <li>{t('Categories, subcategories, services and issue types are the choices on the ticket form. Give each an English and an Arabic name.')}</li>
        <li>{t('One that tickets use cannot be deleted. Deactivate it: new tickets cannot choose it, and old tickets still show it.')}</li>
        <li>
          <RichText text={t('Email tickets start as <b>Not categorised</b>. Find them with the Category filter on the Tickets page.')} />
        </li>
        <li>{t('Rename, merge or delete tags on the Tags page. Merging moves every ticket to the tag you keep.')}</li>
        <li>{t('Search finds a ticket by its full number or only the last part, such as 1045.')}</li>
      </ul>
    ),
  },
  {
    id: 'email',
    title: t('Email'),
    show: (user) => staff(user) && can(user, 'tickets', 'update'),
    body: (
      <ul className="list-disc space-y-1 ps-5">
        <li>{t('People write to your support address. Only registered, active users are read.')}</li>
        <li>{t('A new email becomes a ticket raised by the sender.')}</li>
        <li>{t('A reply to one of our ticket emails is added to that ticket.')}</li>
      </ul>
    ),
  },
  {
    id: 'organisation',
    title: t('Teams, departments and locations'),
    show: (user) => staff(user) && can(user, 'organisation', 'read'),
    link: { to: '/organisation/teams', label: t('Open teams') },
    body: (
      <ul className="list-disc space-y-1 ps-5">
        <li>{t('A team is a support group. Add staff to it so they can work on its tickets.')}</li>
        <li>
          <RichText text={t('Move a ticket to a team with <i>Change</i> next to the owner on the ticket page.')} />
        </li>
        <li>{t('Departments and locations describe the person who raised the ticket.')}</li>
        <li>{t('Deactivating one removes it from the choices but keeps every ticket.')}</li>
      </ul>
    ),
  },
  {
    id: 'access',
    title: t('Users, roles and permissions'),
    show: (user) => can(user, 'users', 'read') || can(user, 'roles', 'read'),
    link: { to: '/settings/roles', label: t('Open roles') },
    body: (
      <ul className="list-disc space-y-1 ps-5">
        <li>{t('A role is a set of rights: View, Add, Edit and Delete for each area, like a door-access list.')}</li>
        <li>
          <RichText text={t('<i>Tickets they see</i> decides whether a role sees every ticket or only its teams\' tickets.')} />
        </li>
        <li>{t('Built-in roles cannot change. Press Make a copy to start a custom role from one.')}</li>
        <li>{t('Give a person a role on the Users page.')}</li>
      </ul>
    ),
  },
  {
    id: 'rules',
    title: t('Ticket rules and due times'),
    show: (user) => staff(user) && can(user, 'settings', 'read'),
    link: { to: '/settings/ticket-rules', label: t('Open ticket rules') },
    body: (
      <p>{t('Set working hours and how long each priority may take. Due times count working time only. A ticket past its due time shows in the Overdue tab and on the dashboard.')}</p>
    ),
  },
  {
    id: 'notify',
    title: t('Notifications'),
    show: staff,
    body: (
      <p>{t('The bell at the top right lists what changed on your tickets: new tickets, new replies, assignments, fixes and reopened tickets. The important ones are also sent by email.')}</p>
    ),
  },
]

const REQUESTER_TOPICS: Topic[] = [
  {
    id: 'raise',
    title: t('Ask for help'),
    show: (user) => can(user, 'tickets', 'create'),
    link: { to: '/tickets', label: t('Open my tickets') },
    body: (
      <p>
        <RichText text={t('Press <i>New ticket</i>, describe the problem and choose a request type and a category. You can add screenshots. You can also send an email to our support address and it becomes a ticket.')} />
      </p>
    ),
  },
  {
    id: 'follow',
    title: t('Follow your ticket'),
    show: () => true,
    body: (
      <>
        <TicketProgress status="IN_PROGRESS" customer />
        <p>
          <RichText text={t('Each ticket shows where it is. When it says <b>Waiting for you</b>, the team needs an answer: reply on the ticket or to our email.')} />
        </p>
      </>
    ),
  },
  {
    id: 'finish',
    title: t('Confirm the fix'),
    show: () => true,
    body: (
      <p>
        <RichText text={t('When the team marks it fixed, press <i>Yes, it\'s fixed</i> to close it, or <i>Still not fixed</i> to send it back. After it closes you can rate the help, or reopen it if the problem returns.')} />
      </p>
    ),
  },
]

function HelpPage() {
  const { user } = Route.useRouteContext()
  const topics = (staff(user) ? STAFF_TOPICS : REQUESTER_TOPICS).filter((topic) => topic.show(user))
  return (
    <>
      <PageHeader
        title={t('Help & guide')}
        description={
          staff(user)
            ? t('How tickets, email and settings work, in short. Each part links to its page.')
            : t('How to ask for help and follow your tickets.')
        }
      />
      <nav aria-label={t('On this page')} className="-mx-1 flex gap-1 overflow-x-auto px-1 pb-1">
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
