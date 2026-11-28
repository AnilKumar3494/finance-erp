# Phase 4: Cloudflare Pages and the new domain

**Goal:** staff use `app.sriadithyafinance.loan` (frontend on Cloudflare
Pages), and dev lives at `dev.sriadithyafinance.loan`. Vercel retires after a
week.

**Prerequisites:**

- Phase 3 done
- The `sriadithyafinance.loan` zone is active
- The Phase 1 frontend (API base chosen from the hostname) is on `production`

## Steps

### 4.1 [USER] Create the Pages project `finerp-app`

In Cloudflare, go to Workers & Pages → Create → Pages → Connect to Git →
`AnilKumar3494/finance-erp`:

| Setting | Value |
|---|---|
| Production branch | `production` |
| Root directory | `frontend` |
| Build command | `pnpm build` |
| Output directory | `dist` |
| Environment variables | **none.** Do not set `VITE_API_BASE_URL`; the app picks its API from the hostname. |
| Branch control | production branch only, so Pages doesn't build every branch |

Phase 1 pins the toolchain with `.node-version` and `packageManager`. If the
build log still shows the wrong Node or pnpm version, set `NODE_VERSION=22`
and `PNPM_VERSION=10.24.0` as build variables.

### 4.2 [USER] Create the Pages project `finerp-app-dev`

Use the same settings, with production branch `develop`.

### 4.3 [USER] Custom domains

- `finerp-app` → `app.sriadithyafinance.loan`
- `finerp-app-dev` → `dev.sriadithyafinance.loan`

Cloudflare creates the DNS records itself, because the zone is in the same
account.

**Note:** the default `*.pages.dev` address cannot reach an API, because the
hostname mapping only knows `sriadithyafinance.loan`. Always use the custom
domains.

### 4.4 Check deep links

When the build has no `404.html`, Pages serves `index.html` for unknown
paths. Check that reloading a deep link such as
`https://app.sriadithyafinance.loan/finances` works.

### 4.5 Backend CORS

- `main.env` must contain `https://app.sriadithyafinance.loan` (set in Phase 3).
- `dev.env` must contain `https://dev.sriadithyafinance.loan`.
- If you change either file, recreate that container.

### 4.6 Verify

1. On `https://app.sriadithyafinance.loan`, the browser network tab shows calls
   going to `https://api.sriadithyafinance.loan/api/v1`.
2. Log in, open a finance, and check that a receipt shows the name.
3. On `https://dev.sriadithyafinance.loan`, calls go to `dev-api`.

### 4.7 Optional [CONFIRM]: redirect the bare domain

Add a Cloudflare Redirect Rule sending `sriadithyafinance.loan` (and `www.`)
to `https://app.sriadithyafinance.loan`.

### 4.8 [USER] Tell staff the new address

The new address is `app.sriadithyafinance.loan`. Staff log in once, because
sessions are per address. The old Vercel address keeps working for a week.

### 4.9 Retire the old frontend (after a week) [CONFIRM each]

1. Pause or delete the Vercel projects `sriadithyafinance` and
   `finance-erp-xzjz`.
2. Remove the legacy hostnames `sriadithya-uat` and `sriadithya-dev` (on
   `mrprawns.monster`) from `/etc/cloudflared/config.yml`, and delete their
   DNS records.
3. Turn off the `uat` mirroring in `release.sh` (`MIRROR_BRANCHES`), then
   delete the `uat` branch.

These can also be done in Phase 6.

## Done when

- [ ] Staff use `app.sriadithyafinance.loan`
- [ ] Dev uses `dev.sriadithyafinance.loan`
- [ ] The Pages project names and their custom domains recorded in `STATUS.md`
