# Ticketing System Build Plan (React + FastAPI)

## 01. Can We Do This?

*Yes. React and FastAPI in one repository*

One Git repository holds both apps. React (built with Vite) shows the screens. FastAPI (Python) holds the rules and talks to the database.

### Possible issues and fixes

| Issue                      | What it means                                               | Fix                                                   |
|----------------------------|-------------------------------------------------------------|-------------------------------------------------------|
| Drizzle ORM                | Drizzle works only with TypeScript / JavaScript, not Python | Use SQLAlchemy with Alembic                           |
| Two languages              | TypeScript in front, Python behind                          | Keep them in separate folders                         |
| Two package tools          | pnpm for web, uv for API                                    | Turborepo runs both with one command                  |
| Types do not share         | Frontend cannot import Python types                         | Generate a TypeScript client from FastAPI             |
| Cross-origin (CORS) errors | Browser blocks calls between two ports                      | Vite forwards /api in development; Caddy does it live |
| Two deployments            | Web files and API are served differently                    | Caddy serves React files and forwards /api            |
| Python is new to you       | Slower at the start                                         | Learn the basics first; ask AI to explain code        |
| Celery on Windows          | Not officially supported                                    | Run the worker inside Docker                          |

**Is Python a good choice?** Yes, especially because you plan AI features. If your only goal were the fastest first release, TypeScript everywhere (with Drizzle) would be quicker for you.

## 02. React or Next.js?

*React with Vite fits this system*

Use React + Vite. The system is used after login, and FastAPI is already the backend.

| Question          | React + Vite          | Next.js                               |
|-------------------|-----------------------|---------------------------------------|
| Main strength     | Simple browser app    | Public pages that search engines read |
| Server needed     | No, only static files | Usually a Node server                 |
| With FastAPI      | One clear backend     | Two server layers to understand       |
| Public help pages | Needs extra work      | Built in                              |
| Effort to learn   | Lower                 | More concepts                         |

### Choose Next.js instead if

- You need public help articles or marketing pages found on Google
- Your team already runs all its projects on Next.js

**Good to know:** the React team suggests starting with a framework. With plain Vite you choose routing and data loading yourself, so this plan uses TanStack Router and TanStack Query.

## 03. Tech Stack

*What to use, in simple words*

| Tool                               | Its job                                    |
|------------------------------------|--------------------------------------------|
| React + Vite + TypeScript          | Screens for staff and customers            |
| TanStack Router                    | Pages and URLs inside React                |
| Tailwind CSS + shadcn/ui (Base UI) | Styling and accessible components          |
| TanStack Query                     | Loads and refreshes data on screens        |
| React Hook Form + Zod              | Forms and form checks                      |
| FastAPI                            | Python API                                 |
| Pydantic                           | Checks data coming into the API            |
| PostgreSQL                         | Main database                              |
| SQLAlchemy 2.0                     | ORM: use database tables as Python classes |
| Alembic                            | Saves database changes as migrations       |
| psycopg                            | Connects Python to PostgreSQL              |
| PyJWT + pwdlib (Argon2)            | Login tokens and safe password storage     |
| Celery + Redis                     | Background work such as sending email      |
| S3 storage (SeaweedFS locally)     | Stores attachments                         |
| uv                                 | Installs Python and packages               |
| pnpm                               | Installs web packages                      |
| Docker Compose                     | Starts database, Redis and other services  |
| Turborepo                          | Runs web and API tasks together            |

**Change from the last plan:** do not use MinIO. Its free community repository is archived. SeaweedFS replaces it for local work; a managed S3 service can be used online.

## 04. Other Industry Tools

*Useful for real team work*

