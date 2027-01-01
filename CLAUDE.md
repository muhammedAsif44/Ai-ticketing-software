PROJECT: IT Helpdesk ticketing system for one organisation (Abu Dhabi Sports Council). Plan: docs/adsc-build-plan.md. I know React and JavaScript well. I am a beginner in Python.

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
4. Check permissions in the API. Requesters see only their own tickets and never internal notes; team staff see only their teams' tickets and those they own, help on or raised.
5. Validate input. No secrets in code. Times stored in UTC.
6. Every database change needs a reviewed Alembic migration. Never edit a migration already applied in production. Remove or rename columns in two releases.
7. Add pytest tests, run tests, Ruff and Pyright, and show results.
8. Explain new Python code in simple English, comparing it with JavaScript.
9. UI: clean, mobile friendly, Poppins font, with loading, empty and error states.
10. Reuse shadcn components. Base UI uses the render prop, not asChild.
11. Write code to industry best practice: reusable and neat. Reuse or extend existing components, hooks and services before writing new ones; no copy-paste; small functions with one job; clear names; full types; follow the patterns already in the code; delete dead code; comment only what is not obvious.
