# multai-pwa

The member app as a Progressive Web App: what `mobile/` (Flutter) does, in the
browser, installable on the home screen. Staff keep using `frontend/`.

Stack: Vite, React 19, TanStack Router + Query, Tailwind v4, `vite-plugin-pwa`
(Workbox). It is a static SPA: no server code.

It follows the flows of the Flutter app but the look of the web app: design
tokens come from `frontend/src/styles.css`, and the logo, mascot and splash are
copied from `frontend/src/components` into `src/components/brand/` (keep them in
sync).

## Run it

```bash
cd backend && docker compose -f docker-compose.yml up -d && make run-app   # API on :8000
cd pwa && npm install && npm run dev                                       # http://localhost:5174/app/
```

The browser only ever calls relative `/api/*`. In dev, Vite forwards it to
`VITE_API_PROXY_TARGET` (default `http://localhost:8000`) with the prefix
stripped, exactly like Caddy does in production. Same origin, so no CORS and
the session cookie just works.

To try it on a phone on the same Wi-Fi: `npm run dev -- --host`, then open
`http://<your-ip>:5174/app/`. Over plain HTTP the service worker and install prompt
are off (browsers require HTTPS outside localhost); the rest works.

```bash
npm run lint
npm run typecheck
npm test
npm run build      # typecheck + production build in dist/ (with sw.js)
npm run preview    # serve dist/ locally, service worker included
npm run icons      # regenerate public/*.png from public/icon.svg
```

## Session

The member API was built for the mobile app, which keeps tokens in secure
storage. Browsers have no such place, so the PWA uses its own login routes,
`/user/auth/web/*` (`backend/app/router/mobile/web_auth.py`):

- the **refresh token** is an `httpOnly`, `SameSite=Strict` cookie, scoped to
  `/api/user/auth/web`. JavaScript never sees it;
- the **access token** (15 min) is kept in memory only (`src/lib/api.ts`) and sent
  as `Authorization: Bearer`, so every other `/user/*` route is unchanged;
- on a 401 the client refreshes once (one refresh shared by all requests in
  flight) and retries; on start-up, the refresh is how a session is restored.

Each browser registers as a device (`device_type: "web"`, a random
`physical_device_id` kept in `localStorage`), so it counts toward the backend's
limit of active sessions per member.

## Deploy

`Dockerfile` builds `dist/` and serves it with an unprivileged nginx on port 8080
(`deploy/nginx.conf`: SPA fallback, `no-cache` on `index.html`, `sw.js` and the
manifest so updates reach installed apps, a year of cache on hashed `/assets/`,
`/healthz`). CD pushes it as `ghcr.io/microclub-usthb/multai-pwa`; the server
setup is in `../deploy/README.md` (Member PWA).

```bash
docker build -t multai-pwa:local .
docker run --rm -p 127.0.0.1:13300:8080 --read-only --tmpfs /tmp multai-pwa:local
```

The app is built for the `/app/` path (`base` in `vite.config.ts`): in production
Caddy serves it at `https://<host>/app/`, strips the prefix before nginx, and sends
`/api/*` to the backend. The container alone only serves files: put such a proxy in
front of it to log in.

## What is in it

| Part | Screens | Status |
|---|---|---|
| 1 | Splash, onboarding, login, sign-up + e-mail code, face enrolment (live camera, 5 angles), install hint, update banner | done |
| 2 | Tab bar; home: join an event by code or QR, active and archived events; events grid; event page | done |
| 3 | Gallery (all / solo / group), event photos and covers, full-screen viewer with download and share | done |
| 4 | Notifications (bell, list, mark read), photo approvals (accept / reject, recent decisions), account (name, photo, signed-in devices, photo cache, sign-out) | done |
| 5 | Docker image, Caddy site, CD | done |

## Layout

```
src/
  lib/            api client (tokens, refresh), device id, image resize
  components/     ui primitives, install hint, update banner
  features/<x>/   api.ts (calls + types) and the screens of one feature
  router.tsx      routes and the session gate (anonymous / enrol / app)
```

## Differences from the mobile app

- No screenshot blocking (the web cannot do it).
- Push notifications are not wired yet: the notification list is fetched every
  minute while the app is open, and on focus. On iOS, web push will also need
  the app to be installed on the home screen (iOS 16.4+).
- No theme or language switch: the PWA uses the web app's dark theme, in English.
- Face enrolment uses the live camera in the page, then resizes each shot to a
  1600 px JPEG before upload.
- The API only serves full-size photos, so grids and covers fetch each photo
  once and keep a 480 px thumbnail in memory (`src/features/photos/thumbnails.ts`).
- Saving a photo: **Download** saves the file; on phones **Share** opens the
  system sheet, which is how an iPhone saves to Photos.