| Tool                | Use                             | When           |
|---------------------|---------------------------------|----------------|
| Git + GitHub        | Code history and code review    | From day one   |
| VS Code or Cursor   | Editor                          | From day one   |
| Ruff                | Python lint and format          | From day one   |
| Pyright             | Finds Python type mistakes      | From day one   |
| ESLint + Prettier   | Same for TypeScript             | From day one   |
| pre-commit          | Runs checks before each commit  | From day one   |
| FastAPI /docs       | Try the API in the browser      | From day one   |
| DBeaver             | Look inside the database        | From day one   |
| Mailpit             | Catch test emails safely        | Email step     |
| pytest              | API tests                       | Every step     |
| Playwright          | Tests screens like a user       | Portal step    |
| @hey-api/openapi-ts | Creates the TypeScript client   | From Step 4    |
| GitHub Actions      | Runs tests automatically        | Release        |
| Sentry              | Reports errors in the live app  | Release        |
| Caddy or Nginx      | HTTPS and routing on the server | Release        |
| Figma               | Screen design                   | Before screens |

## 05. One Repo Structure

*Where each file goes*

    ticketing-system/
      apps/
        web/              React + Vite (screens)
          src/routes/  src/features/  src/components/
          src/lib/api/    (generated client)
        api/              FastAPI (Python)
          package.json    commands for Turborepo
          app/
            main.py       starts the API
            core/         settings, security, database
            models/       database tables
            schemas/      request and response shapes
            routers/      URLs (auth, tickets, ...)
            services/     business rules
            worker/       background tasks
          alembic/        database migrations
          tests/
          pyproject.toml
      package.json
      pnpm-workspace.yaml
      turbo.json
      docker-compose.yml
      .env.example
      CLAUDE.md

### How a request travels

React screen → /api → FastAPI router → service (rules) → SQLAlchemy → PostgreSQL → back to the screen.

### Setup commands

    # install first: Git, Node.js LTS, pnpm, uv, Docker Desktop
    mkdir ticketing-system && cd ticketing-system && git init
    pnpm create vite@latest apps/web --template react-ts
    uv init apps/api
    cd apps/api
    uv add "fastapi[standard]" "sqlalchemy>=2.0,<2.1" alembic "psycopg[binary]"
    uv add pydantic-settings pyjwt "pwdlib[argon2]" "celery[redis]" boto3
    uv add --dev pytest ruff pyright
    uv run alembic init alembic

## 06. Which Database Tool?

*SQLAlchemy + Alembic for this project*

| Tool                 | Works with Python?                                                       | Verdict                           |
|----------------------|--------------------------------------------------------------------------|-----------------------------------|
| Prisma               | No official support. The community Python client is no longer maintained | Do not use                        |
| Drizzle              | No, TypeScript / JavaScript only                                         | Do not use                        |
| SQLAlchemy + Alembic | Yes, long established                                                    | Use this                          |
| SQLModel             | Yes, built on SQLAlchemy                                                 | Fine, but one more layer to learn |

### Flexible schema

- Important fields (status, priority, owner, project) are normal columns
- Customer-specific extra fields go in one PostgreSQL **JSONB** column called custom_fields
- New modules add new tables, so old tables change very little
- Check custom fields with Pydantic before saving

&nbsp;

    from sqlalchemy import text
    from sqlalchemy.dialects.postgresql import JSONB
    from sqlalchemy.orm import Mapped, mapped_column

    class Ticket(Base):
        __tablename__ = "tickets"
        id: Mapped[int] = mapped_column(primary_key=True)
        title: Mapped[str]
        custom_fields: Mapped[dict] = mapped_column(
            JSONB, server_default=text("'{}'"))

**Version:** this plan pins SQLAlchemy 2.0, which has many examples. Do not mix 2.0 and 2.1 instructions.

## 07. Safe Changes in Production

*No tool removes all risk. These rules lower it*

| Change               | Safe way                                          |
|----------------------|---------------------------------------------------|
| Add a column         | Make it optional or give a default                |
| Make it required     | Add, fill old rows, then require                  |
| Rename a column      | Add new, copy data, switch code, remove old later |
| Delete a column      | Stop using it first; delete in a later release    |
| Index on a big table | Create it concurrently                            |
| Add a status value   | Test the migration and the downgrade plan         |

