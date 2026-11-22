# DevOps & CI/CD Guide – Kithulgala Rafting Platform

This guide explains **how to host all three apps** (Landing Page, Mobile-First Admin PWA, and FastAPI Backend) and **how CI/CD works** step-by-step so you can build real DevOps skills while running production smoothly.

---

## 1. Architecture Overview

```
                    Internet (HTTPS :443)
                             │
                       ┌─────▼─────┐
                       │   Caddy   │  (Auto-HTTPS via Let's Encrypt)
                       └─────┬─────┘
          ┌──────────────────┼──────────────────┐
          │                  │                  │
  www.yourdomain.com   admin.yourdomain.com   api.yourdomain.com
          │                  │                  │
    ┌─────▼─────┐      ┌─────▼─────┐      ┌─────▼─────┐
    │  web:3000 │      │ admin:3001│      │  api:8000 │
    │ (Next.js) │      │ (Next PWA)│      │ (FastAPI) │
    └─────┬─────┘      └───────────┘      └──┬─────┬──┘
          │                                  │     │
          └────── internal revalidate ───────┘     │
                                                   │
                                     ┌─────────────┴─────────────┐
                                     │                           │
                               ┌─────▼─────┐              ┌──────▼──────┐
                               │ Redis:6379│              │MongoDB Atlas│
                               │  + Worker │              │  (Managed)  │
                               └───────────┘              └─────────────┘
```

### Why this architecture is great for learning & production
- **Single VPS (~$5–$10/mo, e.g. Hetzner / DigitalOcean / Contabo)** runs all 3 containers + Caddy + Redis.
- **MongoDB Atlas (Free M0 tier)** handles database hosting, TLS, and backups.
- **Caddy** automatically obtains and renews free Let's Encrypt SSL certificates with zero manual certbot cron jobs.
- **GitHub Container Registry (GHCR)** stores your versioned Docker images for free.
- **Zero-build VPS**: Your VPS never compiles Node or Python. GitHub Actions builds the Docker images, pushes them to GHCR, and the VPS just pulls and restarts containers.

---

## 2. Three Repositories (Clean Separation)

| Folder | Recommended GitHub Repo | Container Image |
|---|---|---|
| `White-water-Rafting-Kithulgala` | `kithulgala-api` (or keep current name) | `ghcr.io/<you>/kithulgala-api` |
| `kithulgala-rafting-frontend` | `kithulgala-web` | `ghcr.io/<you>/kithulgala-web` |
| `kithulgala-rafting-admin` | `kithulgala-admin` | `ghcr.io/<you>/kithulgala-admin` |

---

## 3. One-Time VPS Setup (15 minutes)

### Step A: Point DNS records to your VPS IP
In your domain registrar (Cloudflare, Namecheap, etc.), add three `A` records pointing to your VPS public IP:
- `www` → `<VPS_IP>`
- `admin` → `<VPS_IP>`
- `api` → `<VPS_IP>`

### Step B: Bootstrap the VPS
SSH into your Ubuntu 22.04/24.04 VPS as `root` and run the provided script:
```bash
bash deploy/bootstrap-vps.sh
```
This installs Docker, configures UFW firewall (only ports 22, 80, 443 open), enables `fail2ban` + unattended security updates, and creates a non-root `deploy` user.

### Step C: Create an SSH key for GitHub Actions
On your local machine:
```bash
ssh-keygen -t ed25519 -C "github-actions-kithulgala" -f ~/.ssh/kithulgala_deploy
```
- Copy `~/.ssh/kithulgala_deploy.pub` into `/home/deploy/.ssh/authorized_keys` on the VPS.
- Save the private key (`~/.ssh/kithulgala_deploy`) as the GitHub Secret `VPS_SSH_KEY`.

### Step D: Copy production config to `/opt/kithulgala` on the VPS
```bash
scp deploy/docker-compose.prod.yml deploy@<VPS_IP>:/opt/kithulgala/docker-compose.yml
scp deploy/Caddyfile deploy@<VPS_IP>:/opt/kithulgala/Caddyfile
scp deploy/.env.production.example deploy@<VPS_IP>:/opt/kithulgala/.env
```
SSH in as `deploy`, edit `/opt/kithulgala/.env` with real secrets (`openssl rand -base64 48`), and lock permissions:
```bash
chmod 600 /opt/kithulgala/.env
```
Log the VPS into GHCR (use a GitHub Personal Access Token with `read:packages` scope):
```bash
echo "<YOUR_GHCR_PAT>" | docker login ghcr.io -u <YOUR_GITHUB_USERNAME> --password-stdin
```

---

## 4. Configure GitHub Actions CI/CD (In All 3 Repos)

Each repository already has two workflows under `.github/workflows/`:
1. **`ci.yml`** (Continuous Integration) — Runs on every Pull Request and push. Checks types, linting, tests, and verifies the production build succeeds before merging.
2. **`deploy.yml`** (Continuous Deployment) — Runs on push to `main` (or manual trigger). Builds the Docker image, pushes it to `ghcr.io` tagged with both the Git commit SHA and `latest`, then SSHes into the VPS to pull and restart that specific service.

### Required GitHub Secrets (Settings → Secrets and variables → Actions → Secrets)
Add these to all 3 repositories (or as Organization Secrets):
- `VPS_HOST` — Your VPS IP address or hostname
- `VPS_USER` — `deploy`
- `VPS_SSH_KEY` — Contents of `~/.ssh/kithulgala_deploy` (private key)

### Required GitHub Variables (Settings → Secrets and variables → Actions → Variables)
- In **`kithulgala-rafting-frontend`** (web):
  - `NEXT_PUBLIC_API_URL` = `https://api.yourdomain.com/api/v1`
  - `NEXT_PUBLIC_ADMIN_URL` = `https://admin.yourdomain.com`
- In **`kithulgala-rafting-admin`** (admin):
  - `NEXT_PUBLIC_API_URL` = `https://api.yourdomain.com/api/v1`
  - `NEXT_PUBLIC_SITE_URL` = `https://www.yourdomain.com`

> **Why Variables instead of Secrets for `NEXT_PUBLIC_*`?** Because Next.js bakes `NEXT_PUBLIC_*` values into the browser JavaScript bundle at Docker build time. They are public URLs, not secrets.

---

## 5. Create the First Admin User

Once the API container is running on your VPS, run:
```bash
cd /opt/kithulgala
docker compose exec api python -m app.scripts.create_admin \
  --email owner@yourdomain.com \
  --name "Business Owner" \
  --role SUPER_ADMIN
```
It will prompt for a password (min 8 chars) and hash it with Argon2id in MongoDB.

---

## 6. Day-2 DevOps Skills to Practice

1. **Instant Rollback**: Every deploy tags the image with its Git SHA (`ghcr.io/<you>/kithulgala-web:<sha>`). If a release breaks, set `WEB_TAG=<previous_sha>` in `/opt/kithulgala/.env` and run `docker compose up -d web`.
2. **Viewing Live Logs**:
   ```bash
   docker compose logs -f --tail=100 api web admin caddy
   ```
3. **Health Checks**:
   - `curl https://api.yourdomain.com/healthz` (liveness)
   - `curl https://api.yourdomain.com/readyz` (verifies MongoDB connectivity)
4. **Branch Protection**: In GitHub → Settings → Branches → Add rule for `main` → require status checks (`ci.yml`) to pass before merging PRs.
5. **Uptime Monitoring**: Add free monitors on UptimeRobot or BetterStack pointing to `https://www.yourdomain.com` and `https://api.yourdomain.com/readyz`.
