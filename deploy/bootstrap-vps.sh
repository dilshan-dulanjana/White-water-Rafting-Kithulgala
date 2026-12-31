#!/usr/bin/env bash
# Prepares a new Ubuntu 24.04 server, once. Safe to run again.
#   1. From your computer:  scp -r deploy root@SERVER:/root/
#   2. On the server:       DEPLOY_KEY="ssh-ed25519 AAAA... github" bash /root/deploy/bootstrap-vps.sh
# DEPLOY_KEY is the PUBLIC half of the key GitHub Actions uses. Your own key must already
# be in /root/.ssh/authorized_keys, because password sign-in is switched off.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
app=/opt/kithulgala
[ "$(id -u)" = 0 ] || { echo "Run this as root" >&2; exit 1; }
[[ "${DEPLOY_KEY:-}" == ssh-* ]] || { echo "Set DEPLOY_KEY to the public key" >&2; exit 1; }
[ -s /root/.ssh/authorized_keys ] || { echo "Add your own SSH key first, or you will be locked out" >&2; exit 1; }

echo "== Updates and packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get upgrade -yq
apt-get install -yq ca-certificates curl ufw fail2ban unattended-upgrades cron
cat >/etc/apt/apt.conf.d/20auto-upgrades <<'CONF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
CONF

echo "== Docker, from its own signed repository"
if ! command -v docker >/dev/null; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  # shellcheck source=/dev/null
  . /etc/os-release
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $VERSION_CODENAME stable" \
    >/etc/apt/sources.list.d/docker.list
  apt-get update -q
  apt-get install -yq docker-ce docker-ce-cli containerd.io docker-compose-plugin
fi

echo "== Files and the deploy user"
id deploy >/dev/null 2>&1 || adduser --disabled-password --gecos "" deploy
usermod -aG docker deploy
install -d -o deploy -g deploy -m 750 "$app"
cp -R "$here/Caddyfile" "$here/deploy.sh" "$here/backup.sh" "$here/monitoring" "$app/"
cp "$here/docker-compose.prod.yml" "$app/docker-compose.yml"
chmod -R a+rX "$app/monitoring" "$app/Caddyfile" # read by containers with other users
chmod 750 "$app/deploy.sh" "$app/backup.sh"
[ -f "$app/.env" ] || cp "$here/.env.production.example" "$app/.env"
chown -R deploy:deploy "$app"
chmod 600 "$app/.env"
# This key can start a release and nothing else: no shell, no tunnels.
install -d -o deploy -g deploy -m 700 /home/deploy/.ssh
echo "command=\"$app/deploy.sh\",restrict $DEPLOY_KEY" >/home/deploy/.ssh/authorized_keys
chown deploy:deploy /home/deploy/.ssh/authorized_keys
chmod 600 /home/deploy/.ssh/authorized_keys
echo "30 20 * * * deploy $app/backup.sh >>$app/backup.log 2>&1" >/etc/cron.d/kithulgala-backup # 02:00 in Sri Lanka

echo "== Firewall and SSH"
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443
ufw --force enable
cat >/etc/ssh/sshd_config.d/10-hardening.conf <<'CONF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
X11Forwarding no
CONF
sshd -t && systemctl reload ssh
systemctl enable --now fail2ban

cat <<DONE

Ready. What is left, on this server:
  1. Fill in $app/.env
  2. Sign in to the image registry as the deploy user, with a GitHub token that has only read:packages:
       su - deploy -c "docker login ghcr.io -u YOUR_GITHUB_NAME"
  3. Run the Deploy workflow of the API, then web, then admin. Then start the front door:
       cd $app && su deploy -c "docker compose --env-file .env --env-file releases.env up -d"
DONE