### Before every release

- Read the generated migration; autogenerate is not perfect and can treat a rename as delete plus add
- Test it on a copy of production data
- Take a backup and know how to restore it
- Run migrations once, as a separate step, before starting the new API
- Keep the old code working with the new schema

## 08. Turborepo in This Repo

*One command for web and API*

Turborepo runs tasks. Python packages are still managed by uv.

### apps/api/package.json

    { "name": "api", "private": true,
      "scripts": {
        "dev": "uv run fastapi dev app/main.py",
        "test": "uv run pytest",
        "lint": "uv run ruff check ." } }

### turbo.json

    { "tasks": {
        "dev":   { "cache": false, "persistent": true },
        "build": { "dependsOn": ["^build"], "outputs": ["dist/**"] },
        "test":  { "cache": false },
        "lint":  {} } }

### pnpm-workspace.yaml

    packages:
      - "apps/*"

Root package.json: set "packageManager" to your pnpm version, add turbo as a dev dependency, and add scripts such as "dev": "turbo run dev".

## 09. Turborepo in Production

*It works, because Turborepo does not run your live app*

| Part                 | How it runs live                                                          |
|----------------------|---------------------------------------------------------------------------|
| Web                  | Build static files, then Caddy serves them                                |
| API                  | Python Docker image with uv, running FastAPI. No Node or Turborepo needed |
| Worker and scheduler | Same Python image, started with Celery commands                           |
| Database and Redis   | Managed service or their own containers with backups                      |

### Things to watch

| Possible issue                         | Fix                                                                 |
|----------------------------------------|---------------------------------------------------------------------|
| pnpm does not install Python packages  | Run uv sync --locked in CI and Docker                               |
| Different versions on the server       | Commit pnpm-lock.yaml and uv.lock                                   |
| Old cached result                      | Do not cache tests; declare build outputs and environment variables |
| Native Python support is experimental  | Use the package.json method                                         |
| turbo prune is for the JavaScript side | Write the API Dockerfile from apps/api                              |

### Release order

Tests → build web and API image → back up database → run migrations → start API and worker → publish web → check health.

## 10. Basic Ticket System

*The features in version 1*

| Module          | Features                                                      |
|-----------------|---------------------------------------------------------------|
| Login and roles | Sign in, sign out, password reset, invite users               |
| Customers       | Companies and contact persons                                 |
| Projects        | Many per customer, with a team                                |
| Tickets         | Create, view, edit, assign, one owner and helpers             |
| Marking         | Status, priority, type, tags, overdue flag                    |
| Conversation    | Replies, private notes, attachments, @mentions, saved replies |
| Finding work    | Search, filters, My Tickets, Unassigned, Overdue              |
| Control         | Merge duplicates, reopen, activity history, two-agent warning |
| Portal          | Raise, track, reply, confirm, rate                            |
| Notifications   | In-app and email; email creates tickets                       |
| Dashboard       | Open, unassigned, overdue, resolved                           |

### Who can do what

| Action                     | Admin | Agent        | Customer    |
|----------------------------|-------|--------------|-------------|
| Manage users and customers | Yes   | No           | No          |
| See tickets                | All   | Own projects | Own company |
| Assign, change priority    | Yes   | Yes          | No          |
| Internal notes             | Yes   | Yes          | Never       |
| Create and reply           | Yes   | Yes          | Yes         |

## 11. Ticket Marking Rules

*How every ticket is labelled*

### Status

| Status           | Meaning          | Can move to                  |
|------------------|------------------|------------------------------|
| NEW              | Just arrived     | ASSIGNED, CLOSED             |
| ASSIGNED         | Has an owner     | IN_PROGRESS, CLOSED          |
| IN_PROGRESS      | Being worked on  | WAITING_CUSTOMER, RESOLVED   |
| WAITING_CUSTOMER | Need their reply | IN_PROGRESS, RESOLVED        |
| RESOLVED         | Fix shared       | CLOSED, IN_PROGRESS (reopen) |
| CLOSED           | Finished         | IN_PROGRESS (reopen)         |

