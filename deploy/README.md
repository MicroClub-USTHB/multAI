# MultiAI backend: production deployment

One compose project (`multai`) on the shared VPS, fronted by the host Caddy.
CD builds the amd64 images on every push to `main`/`develop`; the host-wide Watchtower on the
VPS (`/opt/watchtower`) pulls them and recreates the containers. Nothing deploys over SSH.

**`main` is production.** The server runs the `latest` images, which only `main` builds
(`IMAGE_TAG`, `MULTAI_FRONT_TAG` and `MULTAI_PWA_TAG` are `latest` in its `.env`). Work is merged into
`develop` first, and a release (a pull request from `develop` into `main`) puts it on the server; see
[Release](#release). `develop` still builds `develop` images, which nothing runs.

| File | Goes to | Purpose |
|---|---|---|
| `compose.prod.yml` | `/opt/multai/compose.yml` (copy it by hand when it changes) | the whole stack: api, web, pwa, 9 workers, postgres, redis, nats, minio |
| `deploy.sh` | `/opt/multai/deploy.sh` (optional) | manual first start and manual pin or rollback: `deploy.sh <tag>` backend, `deploy.sh web <tag>` frontend |
| `.env.production.example` | `/opt/multai/.env` (you fill it, `chmod 600`) | every variable, placeholders only |
| `multai.caddy` | `/etc/caddy/sites/multai.caddy` (once) | TLS + routing |
| `../.github/workflows/cd.yml` | repo | build and push the three images (no deploy job) |

## Layout

```
https://<MULTAI_HOST>/            -> web   127.0.0.1:13000   (frontend/, built by the same CD)
https://<MULTAI_HOST>/api/*       -> api   127.0.0.1:18000   (prefix stripped by Caddy)
https://<MULTAI_HOST>/api/internal/*  -> 404 (never public)
https://<S3_HOST>/                -> minio 127.0.0.1:19000   (S3 API only, for direct browser uploads)
https://<MULTAI_HOST>/app/*       -> pwa   127.0.0.1:13300   (pwa/, member app for browsers, temporary; prefix stripped)
HR-Events -> http://host.docker.internal:18000/internal/events   (host loopback)
```

`MULTAI_HOST` defaults to `multai.164-68-103-224.sslip.io` and `S3_HOST` to
`s3.multai.164-68-103-224.sslip.io` (sslip.io needs no DNS record; with a real
domain, add an A record for both names pointing at the VPS).

Networks: `backend` (internal, no outside access: data services, api, workers, web)
and `egress` (only containers that call the internet, or publish a loopback port:
api, web, minio for its loopback port, email/drive/upload/notification workers).
Postgres, Redis and NATS are never reachable from the host. MinIO's S3 API is
reachable on 127.0.0.1:19000 only (host Caddy proxies it); its console is not published.

## One-time server setup

```bash
# on the VPS, as root
mkdir -p /opt/multai/secrets && cd /opt/multai
# 1. fill the environment (generate secrets with the openssl hints in the file)
# from your machine: scp deploy/.env.production.example root@<vps>:/opt/multai/.env
chmod 600 .env && $EDITOR .env
# 2. optional: push notifications
#    put the Firebase service-account JSON at /opt/multai/secrets/firebase-credentials.json,
#    then set COMPOSE_PROFILES=firebase in .env
# 3. Caddy site (see the note below if Caddy is managed by Ansible)
# from your machine: scp deploy/multai.caddy root@<vps>:/etc/caddy/sites/multai.caddy
caddy validate --config /etc/caddy/Caddyfile && systemctl reload caddy
# 4. the compose file, then the first start
scp deploy/compose.prod.yml root@<vps>:/opt/multai/compose.yml
# on the VPS: log in to GHCR once (a token with read:packages) so it can pull the private images
echo <token> | docker login ghcr.io -u <github-user> --password-stdin
cd /opt/multai && docker compose --project-name multai -f compose.yml --env-file .env up -d --wait
```

`IMAGE_TAG`, `MULTAI_FRONT_TAG` and `MULTAI_PWA_TAG` in `.env` are the tags the server follows:
`latest`, built from `main`. Watchtower keeps them current. The first start downloads the
face model: run `docker compose ... --profile tools run --rm models-init` once beforehand.

The host-wide Watchtower must be running (`/opt/watchtower`); it only touches containers that carry
the `com.centurylinklabs.watchtower.enable` label, and the data services never do.

Caddy on this server is Ansible-managed (`/etc/caddy/Caddyfile` imports
`/etc/caddy/sites/*.caddy`). Add `multai.caddy` to the same role so a later
Ansible run does not remove it.

Register in the external consoles, **exact URLs**:

- MCDI redirect: `https://<MULTAI_HOST>/api/admin/auth/mcdi/callback`
- Google OAuth redirect: `https://<MULTAI_HOST>/api/staff/drive/callback`

## GitHub setup

No secrets and no SSH key: CD only builds and pushes images, using the run's `GITHUB_TOKEN`.

- Repository variables for the web build (all optional): `VITE_API_BASE_URL` (default `/api`),
  `VITE_APP_TITLE` (default `MultAI`), `MULTAI_PUBLIC_URL`.
- The GHCR packages, `multai-back`, `multai-front` and `multai-pwa`, must allow this repository to write:
  Package settings, Manage Actions access, add this repository with the Write role. A package keeps
  the repository it was first published from linked, so after a repository move or rename this
  needs doing once.

## What a deploy does

1. A push to `main` or `develop` runs the CD workflow: it builds `backend/`, `frontend/` and `pwa/`
   and pushes `multai-back`, `multai-front` and `multai-pwa` as `sha-<commit>` plus `latest` (main) or `develop`.
   Only `latest` reaches the server, so only a push to `main` deploys.
2. Watchtower checks the registry every minute. For each labelled container whose tag has a new
   image it pulls, stops and recreates the container with the settings in `compose.yml`. The
   workers are labelled `depends-on: api`, so they are recreated after the API.
3. The API applies pending database migrations (`alembic upgrade head`) before it starts serving
   (`MIGRATE_ON_START`, default `true`). Migrations are not rolled back: keep them additive.
4. Data services (postgres, redis, nats, minio) are never touched by Watchtower.

A migration that fails keeps the new API container from becoming healthy; check
`docker logs multai-api-1` and, if needed, pin the previous tag (below).

## Release

`develop` collects the merged pull requests; `main` is what runs. To ship:

1. Check `develop` is green (CI on its last commit) and, for anything risky, try it locally.
2. Open a pull request from `develop` into `main`, titled `release: <date>`, listing what changes
   for members and any migration. The "Release guard" check refuses any other source branch.
3. Merge it with a merge commit, at a quiet time: the API and the workers restart, so the app is briefly unavailable.
4. CD builds `latest` (about 5 minutes), then Watchtower recreates the containers within a minute.
   Check `https://<MULTAI_HOST>/api/health`, the PWA and `docker logs multai-api-1`.

An urgent fix that cannot wait for `develop`: branch `hotfix/<name>` from `main`, open the pull
request into `main`, and right after the merge open one from `main` into `develop` so the fix is
not lost at the next release.

A bad release: pin the previous images with `deploy.sh` (below), then revert on `main`.

## Face boxes of older photos (one-off)

Photo lists return where the faces are (`faces`). To place a box the API needs the size of the
image it was measured on, which the photo worker records since that change. Boxes stored before
are left out until this has run once, after the new images are deployed:

```bash
cd /opt/multai
docker compose --project-name multai -f compose.yml --env-file .env run --rm --no-deps api   python -m app.tasks.backfill_face_image_sizes
```

It reads each such original from MinIO, or from Drive once storage has been cleaned, which is why
it runs as the `api` service (it can reach Google). It ends with `Done: N sized, M failed`.
Running it again only retries what is still missing.

## Roll back

Watchtower has no health-check rollback. Pin the previous images (a tag that does not move is never
updated) and recreate:

```bash
cd /opt/multai
IMAGE_TAG=sha-<older-fullsha> MULTAI_FRONT_TAG=sha-<older-fullsha> \
  docker compose --project-name multai -f compose.yml --env-file .env up -d api web
```

Put the tags back to `latest` in `.env` to follow `main` again. The manual
`deploy.sh <tag>` and `deploy.sh web <tag>` still work, and also run the migrations and the
health checks, if you prefer a guarded rollout. Database: restore from backup; there is no
automatic schema rollback.

## Resource budget

Measured on the built image (arm64 laptop, CPU provider; x86 will differ a little)
and estimated for the rest. Limits are hard caps, not reservations.

| Service | Cap (mem / cpu) | Expected use |
|---|---|---|
| api | 1152 MB / 1.5 | 230 MB at start; ~830 MB after the first face enrolment loads `buffalo_l` (measured) |
| photo-worker | 1152 MB / 2.0 | ~830 MB once the model is loaded (measured); 1 face about 1.0 s, 2 faces about 1.1 s |
| 7 light workers (email, upload-group, drive-sync, audit, storage-cleaner, event-lifecycle, upload-reconciler) | 192 MB / 0.5 each | 48 to 80 MB at import (measured), ~60 to 110 MB running |
| web | 256 MB / 0.5 | ~100 MB |
| pwa | 64 MB / 0.25 | ~10 MB (nginx, static files; measured) |
| postgres | 512 MB / 1.0 | 150 to 250 MB (`shared_buffers=128MB`, `max_connections=50`) |
| minio | 384 MB / 0.5 | ~120 MB |
| redis | 128 MB / 0.25 | under 30 MB (`maxmemory 96mb`, TTL keys only evicted) |
| nats | 96 MB / 0.25 | ~15 MB |
| migrate, models-init (one-shot) | 256 MB, 1024 MB | only during a deploy |

Steady state is about 2.0 to 2.4 GB; the caps add up to about 5.6 GB, so the
stack cannot take more than the box has only if everything peaks at once.
If the four products must stay under ~5 GB in the worst case, the cheapest
savings are: run `photo-worker` only when needed, or merge the seven light
workers into one container (about 300 MB less).

Image size (arm64, `docker images`): 2.34 GB before, 1.46 GB after. The CI amd64
image is of the same order. `.dockerignore` is stricter: the old one did not exclude `*firebase-adminsdk*.json`, so a local
`docker build` would have copied the service-account key into the image
(CI builds are not affected, the file is git-ignored).

## Direct photo uploads (public S3 host)

Browsers and phones upload photos straight to MinIO with presigned PUT URLs
(`POST` of an upload request returns them). The URL is signed for the host the
client will call, because SigV4 covers the `Host` header:

```
API (container)  --signs for-->  https://<S3_HOST>/images/staging/...?X-Amz-Signature=...
client           --PUT------->   Caddy (<S3_HOST>)  --->  127.0.0.1:19000 (minio:9000)
```

- `MINIO_PUBLIC_ENDPOINT` (= `S3_HOST`), `MINIO_PUBLIC_SECURE=true` and
  `MINIO_REGION` only exist on the **api** service; only the API hands URLs to
  clients. Server-side reads and writes keep using the internal `minio:9000`.
  With `MINIO_PUBLIC_ENDPOINT` empty (dev, staging) URLs keep the internal host.
- The signing client is given the region, so signing never calls the public host
  from inside the container (no hairpin through Caddy, no startup dependency on TLS).
- Caddy must pass `Host` through unchanged (the default for `reverse_proxy`); a
  `header_up Host` would make every upload fail with `SignatureDoesNotMatch`.
- **CORS is set in one place, MinIO** (`MINIO_API_CORS_ALLOW_ORIGIN=https://<MULTAI_HOST>`
  in `compose.prod.yml`). Caddy adds no `Access-Control-*` headers; two sources
  would give browsers duplicate `Access-Control-Allow-Origin` values and the
  upload would be blocked. Another origin (a local dev front) gets no allow header.
- Verified against a real MinIO and Caddy (`tests/integration/test_minio_public_presign.py`,
  needs docker): PUT/GET through a proxy on another host:port, a negative
  control (an internal-host URL is rejected with `SignatureDoesNotMatch` through
  the proxy), and the CORS preflight.

Checklist when turning this on:

1. `S3_HOST` is set in `/opt/multai/.env` (the example has it); the same name is
   the first line of the S3 block in `/etc/caddy/sites/multai.caddy`, or export
   `S3_HOST` for Caddy (`{$S3_HOST:...}` falls back to the sslip.io name).
2. Reload Caddy after copying the file: `caddy validate ... && systemctl reload caddy`.
3. Redeploy the stack so the api gets the new env and MinIO the loopback port and CORS.
4. Smoke test from outside: create an upload request, `PUT` a small image to the
   returned URL with `curl -X PUT --data-binary @x.jpg -H 'Content-Type: image/jpeg' '<url>'`
   (expect 200), then confirm it with the normal API flow.
5. URLs already issued before the change point at `http://minio:9000` and are
   dead; they expire on their own (the request must be re-created to get new ones).

## Member PWA (temporary)

`pwa/` is the member app as a web app, for testing until the store apps ship. It is a
static build for the `/app/` path, served by an unprivileged nginx (`pwa/Dockerfile`,
`pwa/deploy/nginx.conf`). Caddy routes `https://<MULTAI_HOST>/app/*` to it with the prefix
stripped (`multai.caddy`), so it shares the host with the staff app and the API: no DNS
record, no CORS, and the member session cookie stays first-party. Its service worker is
scoped to `/app/` and never handles the staff app or `/api`. Port 14000 is taken by
hr-events on this server, hence 13300.

Turn it on, once, after `main` has the PWA and the CD has pushed `multai-pwa:latest`:

1. On the server, back up `/opt/multai/compose.yml`, check that `diff` against
   `compose.prod.yml` shows only the `pwa` service, then copy it over.
2. Leave `MULTAI_PWA_TAG` unset in `/opt/multai/.env`, or set it to `latest` (built from `main`).
3. Start only the PWA:

   ```bash
   cd /opt/multai
   docker compose --project-name multai -f compose.yml --env-file .env pull pwa
   docker compose --project-name multai -f compose.yml --env-file .env up -d --no-deps --wait pwa
   ```

4. Back up `/etc/caddy/sites/multai.caddy`, copy the new one (it adds the `/app` routes),
   then `caddy validate --config /etc/caddy/Caddyfile && systemctl reload caddy`. Tell
   whoever runs the Ansible caddy role, so its copy of `multai.caddy` matches.
5. Check: `curl -sI https://<MULTAI_HOST>/app/` (200, `X-Robots-Tag: noindex`) and
   that `https://<MULTAI_HOST>/` is still the staff app.

Watchtower keeps the tag current like the other images. Each new version reaches
installed apps on their next visit: the service worker, `index.html` and the manifest
are served with `Cache-Control: no-cache`, hashed bundles in `/assets/` are cached for a year.

Remove it when the store apps replace it: on the server, `docker compose ... rm -sf pwa`,
then remove the `/app` lines from `multai.caddy` and reload Caddy; in the repo, delete the
`pwa` service, those lines and the `pwa` entry of the CD matrix. The backend web login
routes can stay.

## Known gaps to decide

1. `AUTO_APPROVE` defaults to `true` in the code; the example sets it to `false`.
2. The staging compose ran 6 of the 9 workers; here all 9 run, because
   `make run-workers` (the source of truth) does. Without `event-lifecycle`
   events never activate or archive; without `drive-sync` approved uploads never
   reach Drive.
3. Staging had the app on internal-only networks, so API and workers could not
   call MCDI, Google, the email API or FCM; here those containers are also on `egress`.
