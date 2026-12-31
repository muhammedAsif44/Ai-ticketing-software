# Release checklist

Copy this list into the release's pull request or ticket and tick it off.

## First release only

- [ ] `.env.production` filled in and saved in a password manager
- [ ] Off-server backup bucket set, private; `dc exec backup backup` shows no warning
- [ ] A full restore practised from the off-server copy ([restore.md](restore.md))
- [ ] Outgoing email arrives, not in spam (SPF, DKIM and DMARC set for your domain)
- [ ] If reading a mailbox: `MAIL_AUTH_SERVER` set, and a reply lands on its ticket
- [ ] Uptime monitor on `https://<domain>/api/health`
- [ ] Sentry set up and a test error seen (optional, recommended)
- [ ] Server: firewall allows only 22, 80, 443; SSH keys, no passwords; automatic updates
- [ ] Staff have tried real tickets, from a staff and a customer account

## Every release

Before

- [ ] CI is green on the commit you are releasing
- [ ] New migrations read line by line; no column removed or renamed that the old code uses
- [ ] Migration tried on a copy of production data
- [ ] New settings added to `.env.production`
- [ ] `dc ps` shows everything healthy, and `dc exec backup backup` has just finished
- [ ] Note the current `RELEASE` value, for going back
- [ ] Someone has approved the deployment

Release

- [ ] Follow "Updating to a new version" in [deploy.md](deploy.md)

After

- [ ] `dc ps`: all healthy or running
- [ ] Sign in; raise a test ticket with a file, reply, download it
- [ ] The reply's email arrives
- [ ] `dc logs api worker` and Sentry show no new errors

## Weekly

- [ ] `dc ps backup` is healthy, and the off-server bucket has yesterday's file
- [ ] Free disk space: `df -h`
