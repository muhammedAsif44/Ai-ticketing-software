# Backups and restore

## What is saved

| What | Where |
|---|---|
| Database (tickets, users, messages) | `backups/db/ticketing-<UTC time>.dump`, kept 14 days |
| Attached files | `backups/files/`, only ever added to |
| A second copy | Your off-server bucket, if `BACKUP_OFFSITE_*` is set |

It runs daily at `BACKUP_HOUR_UTC` (02:00 UTC), and once on first start.

**Not saved:** `.env.production`. Keep a copy in a password manager. Redis holds
only queued jobs and rate limit counts; HTTPS certificates are issued again.

Backups on the same server do not survive losing the server. Set up the
off-server copy with a **private** bucket at a different provider, and turn on
its encryption and, if offered, object versioning or locking, so that someone
who gets into the server cannot erase the history. The backups hold all your
customers' data. The files on the server are readable by `root` only.

All commands run in the project folder, with:

```sh
alias dc='docker compose -f docker-compose.prod.yml --env-file .env.production'
```

## Check or make a backup

```sh
dc ps backup                 # healthy = a good backup in the last 26 hours
dc logs --tail 20 backup
dc exec backup backup        # one now
dc exec backup restore       # list the backups
```

## Restore on the same server

Everything written after the chosen backup is lost. People cannot use the
system while this runs.

```sh
dc stop caddy api worker beat backup
dc run --rm backup restore                                   # pick one
dc run --rm backup restore ticketing-20261231T020000Z.dump --yes
dc run --rm migrate          # brings an older backup up to the current version
dc up -d
```

The replaced database is kept as `ticketing_before_<time>`. When you are sure
the restore is right, delete it:

```sh
dc exec postgres psql -U ticketing -d ticketing -c "\l"
dc exec postgres dropdb -U ticketing ticketing_before_<time>
```

If a restore fails, the current database has not been touched.

## The server is gone

1. Set up a new server as in [deploy.md](deploy.md), with your saved
   `.env.production`. Point the domain at it.
2. Do **not** run `dc up` yet. Build, then fetch the copies and restore:

```sh
dc build
dc run --rm backup sh -c 'rclone copy "offsite:$BACKUP_OFFSITE_BUCKET" /backups'
dc run --rm backup restore
dc run --rm backup restore <newest file> --yes
dc run --rm migrate
dc up -d
```

3. Sign in, open a recent ticket and download one of its files.

If `.env.production` is lost, make new secrets. The data still restores, but
everyone must sign in again and replies to older ticket emails are not matched.

## Practise it

A backup you have never restored is a guess. Every month, follow "The server is
gone" on a spare machine, then delete that machine. Set `SITE_ADDRESS=localhost`
and leave the SMTP and IMAP settings empty or fake there, so it cannot email
customers. Write down the date and how long it took.
