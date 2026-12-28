# Roles + Steps 5-9 - Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Custom staff roles like the Biometric app, then build-plan Steps 5 (tickets), 6 (conversation and files), 7 (lists, search, dashboard), 8 (customer portal) and 9 (notifications and email).

**Architecture:** Same layers as today: thin routers, rules in services, Pydantic schemas out, one Alembic migration per part. Permissions are a module x action map checked by one dependency (`require(module, action)`); data scope stays in `services/access.py`. Files go to S3 (SeaweedFS locally) behind a small `Storage` protocol so tests use memory. Email and IMAP run as Celery tasks, queued only after the database commit.

**Tech Stack:** FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PostgreSQL 18, Redis 8.12, pytest; boto3 and celery[redis] (added with `uv add`, versions recorded in the commit); React 19, TanStack Router + Query, shadcn on Base UI 1.10, @playwright/test (Step 8).

**Spec:** `Ticketing System Build Plan.md` sections 10, 11, 15 and 23-27 (Steps 5-9), plus the roles design agreed in chat on 2026-12-28 (custom roles for staff only; Customer is one fixed role; Admin always has everything).

## Global Constraints

- Routers only handle HTTP; services hold rules; never return a model without a response schema.
- Customers never see other companies, internal notes, or internal-note files, from any endpoint.
- Every database change is a new reviewed Alembic migration (0003 onwards). 0001 and 0002 are never edited.
- Times stored in UTC (`timestamptz`); business hours are evaluated in the configured time zone (default `Asia/Kolkata`, editable).
- Each part: pytest, `ruff check`, `ruff format --check`, `pyright` (strict), web `tsc -b` and `oxlint`; then one commit with the build plan's message. No push.
- UI: Poppins, mobile friendly, loading/empty/error states, shadcn on Base UI (`render` prop), the green theme in `apps/web/src/index.css`.
- New pages go inside their sidebar section (`apps/web/src/lib/auth.ts` `NAV`).

## Review Focus

1. A customer guesses an internal attachment id or a message id: always 404, the same answer as a missing row (Part 6 privacy tests).
2. Two tabs change the same ticket's status at once: the second gets the normal "cannot move" 400, never a 500 (row lock `with_for_update` in `change_status`; Part 5 test calls the service twice).
3. A due date that starts on a weekend, after hours, or in a time zone with daylight saving: lands inside working hours (Part 5 business-hours tests).
4. Search text with `&`, `|`, `!`, quotes or only symbols: never a PostgreSQL syntax error (Part 7 test feeds `a & | ! ' "`).
5. The same inbound email fetched twice, or an auto-reply: one ticket message at most, no reply email sent back (Part 9 tests).

---

## Part R: Roles and permissions (commit `feat: roles and permissions`)

**Decisions**
- Built-in roles stay in code and cannot be edited: Admin (everything, all tickets), Support staff (default for `AGENT` users with no custom role, team projects only), Customer (fixed portal rights).
- Custom roles (table `staff_roles`) are for staff only: name, description, ticket scope (`TEAM` = projects they are on, `ALL` = every project), permissions JSON `{module: [actions]}`.
- `users.role` keeps meaning the kind of account (ADMIN, AGENT, CUSTOMER). `users.staff_role_id` (nullable) picks a custom role for an AGENT. CHECK: `role = 'AGENT' OR staff_role_id IS NULL`.
- Modules and actions (`read`, `create`, `update`, `delete`; any granted action implies `read`):
  `tickets` (see / create / edit, assign, status, reply / merge duplicates), `internal_notes` (see notes and their files / write notes), `customers` (see / add / edit, deactivate; incl. contacts), `projects` (see / add / edit, team), `users` (see / invite staff / edit, role, deactivate), `roles` (see / create / edit / delete), `settings` (see / change ticket rules, business hours, shared saved replies). Actions not listed are "not used" and refused.
