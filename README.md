# Ticketing System

Monorepo for a ticketing system.

- `apps/web`: React + Vite + TypeScript
- `apps/api`: FastAPI (Python, managed with uv)
- `docker-compose.yml`: PostgreSQL, Redis, SeaweedFS (S3 API) and Mailpit for local development

Project rules live in [CLAUDE.md](CLAUDE.md).

## Requirements

Git, Node.js 22+, pnpm, uv and Docker Desktop.

## First-time setup (Windows PowerShell)

```powershell
Copy-Item .env.example .env                    # Docker settings
Copy-Item apps/api/.env.example apps/api/.env  # API settings (same password as above)
pnpm install                     # installs Turborepo and the web app
cd apps/api; uv sync; cd ../..   # creates the Python virtual environment
uvx pre-commit install           # runs checks before each commit
```

## Daily use

```powershell
docker compose up -d           # start the services
docker compose ps              # every service should say (healthy)
pnpm --filter api db:migrate   # apply database migrations
pnpm --filter api db:seed      # first time only: sample data
pnpm dev                       # start web and API together
```

Database details (tables, migrations, DBeaver): [apps/api/README.md](apps/api/README.md).

| What | URL |
|------|-----|
| Web app (sign in) | http://localhost:5180/login |
| API docs | http://localhost:8100/docs |
| API health | http://localhost:8100/api/health |
| Mailpit (test email inbox) | http://localhost:8035 |
| SeaweedFS S3 endpoint | http://localhost:8333 |

## Sign in (local sample data)

After `pnpm --filter api db:seed`, every sample user has the password `password123`:

| Email | Role | Sees |
|-------|------|------|
| admin@ticketing.example | Admin | Everything, plus Users and Settings |
| rahul@ticketing.example | Support engineer | IT Helpdesk and Network Team tickets |
| sara@ticketing.example | Support engineer | Network Team tickets |
| john@acme.example | Requester (Finance) | Only tickets they raised |
| mary@globex.example | Requester (Events) | Only tickets they raised |

The sample data also has departments, locations, teams and a **Helpdesk manager**
role (sees every ticket). A new portal or email ticket has no team yet: an Admin
or Helpdesk manager picks one with **Change** on the ticket page. If your local
database was seeded before departments and teams existed, add them under
**Organisation** in the app.

Open the app at http://localhost:5180 (not 127.0.0.1). Locally
`apps/api/.env` sets `COOKIE_SECURE=true` and `COOKIE_SAMESITE=none`: Chrome and
Edge accept Secure cookies on `http://localhost`, and `none` keeps you signed in
inside an editor's built-in browser panel too. With the default `lax`, login
there loops back to the sign-in page. Production uses HTTPS with
`COOKIE_SECURE=true` and `COOKIE_SAMESITE=lax`; the API refuses
`COOKIE_SECURE=false` in production and `COOKIE_SAMESITE=none` without Secure.

Password-reset and invite emails arrive in Mailpit: http://localhost:8035

PostgreSQL listens on `localhost:5442` and Redis on `localhost:6389`. These are not the
default ports, so this project can run next to others. Change them in `.env` if needed.

## Languages and branding

The web app is in English and Arabic (right to left). Every screen text goes
through `t()` from `apps/web/src/lib/i18n`: the English sentence is the key and
`ar.json` holds the Arabic, so a missing translation is a type error. Use
`start`/`end` classes (`ms-2`, `text-end`), not left/right, and wrap text that
people typed in `<bdi>`. Emails, notifications and API error messages are still
English only.

`apps/web/public/adsc-logo.png` and `adsc-mark.png` are temporary copies cut
from the proposal mock-ups. Replace them with the official artwork.

## Checks

```powershell
pnpm test    # pytest for the API
pnpm lint    # Ruff + Pyright for the API, Oxlint for the web app
pnpm build   # type-check and build the web app
uvx pre-commit run --all-files
```

## Live server

See [docs/deploy.md](docs/deploy.md), [backups and restore](docs/restore.md) and
the [release checklist](docs/release-checklist.md).

## Stop

```powershell
docker compose down      # stop services, keep data
docker compose down -v   # stop services and DELETE all local data
```
