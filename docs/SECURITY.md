# Security

| Threat | What stops it |
|---|---|
| Stolen password list | Argon2id hashes. Attempts are limited per address and per account, then locked for a while |
| Guessed or stolen staff password | Optional 6-digit sign-in code (TOTP), each code usable once. The key is encrypted in the database |
| Script injected into a page | Per-request nonce CSP, HTML cleaned by the API before it is stored, no token in browser storage |
| Stolen session | 15-minute access tokens held in memory. The refresh token is an HttpOnly cookie, replaced at each use. Using an old one ends the whole session |
| Another site acting as the user | SameSite cookies, exact CORS origins, and changes need a bearer token that other sites cannot read |
| Changing the price or role in a request | The server calculates prices. Roles are read from the database on every request, so suspending someone works at once |
| An Admin promoting themselves | Only a Super Admin manages Admins, and nobody can edit their own role |
| Seeing another guest's booking | Every customer query includes the customer's own id |
| Finding out who has an account | The same answer and the same work whether or not the email exists, for sign-in and password reset |
| Malicious upload | Photos are decoded and saved again as WebP, which removes hidden data and location. 10 MB limit, random names |
| Phishing through the sign-in link | `next` accepts only paths on this website |
| Break-in to a container | Runs as a normal user, read-only files, no capabilities. Only Caddy is reachable |
| Leaked deploy key | It can only ask `deploy.sh` for a specific commit's image. No shell |
| Vulnerable dependency | pip-audit, npm audit and Trivy fail the build. Dependabot proposes updates. Actions are pinned to commits |
| Leaked secret | gitleaks checks all history. The API will not start in production with placeholder secrets |
| "Who changed this?" | Activity log of every staff change and sign-in |

## Accepted advisories

| Advisory | Why it is accepted | Remove when |
|---|---|---|
| CVE-2026-137940, Pillow 13.0.0: a crafted TIFF can crash `ImageMath` | No fixed version exists (checked 2026-12-31). The API never uses `ImageMath`, and uploads accept only JPEG, PNG, WebP and AVIF | Pillow releases a fix: update it, then delete the `--ignore-vuln` in `.github/workflows/ci.yml` |

## Before going live

- [ ] Turn on the sign-in code for every Super Admin and Admin (My account)
- [ ] Generate each secret on its own: `openssl rand -hex 32`
- [ ] In MongoDB Atlas, allow only the server's address, and give the database user access to this database only
- [ ] Publish a privacy notice: the platform stores names, emails, phone numbers and booking notes
- [ ] Have someone who did not build it test it

## When a customer asks to be deleted

1. Check that the request really comes from them, for example by replying to the email address on the account
2. Finish or cancel their open bookings
3. In the staff app, sign in as Super Admin, open Customers and choose Delete

Two things are not removed: backups, which expire after 14 days, and reasons typed when declining or cancelling, which stay in the activity log. Do not type personal details there. After restoring a backup, delete these customers again.

## If something leaks

| Leaked | Do this |
|---|---|
| `JWT_ACCESS_SECRET` | Replace it and restart the API. Access tokens stop working and renew themselves |
| `FIELD_ENCRYPTION_KEY` | Replace it. Staff must set up their sign-in codes again |
| `REVALIDATE_SECRET` | Replace it, then restart the API and web |
| Database password | Change it in Atlas and `.env`, restart, and read the activity log |
| Deploy key | Remove it from `/home/deploy/.ssh/authorized_keys` and create another |
