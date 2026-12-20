# Deploying to martinrajs.com

One small server (Hostinger KVM 1: 1 CPU, 4 GB RAM, Ubuntu 24.04) runs everything with Docker Compose:

```
Internet ──► Caddy :443 (HTTPS from Let's Encrypt)
               ├─ martinrajs.com/                 static CV site (deploy/site, or deploy/holding until it exists)
               └─ martinrajs.com/mise-club/…      both versions of Mise Club under one path:
                    cookie mise_version=v1 → v1-web :3000, /mise-club/api/* → v1-api :8000 → v1-db (Postgres)
                    otherwise              → v2-web :3000, /mise-club/api/* → v2-api :8000 → v2-db (Postgres + pgvector)
```

**One path per project.** Each project lives at `martinrajs.com/<project>/`. Its sites are built with that
base path (`BASE_PATH` build arg → Next.js `basePath`), and Caddy strips the prefix before calling its API,
so the APIs never know where they're mounted.

**One address, two versions.** The header has an "Old version / New version" switch
(`v2/web/src/components/version-switch.tsx`). It sets the `mise_version` cookie and reloads the same page,
and Caddy sends the visitor to v1 or v2. A visitor logged in as the demo member stays logged in across the
switch. v1's code in git never changes: its image build runs `prepare-v1-web.mjs`, which adds the same switch
component and base-path support inside the image only (each edit is checked, so a changed v1 fails the build).

Only Caddy is reachable from outside; the databases and apps sit on a private Docker network. The firewall allows SSH, HTTP and HTTPS only.

## How a deploy happens

1. A push to `main` runs **CI** (tests, evals, builds).
2. When CI passes, **Deploy** (`.github/workflows/deploy.yml`) builds four images on GitHub (v1/v2 × api/web), pushes them to `ghcr.io/smartinkartenjer/mise-club-ai/*` tagged with the commit, then logs into the server as `deploy` and runs `remote-deploy.sh <commit>`: pull, restart what changed, migrate v2's database, seed any empty demo.
3. Every night `reset-demos.sh` reseeds both demos, because visitors share the demo clock and Sam's account.

Nothing is built on the server: the 1-CPU box only pulls finished images.

## Files

| File | What it is |
|---|---|
| `compose.yml` | The seven containers, memory limits, private network |
| `Caddyfile` | Domains, HTTPS, security headers, routing `/api/*` to each API |
| `api.Dockerfile`, `web.Dockerfile` | One recipe each for both versions (`PKG` / `API_URL` build args); v1's code stays untouched |
| `server-setup.sh` | One-time server setup: Docker, swap, firewall, fail2ban, updates, `deploy` user, generated secrets, nightly reset |
| `remote-deploy.sh` | Runs on the server for each deploy |
| `reset-demos.sh` | Nightly reseed |
| `prepare-v1-web.mjs` | Adds the version switch and base-path support to v1's site during its image build |
| `holding/` | The page at martinrajs.com until the CV site is merged into `deploy/site/` |

## First-time setup

1. **Server:** in hPanel finish setup (Ubuntu 24.04 LTS) and add an SSH key for root.
2. **DNS** for martinrajs.com: an `A` record for `@` pointing at the server's IPv4 address, and `www` (an `A` record or a CNAME to the apex).
3. **Run the setup script** with the deploy key's public half:
   `ssh root@SERVER_IP "bash -s -- '$(cat deploy_key.pub)' martinrajs.com" < deploy/server-setup.sh`
   (the quotes must be inside the remote command: ssh joins its arguments into one string, so quoting them
   locally is lost and the key would be split at its spaces).
4. **Claude key:** add `ANTHROPIC_API_KEY=...` to `/opt/mise/.env` on the server (without it v2 still works, with plain fallbacks instead of AI). The daily AI budget there is $2.
5. **GitHub secrets** (Settings → Secrets and variables → Actions): `DEPLOY_HOST` (the IP), `DEPLOY_SSH_KEY` (deploy key's private half), `DEPLOY_KNOWN_HOSTS` (`ssh-keyscan -t ed25519 SERVER_IP`), and `ANTHROPIC_API_KEY` for the nightly code review.
6. **Deploy:** Actions → Deploy → Run workflow (or push to `main`).

## Day to day

```sh
ssh deploy@SERVER_IP
cd /opt/mise
docker compose ps                 # what's running
docker compose logs -f v2-api     # follow the v2 API's log
./reset-demos.sh                  # reset both demos now
```

Secrets live only in `/opt/mise/.env` on the server (mode 600), never in git.