- Support staff defaults: tickets r c u d, internal_notes r c, customers r, projects r, settings r. Customer: tickets r c.
- Rules: you cannot change your own role; you cannot give rights you do not have (role create/update and role assignment); only an Admin can make or edit an Admin; a role with people on it cannot be deleted (409 "N people have this role. Give them another role first."); names "Admin", "Support staff", "Customer" are reserved (409).

### Task R1: Model, migration, permission service
**Files:** create `app/models/role.py` (`StaffRole`), `app/services/permissions.py`, `alembic/versions/0003_staff_roles.py`, `tests/test_permissions.py`; modify `app/models/enums.py` (`TicketScope`), `app/models/user.py` (`staff_role_id`, `staff_role` relationship `lazy="joined"`), `app/models/__init__.py`, `tests/test_migrations.py` (table count 19).
**Produces:** `Module`, `Action` Literals; `MODULES: tuple[ModuleInfo, ...]`; `Perms = dict[Module, frozenset[Action]]`; `normalize(raw) -> Perms` (raises `RuleError` for unknown or unused); `effective(user) -> Perms`; `allows(user, module, action) -> bool`; `ticket_scope(user) -> TicketScope`; `ensure_within(actor, perms) -> None`; `to_json(perms) -> dict[str, list[str]]`.
- [ ] Tests: admin allows everything; AGENT without role gets Support staff defaults; AGENT with role gets exactly its JSON plus implied read; customer only tickets r c; `normalize({"customers": ["delete"]})` raises; `ensure_within` raises naming the module.
- [ ] Implement; `uv run pytest tests/test_permissions.py tests/test_migrations.py` PASS.

### Task R2: Enforcement and roles API
**Files:** modify `app/routers/deps.py` (`require(module, action)`; keep `require_role`), every router using `AdminDep`/`StaffDep`, `app/services/access.py` (agent scope `ALL` sees every project/customer/ticket), `app/services/users.py` and `app/schemas/user.py` (`staff_role_id`, `role_label`), `app/schemas/auth.py` (`CurrentUser.role_label`, `CurrentUser.permissions`), `app/services/auth.py` (invite with `staff_role_id`); create `app/schemas/role.py`, `app/services/roles.py`, `app/routers/roles.py` (`GET/POST /api/roles`, `PATCH/DELETE /api/roles/{id}`), `tests/test_roles.py`.
- [ ] Tests: role without `customers.read` gets 403 on `/api/customers`, with it 200; scope ALL agent sees another project's ticket, TEAM gets 404; duplicate or reserved name 409; delete in use 409, unused 204; non-admin with `roles.create` cannot grant `users.update` they lack (400); `/api/auth/me` returns `permissions` and `role_label`; all old tests still pass.
- [ ] Implement; full `uv run pytest` PASS.

### Task R3: Web
**Files:** `apps/web/src/lib/auth.ts` (`can(user, module, action)`, `NavLink.need`), `lib/guards.ts`, new `routes/_app/settings/roles.tsx` (role list + permission grid with hints, scope select, copy-from, delete), `routes/_app/settings/users.tsx` (role picker lists Admin, Support staff and custom roles; label column), `components/ui/checkbox.tsx` (shadcn CLI), regenerate client (`pnpm client`).
- [ ] `tsc -b`, `oxlint`, browser check as admin and as an agent with a custom role; commit.

## Part 5: Tickets and marking (commit `feat: ticket core`)

