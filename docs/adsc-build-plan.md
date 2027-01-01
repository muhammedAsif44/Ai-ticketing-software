# ADSC IT Helpdesk: build plan

Source: "Proposal for IT Helpdesk System application" (Abu Dhabi Sports Council).

The system serves **one organisation**. Customers, contacts and projects are
replaced by departments, locations and teams. All modules in the proposal and
all screens in its mockups are in scope. The proposal's "future" list (3.28) is
out of scope, except the knowledge base, which the mockups show.

Each step is planned in detail, approved, built and tested before the next.

| Step | Builds | Proposal modules |
|------|--------|------------------|
| 1 | One organisation: departments, locations, teams, new access rules | 3.4, 3.18 |
| 2 | English and Arabic (right to left), ADSC colours and logo | mockups |
| 3 | Category, subcategory, service, issue type, request type, impact, urgency, priority matrix, tag admin, `IT-2026-1045` numbers | 3.1, 3.2, 3.3 |
| 4 | Auto assignment rules, moving tickets between teams | 3.4, 3.5 |
| 5 | SLA policies, response and resolution timers, holidays, pausing, SLA status | 3.7 |
| 6 | Reminders and escalation rules | 3.8 |
| 7 | Configurable stages, email templates, notification rules, feedback request | 3.9, 3.10, 3.20 |
| 8 | Live dashboard, reports, export, audit log, login history | 3.15, 3.16, 3.17 |
| 9 | Tasks and subtasks, calendar, announcements | 3.12, mockups |
| 10 | Chat, meetings and video, knowledge base | 3.11, 3.13, mockups |
| 11 | Microsoft 365 mail sign-in, password policy, full testing, user and admin guides, release | 3.6, 3.21, 3.25 to 3.27 |

Already built and kept: login, custom roles, ticket conversation, internal
notes, attachments, @mentions, saved replies, search, ratings, in-app and email
notifications, email-to-ticket, production setup and backups.

## Step 1: one organisation

Assumption: no live data yet (only local sample data).

**Database** (new Alembic migration)

- New tables: `departments`, `locations`, `teams`, `team_members`.
- `users`: add `department_id`, `location_id`.
- `tickets`: add `team_id`, `department_id`, `location_id`; make `project_id` optional.
- Old customer, contact and project tables stay unused and are dropped in a
  later release (project rule 6).

**Who sees which tickets**

| Role | Sees |
|------|------|
| Requester | Own tickets, never internal notes |
| Support engineer | Their teams' tickets and tickets assigned to them |
| Helpdesk manager | All tickets |
| Management / reporting | Dashboards and reports only (screens arrive in step 8) |
| System administrator | Everything, including configuration |

**API**: add departments, locations and teams; remove customers, contacts and
projects; rewrite `services/access.py`; update notifications and email-to-ticket
to use teams.

**Web**: admin screens for departments, locations and teams; team and department
on the ticket form, list and details; remove the Customers and Projects screens.
The words "Customer" and "Waiting on customer" become "Requester" and
"Pending user" on screen.

**Tests**: update existing tests; prove a requester cannot read another person's
ticket or any internal note. Run pytest, Ruff, Pyright and the web build.

**Docs**: update `CLAUDE.md` (project description and rule 4) and `README.md`.

## Decide later

- Step 10: Microsoft Teams meeting links, or video inside the app (much more work).
- Step 11: whether ADSC uses Microsoft 365 for email.
