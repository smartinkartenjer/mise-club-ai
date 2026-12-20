#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 24.04 server, run as root:
#   ssh root@SERVER_IP "bash -s -- '<deploy public key>' <domain>" < deploy/server-setup.sh
# (quote the key INSIDE the remote command: ssh joins its arguments into one string for the remote shell)
# Safe to run again. It never prints secrets.
#   - Docker (Ubuntu's packages), log rotation, 2 GB swap (the box has 4 GB RAM)
#   - firewall: only SSH, HTTP and HTTPS; automatic security updates; fail2ban for SSH
#   - a `deploy` user that GitHub Actions logs in as (key only), owning /opt/mise
#   - /opt/mise/.env with generated database passwords and session keys (the Claude key is added separately)
#   - a nightly reset of both demos (03:17 Sydney summer time)
set -euo pipefail
DEPLOY_KEY="${1:?usage: server-setup.sh '<deploy public key>' <domain>}"
DOMAIN="${2:?usage: server-setup.sh '<deploy public key>' <domain>}"
export DEBIAN_FRONTEND=noninteractive

apt-get update -q
apt-get upgrade -yq
apt-get install -yq docker.io docker-compose-v2 ufw fail2ban unattended-upgrades openssl

mkdir -p /etc/docker
cat > /etc/docker/daemon.json <<'JSON'
{ "log-driver": "json-file", "log-opts": { "max-size": "10m", "max-file": "3" } }
JSON
systemctl enable --now docker
systemctl restart docker

if ! swapon --show | grep -q /swapfile; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
echo 'vm.swappiness=10' > /etc/sysctl.d/99-swappiness.conf && sysctl -q --system

ufw default deny incoming >/dev/null
ufw default allow outgoing >/dev/null
ufw allow OpenSSH >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443 >/dev/null
ufw --force enable >/dev/null
systemctl enable --now fail2ban unattended-upgrades

id deploy >/dev/null 2>&1 || useradd --create-home --shell /bin/bash deploy
usermod -aG docker deploy
install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
touch /home/deploy/.ssh/authorized_keys
grep -qxF "$DEPLOY_KEY" /home/deploy/.ssh/authorized_keys || echo "$DEPLOY_KEY" >> /home/deploy/.ssh/authorized_keys
chown deploy:deploy /home/deploy/.ssh/authorized_keys && chmod 600 /home/deploy/.ssh/authorized_keys

install -d -o deploy -g deploy /opt/mise
if [ ! -f /opt/mise/.env ]; then
  gen() { openssl rand -hex 24; }
  cat > /opt/mise/.env <<ENV
SITE_DOMAIN=$DOMAIN
IMAGE_PREFIX=ghcr.io/smartinkartenjer/mise-club-ai
TAG=latest
V1_DB_PASSWORD=$(gen)
V2_DB_PASSWORD=$(gen)
V1_SECRET_KEY=$(gen)
V2_SECRET_KEY=$(gen)
MISE_DAILY_AI_BUDGET_USD=2
ANTHROPIC_API_KEY=
ENV
  chown deploy:deploy /opt/mise/.env && chmod 600 /opt/mise/.env
fi

cat > /etc/cron.d/mise-reset <<'CRON'
# Reset both demos to Monday 4 Jan 2027, 10am every night (16:17 UTC = 03:17 Sydney in summer).
17 16 * * * deploy cd /opt/mise && ./reset-demos.sh >> /opt/mise/reset.log 2>&1
CRON
chmod 644 /etc/cron.d/mise-reset

echo "Server ready. Next: add ANTHROPIC_API_KEY to /opt/mise/.env, then run the Deploy workflow."
