# Step 4: Customers, Projects, Team - Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Admin can create and edit customers, contacts, projects and staff users from the web app, deactivate instead of delete, and put agents on project teams. The web app talks to the API through a TypeScript client generated from FastAPI's OpenAPI file.

**Architecture:** New routers (`customers`, `contacts`, `projects`) and a bigger `users` router stay thin; rules live in new services (`customers`, `projects`, `users`). All list endpoints return one generic `Page[T]` schema. On the web side `@hey-api/openapi-ts` generates `src/lib/api/gen/` from `apps/web/openapi.json`, which a small Python script writes without starting the server. The generated client is configured once to send the CSRF header and to retry once after a silent refresh, so the current behaviour of `src/lib/api/client.ts` is kept.

**Tech Stack:** FastAPI, Pydantic v2, SQLAlchemy 2.0, pytest; React, TanStack Router + Query, React Hook Form + Zod, shadcn/ui (Base UI), Sonner, `@hey-api/openapi-ts` 0.99.0 (latest on npm, 2026-12-28).

**Spec:** Step 4 in `Ticketing System Build Plan.md` (section 22) and the "Who can do what" table (section 10).

## Global Constraints

- Routers only handle HTTP; services hold rules; every response uses a Pydantic schema, never a model.
- Nothing is deleted. Customers, projects and users get `is_active = false`. A contact is deactivated through its user. Removing an agent from a project team deletes only the `project_members` row.
- Only admins create or change anything. Agents may read customers and projects only for projects they are on. Customers get 403 on every route in this step.
- Lists: `?page=1&page_size=20&search=&status=active|inactive|all`, `page_size` max 100. Response: `{items, total, page, page_size}`.
- Duplicate email: 409 `"A user with this email already exists."`. Duplicate customer name: 409 `"A customer with this name already exists."`. Duplicate project name for one customer: 409 `"This customer already has a project with this name."`.
- Validation errors (422) keep FastAPI's `detail` list shape (the web reads `detail[0].msg`), but each message names the field and drops Pydantic's `"Value error, "` prefix.
- No database changes: every column needed already exists (0001_initial_schema). So no new migration.
- UI: Poppins, mobile friendly, loading/empty/error states, shadcn components added with the shadcn CLI (Base UI, `render` prop, no Radix).

## Review Focus

1. Admin deactivates their own account or removes the last active admin: refused with 400 and a clear message (test in Task 4).
2. A deactivated user who is still signed in: the next request returns 401 and their sessions are ended (test in Task 4).
3. Two admins create the same email or name at the same moment: the database unique index raises; the service turns `IntegrityError` into the same 409 (test in Task 2 by inserting directly, then calling the service).
4. Adding a customer user, an inactive user, or a user twice to a project team: 400 or 409 with a clear message, never a 500 (tests in Task 3).
5. Search text with `%` or `_`: treated as plain text, not a wildcard (test in Task 2).

---

### Task 1: Shared paging, error messages, OpenAPI export

