# Deploy

One VPS with Docker, behind the host's existing nginx (Cloudflare + origin cert do TLS).
The stack listens on `127.0.0.1:18082` only; nginx proxies `/api/` to it.

```bash
git clone https://github.com/ali-aliabadi/ravanyar /srv/ravanyar && cd /srv/ravanyar/deploy
cp .env.example .env   # fill every empty value
docker compose up -d --build
```

Then follow `nginx-margin.conf` (a rate-limit zone in conf.d, locations in the margin server
block) and `nginx -t && systemctl reload nginx`.

Update: `git pull && docker compose up -d --build`. Migrations run first, as the owner role.

The app connects as `DB_APP_USER`, which owns no tables, so it cannot drop the access log's
append-only trigger. `db-init.sh` only runs on an empty data volume.

Back up `.env` (above all the two keys) somewhere other than this server.

## Calls and AI summaries (SPEC-0005)

- **Firewall:** open TCP 7881, UDP 7882 and UDP 3478 to the world. Port 7880 stays on
  localhost; nginx proxies `/livekit/` to it.
- **Cloudflare:** it proxies the WebSocket on the site's name but not media. Set
  `LIVEKIT_NODE_IP` to this server's public IPv4, so browsers send media there directly.
- **Checking a call:** sign in as an invented client and therapist on two networks (one a
  phone on mobile data) and join a session inside its window. If UDP is blocked, the call
  falls back to TCP 7881 or TURN.
- **The relay must not reach internal services.** LiveKit's TURN relays only to call
  participants, but check from outside that 7880 and Postgres are not reachable.
- **Gemini launch gate:** on the free tier of Google AI Studio, Google may use submitted
  content to improve its products. Before a real person uses the AI summary,
  `GEMINI_API_KEY` must come from a billing-enabled (paid) project. The Gemini API does not
  serve Iran: the assistant must run on a server outside Iran.

## Automatic deploys

Every push to `main` that passes CI runs `deploy/update.sh` on the server (the `deploy` job in
`.github/workflows/ci.yml`). One-time setup, as root on the server:

1. A `ravanyar` user in the `docker` group owns the checkout and `.env`.
2. Its `~/.ssh/authorized_keys` holds the CI public key, pinned to the script:
   `command="/srv/ravanyar/deploy/update.sh",restrict ssh-ed25519 AAAA... ci-deploy`
3. The GitHub environment `production` holds the secrets `DEPLOY_SSH_KEY` (private key),
   `DEPLOY_KNOWN_HOSTS` (`ssh-keyscan -p PORT HOST`), `DEPLOY_TARGET` (`ravanyar@HOST`) and
   `DEPLOY_PORT`.

The `docker` group is root-equivalent, so anyone who can merge to `main` can run code on this
server. Pre-launch that is acceptable; the production server should not share a host.