### Priority and due time

| Priority | When to use              | Suggested target |
|----------|--------------------------|------------------|
| CRITICAL | System down              | 8 business hours |
| HIGH     | Main feature broken      | 2 business days  |
| MEDIUM   | Partial problem          | 5 business days  |
| LOW      | Question or small change | No due date      |

### Other marks

- **Type:** Bug, Feature request, Support question
- **Source:** Portal, Email, Manual
- **Tags:** free labels such as payment or login
- **Flags:** Unassigned, Overdue, Reopened, Merged
- **Number:** TKT-1001, unique and never reused

## 12. Later Modules

*Build only after version 1 is in daily use*

| Module                     | What it adds                                                  |
|----------------------------|---------------------------------------------------------------|
| 1\. AI assistant           | Summary, reply drafts, category and priority suggestions      |
| 2\. SLA and escalation     | Business-hour timers, reminders, alerts to leads              |
| 3\. Knowledge base and RAG | Help articles, search of past solutions                       |
| 4\. Smart AI               | Duplicates, screenshot reading, smart assignment, bug reports |
| 5\. Subtasks and time      | Smaller tasks, hours spent, free or paid                      |
| 6\. Reports                | Team, customer, project and satisfaction reports              |
| 7\. Integrations           | WhatsApp, Slack / Teams, GitHub / GitLab                      |
| 8\. Billing                | Maintenance contracts, paid work approval                     |
| 9\. Proactive support      | Sentry tickets, incident grouping                             |
| 10\. Advanced AI           | Customer chatbot, voice, translation, technical investigation |

### Prompt for any later module

    Read CLAUDE.md and the existing code. I want to add the module: <name>.
    Features needed: <list from the table>.
    First ask me the questions you need. Then give a plan with: new tables, API endpoints, screens, background tasks, permissions, risks and tests.
    Split it into small parts. Wait for my approval before writing code.
    Do not break existing features; run all tests after each part.

## 13. uv for a MERN Developer

*uv does the job of nvm, npm and npx for Python*

| You know                           | In Python with uv       | What it does                   |
|------------------------------------|-------------------------|--------------------------------|
| package.json                       | pyproject.toml          | Lists packages                 |
| package-lock.json / pnpm-lock.yaml | uv.lock                 | Fixes exact versions           |
| node_modules                       | `.venv`                 | Holds installed packages       |
| pnpm add axios                     | uv add httpx            | Add a package                  |
| pnpm add -D vitest                 | uv add --dev pytest     | Add a development package      |
| pnpm install --frozen-lockfile     | uv sync --locked        | Install exactly what is locked |
| pnpm run / node file.js            | uv run \<command\>      | Run inside the project         |
| npx                                | uvx                     | Run a tool without adding it   |
| .nvmrc / nvm                       | uv python pin / install | Choose the language version    |

### Daily use

    cd apps/api
    uv add httpx                 # add a package
    uv sync                      # install after git pull
    uv run fastapi dev app/main.py
    uv run pytest

**Remember:** commit uv.lock. Never commit .venv.

## 14. Celery for a MERN Developer

*Celery does the job of BullMQ*

It runs slow work outside the API request, so the user does not wait.

    FastAPI  ->  Redis (job list)  ->  Celery worker  ->  Email

| You know                | In this project |
|-------------------------|-----------------|
| BullMQ                  | Celery          |
| queue.add()             | task.delay()    |
| new Worker()            | celery worker   |
| node-cron / repeat jobs | celery beat     |

### Example

    @celery_app.task(autoretry_for=(ConnectionError,),
                     retry_backoff=True, max_retries=5)
    def send_reply_email(ticket_id: int):
        ...  # load the ticket and send the email

    send_reply_email.delay(12)   # after saving to the database