**Decisions**
- Transitions (one service, `app/services/ticket_status.py`): NEW > ASSIGNED, CLOSED; ASSIGNED > IN_PROGRESS, CLOSED; IN_PROGRESS > WAITING_CUSTOMER, RESOLVED; WAITING_CUSTOMER > IN_PROGRESS, RESOLVED; RESOLVED > CLOSED, IN_PROGRESS; CLOSED > IN_PROGRESS. ASSIGNED and IN_PROGRESS need an owner. Customers may only RESOLVED > CLOSED (confirm) and RESOLVED/CLOSED > IN_PROGRESS (reopen). Refusal: 400 "A ticket cannot move from New to In progress."
- Effects: RESOLVED sets `resolved_at`; CLOSED sets `closed_at`; reopen adds 1 to `reopen_count`, clears both, due date restarts from now. Setting an owner on a NEW ticket moves it to ASSIGNED. The owner cannot be removed after NEW (choose another).
- Due date = created time + priority target in business hours (`priority_settings`, defaults 8/16/40/none). Priority change recomputes from `created_at`. Business hours: new single-row table `business_hours` (time zone `Asia/Kolkata`, days `12345`, 09:00-18:00). No holidays (later module).
- Owner and helpers: active Admins, plus agents who can see the project (on the team, or role scope ALL).
- History: `activity_logs` rows written in the same transaction: `ticket.created`, `ticket.updated` `{changes: {field: [old, new]}}`, `ticket.status_changed` `{from, to}`, `ticket.assigned` `{owner: [old, new], helpers_added, helpers_removed}`, `ticket.merged_into` / `ticket.merged_from`.
- Merge: same project only (so same customer); source becomes CLOSED with `merged_into_id`; its messages and files move to the target; its description is copied to the target as a public message "Merged from TKT-n"; needs `tickets.delete`.
- Customer-created tickets: source PORTAL, priority MEDIUM. Staff: MANUAL, any priority, optional owner/helpers/tags.
- `TicketDetail.allowed_statuses` lists what this user may choose now.

### Task 5.1: Business hours, rules, migration 0004
**Files:** create `app/models/business_hours.py`? no: add `BusinessHours` to `app/models/settings.py`; `alembic/versions/0004_business_hours.py`; `app/services/business_hours.py` (`Schedule`, `add_business_hours(start, hours, schedule) -> datetime`, `load_schedule(db)`); `app/services/ticket_rules.py` (`get_rules`, `update_rules`, `due_for(db, priority, start)`); `app/schemas/settings.py`; `app/routers/settings.py` (`GET/PUT /api/settings/ticket-rules`); tests `tests/test_business_hours.py`, `tests/test_ticket_rules.py`.
- [ ] Tests: Tue 10:00 + 3h = Tue 13:00; Tue 17:00 + 2h = Wed 10:00; Fri 17:00 + 2h = Mon 10:00; Sat 12:00 + 1h = Mon 10:00; 07:00 + 1h = 10:00; Europe/London across the March clock change keeps 9-18 local; PUT rules needs `settings.update` (agent 403); bad time zone 422.

### Task 5.2: Ticket service and API
**Files:** `app/services/tickets.py`, `app/services/ticket_status.py`, `app/services/activity.py`, `app/schemas/ticket.py` (TicketCreate, TicketUpdate, AssignRequest, StatusChange, MergeRequest, TicketDetail, HistoryEntry, PersonRef, ProjectOption), `app/routers/tickets.py` (`POST /api/tickets`, `GET/PATCH /api/tickets/{id}`, `POST .../assign`, `POST .../status`, `POST .../merge`, `GET .../history`, `GET /api/tickets/options` = projects this user may raise tickets in, `GET .../assignable`), `app/routers/tags.py` (`GET /api/tags?search=`); tests `tests/test_tickets.py`, `tests/test_ticket_status.py`, `tests/test_merge.py`.
- [ ] Tests: all 30 ordered status pairs (6 x 5): the 10 allowed pass, the 20 others 400; owner rule; journey NEW > ASSIGNED > IN_PROGRESS > RESOLVED > CLOSED gives 4 `ticket.status_changed` rows in order after `ticket.created`; reopen effects; second concurrent change refused; create per role (customer other company 404, inactive project 400); update logs old and new values and recomputes due; owner not allowed (customer user or agent off the team) 400; merge other project 400, into itself 400, messages moved, both histories.

