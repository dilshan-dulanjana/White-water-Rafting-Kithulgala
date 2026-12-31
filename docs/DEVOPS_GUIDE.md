# Hosting and CI/CD

## How a change reaches guests

```mermaid
flowchart LR
  pr[Pull request] --> ci[Checks]
  ci --> main[Merge to main]
  main --> again[Same checks]
  again --> image[Image tagged with the commit]
  image --> ssh[deploy.sh on the server]
  ssh --> ok{Healthy?}
  ok -- yes --> live[Live]
  ok -- no --> back[Previous version again]
```

- **Checks**: lint, types, tests, dependency audit, secrets in history, image build and vulnerability scan. In the two app repositories, browser tests also run on the whole stack.
- **Images** are built once, named after the commit, and carry a list of their contents (SBOM) and proof of where they were built. The server never builds anything.
- **deploy.sh** switches one service, waits for its health check, and goes back by itself if that fails. The job turns red either way.

## 1. What you need

- A server with Ubuntu 24.04 and at least 2 GB of memory (4 GB with monitoring)
- A MongoDB Atlas database, and an account with an email provider such as Resend with your domain verified
- One domain with four DNS records of type A pointing at the server: `www`, `admin`, `api`, and the domain itself (an empty host, or `@`), which forwards guests to `www`

**All of them must be on the same domain.** Browsers do not send the sign-in cookie between different domains, so `www.example.com` with `api.other.com` would sign people out on every reload.

## 2. Prepare the server

On your computer, create the key GitHub will use, and copy the files:

```bash
ssh-keygen -t ed25519 -N "" -C github -f kithulgala_deploy
scp -r deploy root@SERVER:/root/
ssh-keyscan -t ed25519 SERVER        # keep this output for step 3
```

On the server, as root:

```bash
DEPLOY_KEY="<contents of kithulgala_deploy.pub>" bash /root/deploy/bootstrap-vps.sh
```

This installs Docker, a firewall, automatic security updates and a nightly backup, turns off password sign-in, and limits GitHub's key to `deploy.sh`. It ends with a short list of what is left: fill in `/opt/kithulgala/.env`, and sign in to the image registry.

## 3. Set up GitHub

In **each** repository, under Settings, Secrets and variables, Actions:

| Kind | Name | Value |
|---|---|---|
| Secret | `VPS_HOST` | the server's address |
| Secret | `VPS_USER` | `deploy` |
| Secret | `VPS_SSH_KEY` | contents of `kithulgala_deploy` |
| Secret | `VPS_KNOWN_HOSTS` | the `ssh-keyscan` output |
| Variable | `DEPLOY_ENABLED` | `true`, once the server is ready |
| Variable, both apps | `NEXT_PUBLIC_API_URL` | `https://api.example.com/api/v1` |
| Variable, admin only | `NEXT_PUBLIC_SITE_URL` | `https://www.example.com` |
| Variable, both apps | `API_REPOSITORY` | `you/White-water-Rafting-Kithulgala`. **Without it the browser tests are skipped** |
| Variable, admin only | `WEB_REPOSITORY` | `you/kithulgala-rafting-frontend` |
| Secret, if the repositories are private | `STACK_READ_TOKEN` | a fine-grained token that can only read the contents of these repositories |

Then, in each repository: protect `main` (require a pull request and the CI checks), and add yourself as a required reviewer on the `production` environment if you want to approve each release.

## 4. First release

Run the **Deploy** workflow for the API, then web, then admin. Then, on the server:

```bash
cd /opt/kithulgala
alias dc='docker compose --env-file .env --env-file releases.env'
dc up -d
dc exec api python -m app.scripts.create_admin --email you@example.com --name "Your Name"
```

Sign in at the admin address, turn on your sign-in code, and create the Admin's account under Staff.

### Show it to the client, then launch

`SITE_MODE=preview` in `.env` asks search engines not to list the website while it has sample content. It is not a lock: anyone with the address can open the site.

On launch day, set `SITE_MODE=live` and run `dc up -d`. Check both states from your computer. In preview this prints `x-robots-tag: noindex, nofollow`; when live it prints nothing:

```bash
curl -sI https://www.example.com | grep -i x-robots-tag
```

## 5. Day to day

| I want to | Command, in `/opt/kithulgala` |
|---|---|
| See what is running | `dc ps` and `cat releases.env` |
| Read logs | `dc logs -f --tail 100 api worker` |
| Follow one request | search the logs for its `X-Request-ID` |
| Go back to an older version | `./deploy.sh web <commit SHA>` |
| Change a setting | edit `.env`, then `dc up -d` |
| Back up now | `./backup.sh` |
| Use new files from `deploy/` | `scp` them again, rerun `bootstrap-vps.sh`, then `dc up -d` |

**Restore a backup.** Try this once before you need it. It writes to a separate database, which you can compare before switching `MONGODB_DB_NAME`:

```bash
docker run --rm -i --env-file .env mongo:7 bash -c \
  'mongorestore --uri="$MONGODB_URI" --archive --gzip --nsFrom "kithulgala.*" --nsTo "kithulgala_restored.*"' < backups/db-DATE.gz
```

Backups stay on the server for 14 days. Copy them somewhere else as well.

## 6. Watching it

- **Is it up?** Point a free uptime monitor at `https://www.example.com/api/health` and `https://api.example.com/readyz`. It works even when the server does not, so do this first.
- **How is it doing?** `dc --profile monitoring up -d`, then `ssh -L 3002:127.0.0.1:3002 root@SERVER` and open http://localhost:3002 (user `admin`, password `GRAFANA_PASSWORD`). The dashboard shows traffic, errors and response times.
- Alert rules are in `monitoring/alerts.yml`. To receive them, add a contact point in Grafana under Alerting.

## 7. When it breaks

| You see | Look at |
|---|---|
| The API does not start | `dc logs api`. It names each missing or unsafe setting |
| Signed out on every reload | The three addresses are not on one domain, or `COOKIE_SECURE` is not `true` |
| "Blocked by CORS" | `CORS_ORIGINS` must list the exact `https://` addresses of web and admin |
| Edits do not show on the website | `REVALIDATE_SECRET` differs between API and web. Restart both after changing it |
| No emails | `dc logs worker`, then the provider's own log, then the domain's SPF and DKIM records |
| No certificate | DNS must point at the server, and ports 80 and 443 must be open |

## 8. Talking about it in an interview

Explain the choice and what it cost. Be ready to show each one in the code.

- **Why Compose, not Kubernetes?** One server fits this traffic and budget. I would move when it needs several servers or releases with no pause. Health checks, stateless containers and settings from the environment are ready for that.
- **How do you roll back?** Images are named by commit and never change. The script remembers the previous one and returns to it when the health check fails. There is an automated test for that case.
- **What if someone steals your CI key?** On the server, SSH forces that key to one script, which accepts a service name and a commit SHA and nothing else.
- **How do you trust third-party actions?** Pinned to a commit, since a tag can be moved. Job permissions are read-only unless a job needs more.
- **How do you know it works?** Rules are tested against a real database, and the path from choosing a trip to signing in to booking is tested in a phone-sized browser.
- **What would you improve?** Zero-downtime releases with two copies behind Caddy, the server described in Terraform, logs collected in one place, and backups sent off the server automatically.