- The worker is a separate process; if it is off, jobs wait
- Pass IDs, not whole objects
- A job can run twice, so avoid sending twice
- Needed from Step 9 (email), not before

## 15. UI and UX Tools

*Popular, accessible and free to start*

| Tool                     | Use it for                         |
|--------------------------|------------------------------------|
| shadcn/ui on Base UI     | Buttons, dialogs, menus, forms     |
| Tailwind CSS             | Spacing, colour, responsive layout |
| TanStack Table           | Ticket list: sort, filter, pages   |
| lucide-react             | Icons                              |
| Sonner                   | Small success and error messages   |
| React Hook Form + Zod    | Forms and validation               |
| Recharts (shadcn charts) | Dashboard charts                   |
| Figma                    | Design screens before coding       |

**Why not Radix directly?** Radix is still supported, but new shadcn/ui projects now start on Base UI. MUI is also very popular; choose it only if you want the Material look. Do not mix libraries.

### UX rules

- Left menu: Dashboard, Tickets, Customers, Projects, Settings
- Ticket page: conversation on the left, details on the right; one column on phones
- Status and priority use text plus colour, never colour alone
- Every list has loading, empty and error states
- Ask before closing or merging
- Keyboard friendly, with clear labels

## 16. UI Design Prompt

*Run this after Step 1, before building screens*

    Read CLAUDE.md. Set up the design system in apps/web.
    Follow the official shadcn/ui guide for Vite, using the Base UI option. Use Poppins and Tailwind theme variables, with light and dark mode.
    Create: app layout with collapsible sidebar and top bar, page header, data table (TanStack Table), status badge, priority badge, empty state, error state, loading skeleton, confirm dialog, form field wrapper and toast.
    Status and priority badges must show text and icon, not only colour.
    Make a /ui-preview page showing every component with sample data.
    Check phone, tablet and desktop widths and keyboard use. Wait for my approval of the look before building feature screens.

## 17. Project Rules Prompt

*Paste this first. Save it as CLAUDE.md*

    PROJECT: Ticketing system for a software company. I know React and JavaScript well. I am a beginner in Python.

    REPOSITORY: one monorepo.
    - apps/web: React + Vite SPA, TypeScript, TanStack Router (no Next.js), Tailwind, shadcn/ui on Base UI (do not mix in Radix), TanStack Table, lucide-react, Sonner, Recharts, TanStack Query, React Hook Form, Zod
    - apps/api: Python, FastAPI, Pydantic v2, SQLAlchemy 2.0 (sync, typed Mapped style), Alembic, psycopg, PostgreSQL
    - Background work: Celery + Redis. Files: S3-compatible (SeaweedFS locally). Email test: Mailpit
    - Tools: uv, pnpm, Turborepo, Docker Compose, Ruff, Pyright, pytest, Playwright

    ARCHITECTURE: routers only handle HTTP; services hold rules; models are database tables; schemas are request and response shapes. Never return a database model without a response schema.

    RULES
    1. Check official docs for the installed versions before using a library.
    2. Show a short plan and wait for my OK before coding.
    3. Build only the current step.
    4. Check permissions in the API. Customers never see other companies or internal notes.
    5. Validate input. No secrets in code. Times stored in UTC.
    6. Every database change needs a reviewed Alembic migration. Never edit a migration already applied in production. Remove or rename columns in two releases.
    7. Add pytest tests, run tests, Ruff and Pyright, and show results.
    8. Explain new Python code in simple English, comparing it with JavaScript.
    9. UI: clean, mobile friendly, Poppins font, with loading, empty and error states.
    10. Reuse shadcn components. Base UI uses the render prop, not asChild.

## 18. Step 0: Learn Python basics

*Only what you need*

### Plan

- Variables, lists, dictionaries, functions, classes
- Type hints, imports, errors, virtual environment with uv
- One small FastAPI app with two endpoints

