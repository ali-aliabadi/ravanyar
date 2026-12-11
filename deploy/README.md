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

The HTTPS server needs nginx's `http_sub` module. The exact `/index.html` location points
the browser at `/_ravanyar/` for the stylesheet and module imports. Keep `/index.html` and
`/_ravanyar/*` out of CDN caching so the browser receives compatible modules after a deploy.
Verify that `/` references `/_ravanyar/app.js` and that the module returns
`Cache-Control: no-store` through the public host.

Before releasing the voice journal, apply the exact `/api/me/journal/audio` location from
`nginx-margin.conf`. It keeps the request below Django's in-memory limit and avoids temporary
plaintext files on the proxy. After validating and reloading nginx, set
`RAVANYAR_VOICE_JOURNAL_UPLOADS=1` and recreate the app service. Leaving it off keeps text
entries and playback of existing voice entries available.

On pre-launch, an allowlisted client can explicitly send a saved synthetic voice
entry for transcription when uploads are enabled and Gemini is configured.
Each request needs its own consent. The client can review the result as a draft
and save it separately.

Update: `git pull && docker compose up -d --build`. Migrations run first, as the owner role.

The app connects as `DB_APP_USER`, which owns no tables, so it cannot drop the access log's
append-only trigger. `db-init.sh` only runs on an empty data volume.

Back up `.env` (above all the two keys) somewhere other than this server.

## Staging mocks

Set `RAVANYAR_MOCK_STAGING=1` only on a pre-launch deployment with invented data and
team-only access. Generate a random key with `secrets.token_urlsafe(32)` and set it as
`RAVANYAR_MOCK_STAGING_GATE_KEY`. The trusted gateway must overwrite
`X-Ravanyar-Staging-Key` with this key only after authenticating the tester. Never send
the key to browsers. Verify the gate at the hostname and origin before enabling mocks.
Recreate the app and reminder services after changing the setting. Ordinary testers
enter the last six digits of their test number. Allowlisted admins use `RAVANYAR_TEST_CODE`.

The checkout simulates payment in the browser and submits the normal booking only when
the tester completes it. Mock sign-in challenges and sessions are usable only while
mock mode is on. Do not reuse a staging database as the launch database.

## ZarinPal sandbox checkout (SPEC-0017)

With pre-launch enabled and mock staging off, set `ZARINPAL_SANDBOX_MERCHANT_ID` to a sandbox
merchant UUID and `ZARINPAL_RETURN_URL` to the HTTPS root of this host. Apply the browser return
location below before enabling appointment checkout. Restart the stack and use
an invented account to exercise the sandbox redirect and verify an appointment. Verify that the
health response reports `payment_sandbox: true`. The mode uses only ZarinPal's sandbox. Keep the
merchant ID stable while testing outstanding checkouts.

For the appointment sandbox and live gateway returns, apply the exact `/api/payments/zarinpal/return` location from
`nginx-margin.conf`. Check that every proxy in front of it omits return query parameters from
its access logs. ZarinPal adds its authority to the browser's return URL. The app discards
that parameter before access logging and uses the stored authority for signed-in verification.

Set `ZARINPAL_LIVE_MERCHANT_ID` and the HTTPS `ZARINPAL_LIVE_RETURN_URL` on the launch
deployment only, after finalizing the consent versions and confirming the callback and
payment reconciliation workflow. Enable new appointment checkout with
`ZARINPAL_LIVE_BOOKING_CHECKOUT=1` and verify that health reports `payment_live: true`.
Set the flag back to `0` to stop new checkouts. Keep the same merchant ID so existing
payments remain verifiable.

Marketplace checkout uses `ZARINPAL_LIVE_MARKETPLACE_CHECKOUT`. Keep it at `0` while
marketplace fulfillment and reconciliation are unconfigured. Buyers can still verify an
existing live receipt with the same merchant while new checkout is disabled.

## Calls and AI summaries (SPEC-0005)

- **Firewall:** open TCP 7881, UDP 7882 and UDP 3478 to the world. Port 7880 stays on
  localhost; nginx proxies `/livekit/` to it.
- **Cloudflare:** it proxies the WebSocket on the site's name but not media. Set
  `LIVEKIT_NODE_IP` to this server's public IPv4, so browsers send media there directly.
- **Checking a call:** sign in as an invented client and therapist on two networks (one a
  phone on mobile data) and join a session inside its window. If UDP is blocked, the call
  falls back to TCP 7881 or TURN.
- **The relay uses a dedicated bridge.** LiveKit advertises its private media address
  alongside its public candidate. TURN permits that exact private address, and LiveKit
  restricts traffic to its media port. Keep other services off the `turn-media` network.
  If the subnet overlaps an existing network, update the subnet, address and matching
  `/32` together. Verify that external clients cannot reach 7880 or Postgres directly.
- **Gemini session summaries:** Both participants must use allowlisted pre-launch accounts
  and give consent for that session.
  Use invented audio with no real clinical information. Gemini’s terms restrict clinical
  practice and the regions in which applications can be made available. A compatible provider
  is required before offering automated summaries during real appointments.
  [Gemini terms](https://ai.google.dev/gemini-api/terms) ·
  [Supported regions](https://ai.google.dev/gemini-api/docs/available-regions)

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
