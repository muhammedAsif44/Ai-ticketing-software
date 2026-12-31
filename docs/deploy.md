# Running the live system

One Linux server with Docker. Caddy is the only part reachable from outside; it
gets the HTTPS certificate itself. Nothing here deploys automatically.

## Before the first install

- A server with Docker Engine and the Compose plugin. 2 CPUs and 4 GB of memory
  is a sensible start (an estimate; it has not been load tested).
- A domain whose DNS record points at the server.
- Ports 80 and 443 open. Close everything else except SSH.
- An email provider for outgoing mail, and a support mailbox if customers
  should be able to reply by email.

## First install

```sh
git clone <your repository> ticketing && cd ticketing
cp .env.production.example .env.production
chmod 600 .env.production
nano .env.production        # fill it in; the file explains each line
alias dc='docker compose -f docker-compose.prod.yml --env-file .env.production'
dc up -d --build
dc exec api python -m app.create_admin you@company.com "Your Name"
```

Then open your domain and sign in. Invite everyone else from the app. Do not
run the sample data script; it refuses to run in production.

Keep a copy of `.env.production` somewhere safe, such as a password manager.

## Updating to a new version

Go through [release-checklist.md](release-checklist.md). It starts with a
backup: `dc exec backup backup`.

```sh
git pull
export RELEASE=$(git rev-parse --short HEAD)
dc build
dc run --rm migrate         # the database update step
dc up -d
dc ps                       # everything should be healthy or running
```

If the database update fails, stop there: the old version is still running.

`export RELEASE=...` applies to that shell only. Put the same value in
`.env.production` so later commands use the same images.

### Going back

Set `RELEASE` to the previous value and run `dc up -d --no-build`. This works
while the old code can use the new database, which is why columns are renamed
or removed over two releases. The old images must still be on the server.

## Day to day

```sh
dc ps
dc logs -f api worker        # one JSON line per event
dc restart api
```

- Never run `dc down -v`: `-v` deletes the database, files and certificates.
- Change `.env.production`, then `dc up -d` to apply it.
- The database keeps its password from the first start. To change
  `POSTGRES_PASSWORD` later, change it inside the database too.

## Backups

The `backup` service saves the database and attached files every day. Set up
the off-server copy in `.env.production` before real use. See
[restore.md](restore.md). `dc ps` shows `backup` as unhealthy when there has
been no good backup for 26 hours.

## How it is protected

| Part | Protection |
|---|---|
| Database, Redis, storage, API | No ports open to the outside |
| Redis | Password |
| File storage | Refuses requests without a signature; links expire after 60 seconds |
| Web pages | HTTPS only, content security policy, no framing |
| API | Docs pages off, secure cookies, refuses example secrets |

## Not done yet

- Nothing emails you when a backup fails. Check `dc ps` (see the checklist).
- No outside monitor tells you the site is down. Point an uptime service at
  `https://<your domain>/api/health`.