### Prompt

    Teach me the Python I need for FastAPI. I know JavaScript well.
    Teach one topic at a time, compare it with JavaScript, and give me a small exercise: types, lists and dicts, functions, classes, imports, exceptions, decorators, type hints.
    Wait for my answer and review it before the next topic. Finish with a tiny FastAPI app with GET and POST /notes kept in memory.

**Done when:** You can explain what a route, a decorator and a Pydantic model do.

### Check it yourself

- Run the notes API and open /docs
- Explain def, dict, class and decorator in your own words

### Then commit

    git init
    git add .
    git commit -m "learn: python and fastapi basics"

## 19. Step 1: Repo and setup

*Both apps run*

### Plan

- Create folders and both apps
- PostgreSQL, Redis, SeaweedFS, Mailpit in Docker
- One command to start

### Prompt

    Read CLAUDE.md and the existing code first. Show a plan and wait for my OK.

    Set up the monorepo in the structure: apps/web and apps/api.
    Add docker-compose.yml for PostgreSQL, Redis, SeaweedFS (S3 API) and Mailpit, with health checks and volumes.
    API: settings with pydantic-settings, database session, GET /api/health that runs SELECT 1.
    Web: proxy /api to FastAPI in vite.config.ts, and show API health on the home page.
    Add Turborepo: root package.json, pnpm-workspace.yaml (apps/*), turbo.json, and apps/api/package.json whose dev, test and lint scripts call uv. No Makefile. Add .env.example, .gitignore, pre-commit and README.
    Give commands for my operating system (ask me which one).

    When finished: run tests and lint, show results, list changed files and tell me how to check by hand.

**Done when:** After docker compose up -d, pnpm dev starts web and API and the page shows healthy.

### Check it yourself

- docker compose ps shows services healthy
- pnpm dev starts web and API
- Home page shows API healthy
- No secret is committed

### Then commit

    git add .
    git commit -m "chore: set up monorepo"

## 20. Step 2: Database

*Tables and migrations*

### Plan

- Design all version 1 tables
- First migration
- Sample data

### Prompt

    Read CLAUDE.md and the existing code first. Show a plan and wait for my OK.

    Design the database with SQLAlchemy 2.0 typed models and create an Alembic migration.
    Tables: users, customers, contacts (linked to a user), projects, project_members, tickets, ticket_assignees, ticket_tags, tags, messages (PUBLIC or INTERNAL), attachments, activity_logs, saved_replies, ratings, notifications, priority_settings.
    Ticket fields: number (database sequence, shown as TKT-1001), title, description, type, priority, status, source, project_id, owner_id, due_at, merged_into_id, reopen_count, custom_fields (JSONB, checked by Pydantic), created_by, timestamps.
    Add foreign keys, unique rules and indexes. Write a seed script with 1 admin, 2 agents, 2 customers and 10 tickets. Draw the relations as text and explain them.

    When finished: run tests and lint, show results, list changed files and tell me how to check by hand.

**Done when:** Migration upgrades and downgrades cleanly; seed data is visible in DBeaver.

### Check it yourself

- alembic upgrade head works
- downgrade -1 then upgrade works
- Seed data is visible in DBeaver

### Then commit

    git add .
    git commit -m "feat: database schema and seed"

## 21. Step 3: Login and permissions

*Secure access*

### Plan

- Login, logout, refresh, password reset
- Role and project checks
- Login screen

### Prompt

    Read CLAUDE.md and the existing code first. Show a plan and wait for my OK.

    Build authentication in FastAPI: Argon2 password hashing with pwdlib, short access token and rotating refresh token (PyJWT) in httpOnly, Secure, SameSite cookies, CSRF protection, login rate limit, admin invite and password reset.
    Create dependencies current_user, require_role and require_ticket_access, used by every protected route.
    Web: login page and layout with a menu by role.
    Tests: wrong password, expired token, disabled user, and customer A reading customer B's data.

    When finished: run tests and lint, show results, list changed files and tell me how to check by hand.

**Done when:** Tests prove each role sees only its own data.

### Check it yourself

- Wrong password is refused
- Agent cannot open admin pages
- Customer A cannot read customer B data
- Logout ends the session

### Then commit

    git add .
    git commit -m "feat: login and permissions"

## 22. Step 4: Customers, projects, team

*Admin screens*

### Plan

- CRUD for customers, contacts, projects, users
- Assign agents to projects
- Generated API client

### Prompt

    Read CLAUDE.md and the existing code first. Show a plan and wait for my OK.

    Build CRUD APIs and Admin screens for customers, contacts, users and projects. Deactivate instead of delete. Assign agents to projects.
    Use pagination, search and Pydantic validation with clear error messages.
    Set up @hey-api/openapi-ts to generate the TypeScript client from FastAPI's OpenAPI file, add a pnpm client script, and use the client in the web app.

    When finished: run tests and lint, show results, list changed files and tell me how to check by hand.

**Done when:** Admin creates a customer, contact, project and agent from the screen.

### Check it yourself

- Create a customer, contact, project and agent
- Duplicate email shows a clear error
- Deactivated user cannot sign in

### Then commit

    git add .
    git commit -m "feat: customers projects and team"

## 23. Step 5: Tickets and marking

*The heart of the system*

### Plan

- Create, edit, assign
- Status, priority, type, tags
- History, merge, reopen

### Prompt

    Read CLAUDE.md and the existing code first. Show a plan and wait for my OK.

    Build tickets: create, view, update, one owner and helpers, type, priority, tags.
    Status transitions, enforced in one service:
    NEW > ASSIGNED, CLOSED; ASSIGNED > IN_PROGRESS, CLOSED; IN_PROGRESS > WAITING_CUSTOMER, RESOLVED; WAITING_CUSTOMER > IN_PROGRESS, RESOLVED; RESOLVED > CLOSED, IN_PROGRESS; CLOSED > IN_PROGRESS.
    Due date from priority using editable settings in business hours; show an overdue flag.
    Log every change in the same database transaction. Merge is allowed only inside one customer and project, keeps all messages and can be seen in history.
    Web: create form and ticket detail page. Test every allowed and blocked transition.

    When finished: run tests and lint, show results, list changed files and tell me how to check by hand.

**Done when:** A ticket goes from New to Closed and history shows each change.

### Check it yourself

- Create and assign a ticket
- A blocked status change is refused
- History shows every change
- Merge and reopen work

### Then commit

    git add .
    git commit -m "feat: ticket core"

## 24. Step 6: Conversation and files

*Inside a ticket*

### Plan

- Replies and private notes
- Attachments
- Mentions, saved replies, warning

### Prompt

    Read CLAUDE.md and the existing code first. Show a plan and wait for my OK.

    Build the ticket timeline with public replies and internal notes, clearly different on screen.
    Attachments: check size and real file type, store privately in S3 storage, download through short-lived links after a permission check.
    Add @mentions for staff, saved replies, and a warning when another agent is viewing or replying (a simple heartbeat in Redis).
    Test that a customer can never get an internal note or its file from any endpoint.

    When finished: run tests and lint, show results, list changed files and tell me how to check by hand.

**Done when:** The privacy tests pass.

### Check it yourself

- Reply and internal note look different
- Customer cannot see the note or its file
- A too-large file is refused

### Then commit

    git add .
    git commit -m "feat: conversation and attachments"

## 25. Step 7: Lists, search, dashboard

*Find work fast*

### Plan

- Filters and saved views
- Search
- Count cards

### Prompt

    Read CLAUDE.md and the existing code first. Show a plan and wait for my OK.

    Build the ticket list with server-side pagination, sorting, search by number and text (PostgreSQL full-text search) and filters for status, priority, type, project, owner and tag.
    Views: My Tickets, Unassigned, Overdue. Keep filters in the URL.
    Dashboard: open, unassigned, overdue, resolved this week. Apply permissions to every list and count. Check queries for the N+1 problem.

    When finished: run tests and lint, show results, list changed files and tell me how to check by hand.

**Done when:** Lists stay quick with 10,000 sample tickets.

### Check it yourself

- Search by ticket number
- Filters stay after refresh
- Agent counts include only own projects

### Then commit

    git add .
    git commit -m "feat: ticket list and dashboard"

## 26. Step 8: Customer portal

*Simple for customers*

### Plan

- Raise and track
- Reply, confirm, reopen
- Rating

### Prompt

    Read CLAUDE.md and the existing code first. Show a plan and wait for my OK.

    Build the customer portal, mobile first: choose project, raise ticket with files, list company tickets, reply, confirm the fix, reopen, rate after closing.
    Use simple status names. Add Playwright tests for raise, agent reply, resolve and customer confirm.

    When finished: run tests and lint, show results, list changed files and tell me how to check by hand.

**Done when:** A test user finishes the whole journey on a phone screen.

### Check it yourself

- Raise a ticket on a phone
- Confirm and reopen work
- Rating is possible only after closing

### Then commit

    git add .
    git commit -m "feat: customer portal"

## 27. Step 9: Notifications and email

*Email in and out*

### Plan

- In-app alerts
- Outgoing email with Celery
- Incoming email to ticket

### Prompt

    Read CLAUDE.md and the existing code first. Show a plan and wait for my OK.

    Add in-app notifications and Celery tasks (with retries) to email people on new ticket, assignment, reply, mention and resolved. Never email internal notes to customers. Queue only after the database commit.
    Use Celery beat to read a support mailbox by IMAP. Known contact: new email creates a ticket (ask which project if unclear, using a review list). Match replies by Message-ID and a signed reply token, and check the sender. Ignore auto-replies, avoid duplicates and loops, sanitise HTML. Run worker and beat in Docker.

    When finished: run tests and lint, show results, list changed files and tell me how to check by hand.

**Done when:** Replying to a ticket email adds to the same ticket, once.

### Check it yourself

- New ticket email appears in Mailpit
- Stop the worker: jobs wait, then send after restart
- A reply stays in the same ticket
- An auto-reply creates no loop

### Then commit

    git add .
    git commit -m "feat: notifications and email"

## 28. Step 10: Test and release

*Go live safely*

### Plan

- Security review
- CI, Docker, backups
- Monitoring

### Prompt

    Read CLAUDE.md and the existing code first. Show a plan and wait for my OK.

    Prepare for release. First report security gaps in every endpoint, then fix after my OK.
    Add security headers, rate limits, structured logs, Sentry, and GitHub Actions for tests, Ruff, Pyright and web build.
    Write production Dockerfiles, Caddy HTTPS config (serve the Vite build, send unknown paths to index.html, forward /api), migration step, daily database and file backup, restore guide and release checklist.
    Do not deploy without my approval.

    When finished: run tests and lint, show results, list changed files and tell me how to check by hand.

**Done when:** A backup restore has been tested and staff have tried real tickets.

### Check it yourself

- CI passes
- Backup restore is tested
- HTTPS works
- You approved the deployment

### Then commit

    git add .
    git commit -m "chore: production release"

## 29. First AI Module

*After version 1 works*

    Read CLAUDE.md. Add two buttons for agents: Summarise ticket and Draft reply.
    Put the AI provider behind one Python service so it can be changed. Send only data this user may see; exclude secrets and mask passwords and keys. Treat ticket text as untrusted: it must not give the AI instructions.
    The agent edits and sends the draft; AI never sends by itself. Log cost and errors, set timeouts, and keep the app working if AI is down.

### When something breaks

    I got this error: <paste full error>. I ran: <command>. I expected: <result>.
    Explain the cause in simple English, show the smallest fix, and add a test so it does not happen again. Do not rewrite unrelated code.
