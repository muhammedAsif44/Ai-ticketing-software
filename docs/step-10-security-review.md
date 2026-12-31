# Step 10, part 1: security review

Reviewed code: commit `056d9e6`, branch `step-10-security-review`. Report only; no app code changed.

**How it was checked.** All 64 API endpoints and the services behind them were read,
plus the email, worker, storage and config code. "Proven" below means a temporary
test reproduced the gap (9 of 9 passed, then the test file was deleted). "From
reading" means it was not run. Package audits (`pnpm audit --prod`, `uv audit`)
found no known vulnerabilities. This is a code review, not a penetration test, and
no production server, mail provider or file storage exists to check yet.

## Short answer

Customers could not reach another company's data or internal notes through the API.
The serious gaps are in **custom staff roles**, **incoming email** and **missing
production protections**.

## Status

The review below describes commit `056d9e6`. Since then, on this branch:

- **H1, H2 fixed**, with tests in `apps/api/tests/test_security_fixes.py`. The user
  list also no longer shows contacts of companies the viewer may not see (found
  while planning the fix).
- **H3 fixed in code.** Set `MAIL_AUTH_SERVER` to the mail provider's name in
  production, and confirm the provider removes `Authentication-Results` headers
  that senders add under its name.
- **M1 to M7 fixed** on branch `step-10-medium-fixes`, with tests in
  `apps/api/tests/test_security_hardening.py`. Still to do in part 4: security
  headers for the web pages (Caddy), passing the real client address to the API
  (the per-computer limits need it), and `ENVIRONMENT=production` in the images.
- **Part 4 done**, in `docker-compose.prod.yml` and `deploy/`: web security
  headers, the real client address, `ENVIRONMENT=production`, a Redis password.
- **H4 fixed for the production setup.** Storage has keys, so requests without a
  signature are refused (checked on a local copy of the live stack). Local
  development storage is still open, on your computer only.
- **The other smaller items are open**, except email addresses in logs.

## Fix before release

| # | Gap | Who can use it | Proof | Fix |
|---|---|---|---|---|
| H1 | A custom role limited to its team's projects, with "Invite people", can create a customer login in **any** company and so read that company's tickets. With "Edit users" it can also rename or deactivate any company's contacts. | Staff with such a role | Proven | In `services/users.py`, check the company is visible to the person inviting or editing. |
| H2 | Internal note text is sent in notifications (and mention emails) to staff whose role has **no "See internal notes" right**. | Staff with such a role who own, help on, or are mentioned on a ticket | Proven (notification) | In `services/notify.py` and `_mentioned`, include only people who may read notes. |
| H3 | An incoming email is refused only when it says `dmarc=fail`. With no result at all it is trusted, so a forged "From" address raises a ticket as that customer. | Anyone who knows a contact's address, if the mail provider does not block forgeries | Proven (app side) | Require `dmarc=pass` from your mail provider's header. Needs the provider chosen. |
| H4 | File storage: locally, a download link works with its signature removed. | Anyone who can reach the storage and knows a file address | Seen in manual testing | Private bucket in production, and test that unsigned requests are refused. |

H1 and H2 need a custom role. With only Admin, Support staff and Customer they
do not apply.

## Fix in part 2

| # | Gap | Proof | Fix |
|---|---|---|---|
| M1 | No security headers (content security policy, no-sniff, frame protection, HTTPS-only). | Proven (API) | Add in the API and in Caddy. |
| M2 | Rate limits exist only on login and password reset. Nothing limits tickets, replies (each sends email), uploads or invites. Reset requests are limited per email, not per computer. | Proven (reset) | Add limits per user and per IP. |
| M3 | Upload size is checked **after** the whole request is received, so a very large request fills disk or memory. Incoming email has no size cap either. | From reading | Body size limit in Caddy and the API; size cap when reading mail. |
| M4 | A line break in a ticket title is accepted, then building the email fails. It stays "waiting" and is retried every 5 minutes for ever. A line break in a person's name is likely to do the same. | Proven (title) | Refuse line breaks in one-line fields; mark an email failed if it cannot be built. |
| M5 | Customers see staff tags, in the API and on the ticket page. | Proven | Send tags to staff only, unless you want customers to see them. |
| M6 | `/docs` and `/openapi.json` are open without login. | Proven | Turn off in production. |
| M7 | Production accepts the example `JWT_SECRET`. `ENVIRONMENT` defaults to development, so a forgotten setting lets the sample-data script create users with a known password. | From reading | Refuse example secrets; make `ENVIRONMENT` required in production images. |

## Smaller items

All from reading.

- The login limit is checked before and counted after the password check, so many
  requests sent at once can get more than 5 tries.
- Rate limits allow everything when Redis is down (a deliberate choice; add an alert).
- Staff with a team-only role see tag names and staff names from all projects.
- Email reply tokens never expire. The sender address must still match.
- Failed emails log the recipient's address (decide this with structured logs).
- Production Redis must have a password or be reachable only inside the server.
- There is no "change my password" or "sign out everywhere" for a signed-in user.

## What is already good

- Every change request needs a CSRF header; a route cannot forget it.
- Login cookies are hidden from JavaScript; refresh tokens rotate and detect reuse.
- Passwords use Argon2; a wrong email takes as long as a wrong password.
- Customers are limited to their company in one place (`services/access.py`), and
  other companies get "not found".
- Nobody can give a role rights they do not have.
- Uploaded file types are read from the content, and files always download.
- Email text is stored as plain text, and the web app does not render raw HTML.
- Login redirects stay inside the app. Error messages do not repeat input.

## Endpoints checked

| Area | Count | Access rule | Notes |
|---|---|---|---|
| health | 1 | Public | OK |
| auth | 7 | Public or signed in | M2, smaller items |
| users | 4 | users right | H1 |
| roles | 4 | roles right | OK |
| customers, contacts | 7 | customers right + visibility | OK |
| projects | 6 | projects right + visibility | OK |
| tickets | 15 | tickets right + visibility; history staff only | M2, M4, M5 |
| conversation (messages, files, presence) | 6 | Ticket visibility; notes by right | H2, M2, M3 |
| saved replies, tags | 5 | Staff only | Smaller items |
| dashboard, notifications | 4 | Own data | H2 |
| inbound emails | 3 | Staff + "raise tickets" | H3 |
| settings | 2 | settings right | OK |
