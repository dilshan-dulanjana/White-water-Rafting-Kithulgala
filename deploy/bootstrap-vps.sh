#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# One-time VPS bootstrap (Ubuntu 22.04/24.04). Run as root:
#   curl -fsSL https://raw.githubusercontent.com/<you>/White-water-Rafting-Kithulgala/main/deploy/bootstrap-vps.sh | bash
# or copy it over and: sudo bash bootstrap-vps.sh
#
# What it does:
#   1. updates the OS + enables automatic security updates
#   2. creates a non-root "deploy" user for GitHub Actions
#   3. installs Docker Engine + Compose plugin
#   4. firewall: only SSH, HTTP, HTTPS
#   5. hardens SSH (keys only, no root login)
#   6. creates /opt/kithulgala
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

DEPLOY_USER="${DEPLOY_USER:-deploy}"
APP_DIR="/opt/kithulgala"

echo "==> 1. System updates"
apt-get update -y && apt-get upgrade -y
apt-get install -y ca-certificates curl gnupg ufw fail2ban unattended-upgrades
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "==> 2. Deploy user"
if ! id "$DEPLOY_USER" &>/dev/null; then
  adduser --disabled-password --gecos "" "$DEPLOY_USER"
fi
mkdir -p /home/$DEPLOY_USER/.ssh
touch /home/$DEPLOY_USER/.ssh/authorized_keys
chmod 700 /home/$DEPLOY_USER/.ssh && chmod 600 /home/$DEPLOY_USER/.ssh/authorized_keys
chown -R $DEPLOY_USER:$DEPLOY_USER /home/$DEPLOY_USER/.ssh

echo "==> 3. Docker"
if ! command -v docker &>/dev/null; then
  curl -fsSL https://get.docker.com | sh
fi
usermod -aG docker "$DEPLOY_USER"     # deploy user can run docker without sudo

echo "==> 4. Firewall"
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw allow 443/udp
ufw --force enable

echo "==> 5. SSH hardening"
sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin prohibit-password/' /etc/ssh/sshd_config
systemctl reload ssh || systemctl reload sshd
systemctl enable --now fail2ban

echo "==> 6. App directory"
mkdir -p "$APP_DIR"
chown -R $DEPLOY_USER:$DEPLOY_USER "$APP_DIR"

cat <<EOF

✅ Done. Next steps (see docs/DEVOPS_GUIDE.md, Part 4):
  1. Add the GitHub Actions PUBLIC key to /home/$DEPLOY_USER/.ssh/authorized_keys
  2. Copy deploy/docker-compose.prod.yml -> $APP_DIR/docker-compose.yml
     Copy deploy/Caddyfile              -> $APP_DIR/Caddyfile
     Create $APP_DIR/.env from deploy/.env.production.example (chmod 600)
  3. As $DEPLOY_USER: echo <GHCR_PAT> | docker login ghcr.io -u <github-user> --password-stdin
  4. cd $APP_DIR && docker compose pull && docker compose up -d
EOF