**Files:**
- Create: `apps/api/app/schemas/common.py` (`Page[T]`, `ListParams`)
- Create: `apps/api/app/services/paging.py` (`paginate(db, query, params) -> tuple[list[T], int]`, `like_pattern(text) -> str` escapes `%`, `_`, `\`)
- Create: `apps/api/app/core/errors.py` (RequestValidationError handler)
- Create: `apps/api/app/openapi_export.py` (`uv run python -m app.openapi_export <path>` writes `app.openapi()` as JSON)
- Modify: `apps/api/app/main.py` (register handler, set `operation_id` generator so client names are `listCustomers`, not `list_customers_api_customers_get`)
- Test: `apps/api/tests/test_common.py`

- [ ] Tests: `like_pattern("50%_off")` escapes both; `ListParams(page_size=101)` fails; a 422 body has `detail[0].msg` starting with the field name and without `"Value error, "`.
- [ ] Implement, run `uv run pytest tests/test_common.py`, expect PASS.

### Task 2: Customers and contacts API

**Files:**
- Create: `apps/api/app/schemas/customer.py`: `CustomerCreate(name)`, `CustomerUpdate(name?, is_active?)`, `CustomerOut(id, name, is_active, contact_count, project_count, created_at)`, `ContactCreate(email, full_name, phone?, job_title?)`, `ContactUpdate(full_name?, phone?, job_title?, is_active?)`, `ContactOut(id, user_id, email, full_name, phone, job_title, is_active, has_password, last_login_at)`
- Create: `apps/api/app/services/customers.py`: `list_customers(db, user, params)`, `get_customer(db, user, id)`, `create_customer`, `update_customer`, `list_contacts`, `create_contact -> tuple[Contact, str]` (reuses the invite token logic in `services/auth.py`), `update_contact`
- Create: `apps/api/app/routers/customers.py`: `GET/POST /api/customers`, `GET/PATCH /api/customers/{id}`, `GET/POST /api/customers/{id}/contacts`
- Create: `apps/api/app/routers/contacts.py`: `PATCH /api/contacts/{id}`
- Modify: `apps/api/app/services/auth.py`: move the "email taken" check to a reusable `ensure_email_free(db, email)`; `authenticate` and `current_auth` also refuse a customer user whose company is inactive (only if you approve question 2)
- Test: `apps/api/tests/test_customers.py`

- [ ] Tests: admin creates customer (201); duplicate name any case gives 409 with the exact message; empty name gives 422; agent sees only customers of their projects; agent POST gives 403; customer GET gives 403; search and paging; admin adds contact and an invite email is sent; duplicate contact email gives 409; deactivated contact cannot sign in (401); new contact for an inactive customer gives 400.
- [ ] Implement, run tests, expect PASS.

### Task 3: Projects and teams API

**Files:**
- Create: `apps/api/app/schemas/project.py`: `ProjectCreate(customer_id, name, description?)`, `ProjectUpdate(name?, description?, is_active?)`, `ProjectOut(id, customer_id, customer_name, name, description, is_active, member_count, created_at)`, `ProjectDetail(ProjectOut + members: list[TeamMember])`, `TeamMember(id, full_name, email, role)`, `MemberAdd(user_id)`
- Create: `apps/api/app/services/projects.py`: `list_projects(db, user, params, customer_id?)`, `get_project`, `create_project`, `update_project`, `add_member`, `remove_member`
- Create: `apps/api/app/routers/projects.py`: `GET/POST /api/projects`, `GET/PATCH /api/projects/{id}`, `POST /api/projects/{id}/members`, `DELETE /api/projects/{id}/members/{user_id}`
- Test: `apps/api/tests/test_projects.py`

- [ ] Tests: admin creates project; same name for same customer gives 409, for another customer is fine; project for inactive customer gives 400; agent sees only own projects and gets 404 on others; add agent to team, the agent then sees the project's tickets in `/api/tickets`; adding a customer user or inactive user gives 400; adding twice gives 409; remove member gives 204.
- [ ] Implement, run tests, expect PASS.

### Task 4: Users API

**Files:**
- Create: `apps/api/app/services/users.py`: `list_users(db, params, role?)`, `update_user(db, admin, user_id, data)`
- Modify: `apps/api/app/schemas/user.py`: add `UserUpdate(full_name?, role?, is_active?)`; `UserListItem` gets `has_password` and `customer_name`
- Modify: `apps/api/app/routers/users.py`: `GET /api/users` returns `Page[UserListItem]` (contract change, question 3); add `PATCH /api/users/{id}`; `POST /api/users/invite` stays as it is
- Test: `apps/api/tests/test_users.py`

- [ ] Tests: paging, search by name or email, role filter; deactivate agent then login gives 401 and their old session gives 401; reactivate works; admin cannot deactivate or demote themself (400); role change only between ADMIN and AGENT (400 otherwise); agent PATCH gives 403.
- [ ] Implement, run full suite plus `ruff check`, `ruff format --check`, `pyright`, expect all clean.

### Task 5: Generated TypeScript client

**Files:**
- Modify: `apps/web/package.json`: devDependency `@hey-api/openapi-ts` (exact version, after reading its docs for 0.99); script `"client": "uv --directory ../api run python -m app.openapi_export openapi.json && openapi-ts"` (paths checked when written)
- Modify: root `package.json`: `"client": "pnpm --filter web client"`
- Create: `apps/web/openapi-ts.config.ts` (input `openapi.json`, output `src/lib/api/gen`, plugins: fetch client, types, sdk, TanStack Query)
- Create: `apps/web/openapi.json`, `apps/web/src/lib/api/gen/**` (generated, committed so the web app builds without Python)
- Modify: `apps/web/src/lib/api/client.ts`: keep `ApiError`, `refreshSession`, CSRF; set up the generated client with them
- Modify: `apps/web/src/lib/api/auth.ts`, `data.ts`, `src/lib/auth.ts`, `src/components/badges.tsx`, the routes that use them: switch to generated functions and types; delete hand-written types
- [ ] Run `pnpm client`, `pnpm --filter web build`, `pnpm --filter web lint`, expect clean. Sign-in, refresh and sign-out still work.

### Task 6: Admin screens

**Files:**
- Add shadcn components: `dialog`, `alert-dialog`, `table`, `select`, `badge`, `textarea` (CLI, base-nova style)
- Create: `apps/web/src/components/list-toolbar.tsx` (search with 300 ms debounce, status filter), `pagination-bar.tsx`, `status-pill.tsx` (Active/Inactive, text plus colour), `confirm-dialog.tsx`
- Modify: `apps/web/src/routes/_app/customers.tsx` (list, search, paging, New customer dialog)
- Create: `apps/web/src/routes/_app/customers.$customerId.tsx` (details, edit, deactivate; contacts list with Add contact and deactivate; its projects)
- Modify: `apps/web/src/routes/_app/projects.tsx` (list, customer filter, New project dialog)
- Create: `apps/web/src/routes/_app/projects.$projectId.tsx` (details, edit, deactivate; team: add agent picker, remove)
- Modify: `apps/web/src/routes/_app/users.tsx` (list, search, role filter, paging, Invite user dialog for Admin or Support staff, edit, deactivate)
- Search and page live in the URL (`validateSearch` with Zod), so Back and links work. API errors show in the form (409 under the email or name field) and in a Sonner toast.
- Write buttons are hidden for agents; the API refuses anyway.
- [ ] Run build and lint. Then check by hand (below).

### Check by hand (Done when)

1. `docker compose up -d`, `pnpm --filter api db:migrate`, `pnpm dev`, sign in as the seed admin.
2. Customers: New customer "Initech". Open it, Add contact `peter@initech.example`. Open Mailpit, the invite email is there.
3. Projects: New project "Initech Portal" for Initech. Open it, add an agent to the team.
4. Users: Invite user, role Support staff. Invite email arrives.
5. Add a contact or user with an email that already exists: red message "A user with this email already exists." under the email field.
6. Deactivate a user, then sign in as them in a private window: "Email or password is wrong."