### Task 5.3: Web
**Files:** move `routes/_app/tickets.tsx` to `routes/_app/tickets/index.tsx`; new `routes/_app/tickets/new.tsx`, `routes/_app/tickets/$ticketId.tsx`, `routes/_app/settings/ticket-rules.tsx`; components `ticket-side-panel.tsx`, `ticket-history.tsx`, `merge-dialog.tsx`, `people-picker.tsx`; ticket rows become links.
- [ ] Detail page: content left, details right, one column on phones; status buttons only for `allowed_statuses`; owner/helpers/tags/priority/type editable with `tickets.update`.

## Part 6: Conversation and files (commit `feat: conversation and attachments`)

**Decisions**
- Messages: `PUBLIC` reply or `INTERNAL` note. Notes need `internal_notes.create`; reading them needs `internal_notes.read`; customers can never post or see them. A customer reply on WAITING_CUSTOMER moves the ticket to IN_PROGRESS.
- Files come in the same multipart request as the message (`POST /api/tickets/{id}/messages`: `body`, `visibility`, `mention_ids`, `files`) or the new ticket. A file is visible exactly when its message is; files with no message belong to the ticket description (public). So no orphan uploads.
- Limits: 10 MiB per file, 5 files per request; type from the first bytes (PNG, JPEG, GIF, WEBP, PDF, ZIP-based Office files, UTF-8 text files .txt .csv .log .md .json); anything else 400 "This file type is not allowed."; too big 413.
- Storage key `tickets/<ticket_id>/<attachment_id>`; downloads: `GET /api/attachments/{id}/download` checks permission and returns `{url}`, a presigned GET valid 60 seconds with `Content-Disposition: attachment`.
- Mentions: staff only, sent as `mention_ids`, must be staff who can see the ticket; stored in new table `message_mentions` (migration 0005).
- Saved replies: own or shared; sharing needs `settings.update`. `GET/POST /api/saved-replies`, `PATCH/DELETE /api/saved-replies/{id}`.
- Presence: `POST /api/tickets/{id}/presence {state: viewing|replying}` every 15 s; Redis sorted set `presence:<ticket>` + hash for state, entries older than 30 s ignored; returns other staff. Staff only.

### Task 6.1: Storage, file types, migration 0005
**Files:** `uv add boto3`; `app/core/config.py` (S3 and attachment settings), `app/core/storage.py` (`Storage` protocol, `S3Storage`, `get_storage`), `app/services/file_types.py` (`sniff(data, file_name) -> str | None`), `app/models/conversation.py` (`MessageMention`), `alembic/versions/0005_message_mentions.py`; tests `tests/test_file_types.py`, `tests/memory_storage.py`.
### Task 6.2: Conversation API
**Files:** `app/services/conversation.py`, `app/services/presence.py`, `app/services/saved_replies.py`, `app/schemas/conversation.py`, `app/routers/conversation.py`, `app/routers/saved_replies.py`; tests `tests/test_conversation.py`, `tests/test_privacy.py`, `tests/test_saved_replies.py`.
- [ ] Privacy tests (customer and an agent role without `internal_notes.read`): messages list has no INTERNAL; posting INTERNAL 403; internal file download 404; history 403 for customers; presence and mentionable 403 for customers; merged ticket still hides notes. Too large 413; renamed .exe 400; PNG stored and downloadable by the right people.
### Task 6.3: Web
- [ ] Conversation tab: replies white, notes amber with a lock and "Only staff can see this"; composer tabs Reply / Internal note; attach files; saved reply picker; @ picker; "Rahul is replying" banner; Settings > Saved replies page.

## Part 7: Lists, search, dashboard (commit `feat: ticket list and dashboard`)

