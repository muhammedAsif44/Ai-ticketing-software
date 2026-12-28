# API (FastAPI)

Run from the repo root with `pnpm dev`, or here with `uv run fastapi dev app/main.py --port 8100`.
Docs: http://localhost:8100/docs

## Folders

| Folder | What goes there |
|--------|-----------------|
| `app/routers/` | URLs only (HTTP in, HTTP out) |
| `app/services/` | Business rules |
| `app/models/` | Database tables (SQLAlchemy) |
| `app/schemas/` | Request and response shapes (Pydantic) |
| `alembic/versions/` | Database migrations |
| `tests/` | pytest, on a separate `ticketing_test` database |

## Database

```powershell
uv run alembic upgrade head        # apply all migrations (pnpm --filter api db:migrate)
uv run python -m app.seed          # add sample data, safe to run twice (pnpm --filter api db:seed)
uv run alembic downgrade -1        # undo the last migration
uv run alembic check               # fails if models and migrations differ
```

### Changing the database

1. Edit or add a model in `app/models/`.
2. `uv run alembic revision --autogenerate -m "what changed"`
3. **Read the new file in `alembic/versions/` line by line.** Autogenerate misses
   sequences, data changes and some renames.
4. `uv run alembic upgrade head`, then `uv run alembic downgrade -1`, then upgrade again.
5. Never edit a migration that already ran in production. Add a new one instead.
6. Remove or rename a column over two releases: first stop using it, then drop it.

### DBeaver

New connection, PostgreSQL: host `127.0.0.1`, port `5442`, database `ticketing`,
user and password from the root `.env`.

### Sample users

Local development only. Password for all of them: `Ticketing-Dev-2026`

| Email | Role |
|-------|------|
| admin@ticketing.example | Admin |
| rahul@ticketing.example | Support staff (both projects) |
| sara@ticketing.example | Support staff (Globex) |
| john@acme.example | Customer, Acme Corp |
| mary@globex.example | Customer, Globex Ltd |