**Decisions**
- `GET /api/tickets` returns `Page[TicketListItem]`: `page`, `page_size` (max 100), `q`, `status`, `priority`, `type` (repeatable), `project_id`, `owner` (`me`, `none` or an id), `tag`, `view` (`all`, `mine` = owner or helper, `unassigned` = no owner and not resolved/closed, `overdue`), `sort` (`created_at`, `updated_at`, `due_at`, `priority`, `number`), `order`.
- Search: `TKT-1001` or `1001` matches the number; other text uses a stored `tsvector` column (`simple` config, title weight A, description weight B, GIN index, migration 0006) with prefix matching; words are reduced to letters and digits before building the query. Message text is not searched (keeps internal notes private).
- No N+1: list loads project, customer and owner with joins and tags with one `selectinload`; a test counts SQL statements.
- `GET /api/dashboard` = open, unassigned, overdue, resolved this week (Monday 00:00 in business hours time zone), one query with `count(*) FILTER`, same permission filter as lists.
- `uv run python -m app.load_sample 10000` adds 10,000 sample tickets (development only).
- Web: filters and paging in the URL; views under Tickets in the sidebar (All, My tickets, Unassigned, Overdue) for staff; dashboard cards link to views.
- [ ] Tests: each filter; number search both forms; word search; symbols-only search safe; agent list and counts only own projects; statement count same for 5 and 50 tickets; 10,000 tickets list + search under 1 s in the test database.

## Part 8: Customer portal (commit `feat: customer portal`)

**Decisions**
- Same app, customer views of `/tickets`, `/tickets/new`, `/tickets/$id`, built mobile first.
- Simple names: Received (NEW, ASSIGNED), In progress, Waiting for your reply, Fixed - please check (RESOLVED), Closed.
- `POST /api/tickets/{id}/confirm` (RESOLVED > CLOSED), `POST /api/tickets/{id}/reopen {reason}` (RESOLVED or CLOSED > IN_PROGRESS, reason posted as a reply), `POST /api/tickets/{id}/rating {score 1-5, comment}` only when CLOSED, once (409 after). Customers of the ticket's company only.
- Playwright (`apps/web/e2e/portal.spec.ts`, phone viewport, installed Chrome): customer raises a ticket with a file, agent replies and resolves, customer confirms, rating appears only after closing, customer rates.
- [ ] API tests for confirm/reopen/rating rules; `pnpm --filter web e2e` PASS.

## Part 9: Notifications and email (commit `feat: notifications and email`)

**Decisions**
- `uv add "celery[redis]"`; broker Redis db 1; app in `app/worker/celery_app.py`, tasks in `app/worker/tasks.py` (`send_email_task` retries with backoff, up to 8 times; `poll_mailbox_task` every 60 s by beat).
- Queue only after commit: `app/services/outbox.py` `after_commit(db, task, *args)` collects calls in `session.info` and sends them in the Session `after_commit` event; a rollback drops them.
- In-app `notifications` rows (same transaction) and email for: new ticket (staff who can see it), assignment (new owner, new helpers), reply (public staff reply: the customer contacts on the ticket; customer reply: owner and helpers), mention (mentioned staff), resolved (customer contacts). Internal notes never reach customers.
- Outgoing email: `Message-ID` saved in new table `email_threads` (migration 0007) with the ticket; subject `[TKT-1001] title`; footer has a signed reply token `ref:<ticket>.<hmac>`.
- Incoming (`app/services/inbound_email.py`): skip if Message-ID seen (`inbound_emails` table, unique); ignore auto replies (`Auto-Submitted` not `no`, `X-Autoreply`, `Precedence: bulk|junk|auto_reply`, mailer-daemon, our own address); reply found by `In-Reply-To`/`References` or token, and the sender must be a contact of that company or staff who can see it; new email from a known contact: ticket if the company has one active project, else review list (`NEEDS_PROJECT`, Settings > Email inbox lets an admin choose the project); unknown senders stored as REJECTED. HTML turned into plain text; quoted history trimmed.
- Docker: `apps/api/Dockerfile`; compose services `worker`, `beat`, and a local IMAP server (GreenMail) for the support mailbox.
- API: `GET /api/notifications`, `GET /api/notifications/unread-count`, `POST /api/notifications/{id}/read`, `POST /api/notifications/read-all`; web bell in the top bar.
- [ ] Tests: rollback queues nothing; internal note emails no customer; mention notifies; the same reply processed twice adds one message; token reply with the wrong sender rejected; auto-reply ignored and nothing sent; two projects go to review; HTML script stripped.
