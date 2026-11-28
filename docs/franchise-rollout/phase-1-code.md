# Phase 1: Code changes (agents, in this repo)

**Goal:** make the codebase ready for multiple franchises **without changing
behaviour on the current servers** when they deploy it with their existing
env files.

**Prerequisites:** none. This phase can run at the same time as Phase 0.

**Where:** this repo on the local machine. Never run anything from this phase
against a remote server or database.

**Split:** run it as 1-3 agents.

- **Part A**: backend
- **Part B**: frontend
- **Part C**: ops

Use separate branches off `origin/develop`, for example
`feat/franchise-backend` (A + C) and `feat/franchise-frontend` (B). Open PRs
into `develop` and squash-merge them. Ask the owner before you push or open a
PR.

**Read first:**

- `00-context.md`
- `CLAUDE.md`
- `backend/CODESTYLE.md` (parts A and C)
- `frontend/AGENT_CONTEXT.md` (part B)

**Hard constraints:**

- No new dependencies, backend or frontend.
- Backward-compatible defaults throughout.
- No secrets in the repo.
- No backend Python dependency changes. The old servers' deploy scripts never
  run `pip install`, and prod shares dev's virtualenv.

## Shared API contract (A implements it, B consumes it)

### `GET /api/v1/settings/branding`

- **Public: no auth.** The login page calls it before anyone signs in.
- Returns 200 with:

  ```json
  { "display_name": "Sri Adithya Finance", "short_name": "Sri" }
  ```

- **Value:** the row in `org_settings` if one exists. Otherwise the env values
  `ORG_DISPLAY_NAME` (default `"Sri Adithya Finance"`) and `ORG_SHORT_NAME`
  (default `"Sri"`).

### `PATCH /api/v1/settings/branding`

- **SUPER_ADMIN only** (`require_super_admin`).
- **Body:** `{ "display_name"?: string, "short_name"?: string }`. Values are
  trimmed. `display_name` must be 1-100 characters; `short_name` must be 1-30.
- **Behaviour:** upserts the single row and returns 200 with the same shape as
  GET.
- **Errors:** 403 for other roles. 422 for invalid input, in the standard
  `{error:{...}}` envelope.

### When the endpoint is missing

The frontend must cope with an older backend: on a 404 or any error it falls
back to the defaults above.

## Part A: Backend

### A1. Migration `backend/migrations/025_org_settings.sql`

Follow the header style of `024_loans_first_emi_date.sql`:

```sql
CREATE TABLE IF NOT EXISTS org_settings (
    id           SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    display_name VARCHAR(100) NOT NULL,
    short_name   VARCHAR(30)  NOT NULL,
    updated_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_by   UUID NULL REFERENCES users(id)
);
```

Do not seed a row. The env values stay in effect until a SUPER_ADMIN saves.
`users.id` is a UUID (`AuditBase`).

### A2. Model, schema, service and route

- Follow the existing module layout: `app/models`, `app/schemas`,
  `app/services` and `app/api/v1/routes`.
- Register the router in `main.py` with prefix `/api/v1`.
- Add `ORG_DISPLAY_NAME` and `ORG_SHORT_NAME` to `Settings` in
  `app/core/config.py`.
- If the codebase has an audit-log helper for admin actions, record the
  change with it.

### A3. CORS

`main.py` hard-codes `allow_origin_regex` for the two vercel.app projects.

- Move it into a setting `CORS_ORIGIN_REGEX: Optional[str]` whose **default
  is the current regex string**, so the old servers behave exactly as today.
- An empty string means no regex.
- `CORS_ORIGINS` is unchanged.

### A4. `backend/scripts/create_superadmin.py`

A CLI run on a server to create the first SUPER_ADMIN in an empty franchise
database:

- `create_user()` refuses SUPER_ADMIN on purpose to keep the API safe. **Do
  not loosen that.** The CLI builds the `User` directly, using
  `hash_password()`.
- It prompts for username, email, full name and password. The password is
  read with `getpass` and entered twice.
- It refuses if an active SUPER_ADMIN already exists, unless `--force` is
  given.
- It connects through `settings.DATABASE_URL`, the same way `migrate.py` does.
- It must run from the backend root, for example
  `python scripts/create_superadmin.py` inside the container. Check how the
  existing `scripts/*.py` handle imports.

### A5. `backend/Dockerfile` and `backend/.dockerignore`

- Base image `python:3.12-slim`. The server is ARM64 and builds the image
  natively; it must also build on the local x86 machine.
- `apt-get install libmagic1`, which python-magic needs.
- `pip install --no-cache-dir -r requirements.txt`.
- Run as a non-root user, with `WORKDIR /app` and `EXPOSE 8000`.
- `CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]`, with a
  **single worker** because APScheduler runs in-process.
- No curl in slim: if you add a container healthcheck, use Python `urllib`
  against `/health`.
- `.dockerignore` excludes `.env*`, `venv`, `__pycache__` and `.git`.

### A6. Verify locally

Use the local stack from `CLAUDE.md`: `docker start erp-mig` (Postgres on
:5433) plus the backend `.venv`.

1. Apply 025 to the **local** database only, then exercise GET and PATCH with
   curl. Check:
   - GET returns the env defaults before any save
   - PATCH as SUPER_ADMIN returns 200
   - PATCH as ADMIN or EMPLOYEE returns 403
   - bad input returns 422
   - GET afterwards returns the saved values
2. Create a scratch database on the `erp-mig` container and run
   `migrate.py apply` on it. Then run `create_superadmin.py` against it and log
   in as that user. Drop the scratch database afterwards.
3. `docker build` the image, run it against the local database, and check
   `/readyz`. An `s3: fail` is expected locally, because there are no AWS
   credentials.

## Part B: Frontend

### B1. API base URL from the hostname

In `src/api/client.ts`, replace `VITE_API_BASE_URL ?? '/api/v1'` with a small
pure function. The resolution order:

1. If `import.meta.env.VITE_API_BASE_URL` is set, use it. This keeps Vercel
   and local dev unchanged.
2. If `window.location.hostname` ends with `.sriadithyafinance.loan` (keep the
   base domain in one constant), map the first label:
   - `app` → `https://api.sriadithyafinance.loan/api/v1`
   - any other label `X` → `https://X-api.sriadithyafinance.loan/api/v1`
3. Otherwise, use `/api/v1` (the Vite dev proxy).

There is no test runner, and you must not add one. Keep the function simple
enough to verify by reading, and check it by hand.

### B2. Branding from the API

- Add `src/api/queries/settings.ts` with:
  - `useBranding()`: GET with a long `staleTime`. On error or 404 it returns
    the defaults `{ display_name: 'Sri Adithya Finance', short_name: 'Sri' }`.
  - `useUpdateBranding()`: PATCH, then invalidate the branding query.
- Replace every hard-coded name:
  - `src/features/loans/branding.ts` (`ORG_NAME`) is used by `receiptPdf.ts`,
    `loanStatement.ts`, `src/features/reports/dayReportPrint.ts` and
    `reportPdf.ts`. These are plain functions, so pass the name in from the
    calling component, which uses the hook.
  - `src/components/nav/navConfig.ts` (`BRAND.full` / `BRAND.short`) is used
    by `Sidebar.tsx` and `MobileDrawer.tsx`.
  - `src/features/auth/pages/LoginPage.tsx`, around line 79.
  - `frontend/index.html` `<title>`: set `document.title` from branding at
    runtime, at the app root.
- Remove `ORG_NAME` and `BRAND` once nothing uses them.

### B3. Settings screen

- **Route:** `/settings` under `src/routes/_authed/` (file-based routing).
  Boot vite briefly so `routeTree.gen.ts` regenerates.
- **Code:** `src/features/settings/`.
- **Access: SUPER_ADMIN only.** `/team` restricts admin-only access with
  `adminOnly` in `navConfig.ts`, filtered in `navUtils.ts`, plus a route guard.
  Add an equivalent super-admin-only flag and guard.
- **Form:** RHF + Zod, with two fields:
  - "Display name" (1-100 characters). Hint: shown on the login page, sidebar,
    receipts, statements and reports.
  - "Short name" (1-30 characters). Hint: shown in the collapsed sidebar.
- **Copy:** card title "Organization", button "Save Changes". Titles and
  buttons use Title Case; labels use sentence case.
- **Building blocks:** primitives only (`<Card>`, `<Input>`, `<Btn>`) and
  tokens only. Use the existing success and error patterns; read errors with
  `serverMessage()`.

### B4. Regenerate API types

Run `pnpm gen:api` against a local backend that includes part A.

### B5. Pin the toolchain for Cloudflare Pages

- Add `"packageManager": "pnpm@10.24.0"` to `frontend/package.json`.
- Add `frontend/.node-version` containing `22`.
- **Keep `vercel.json`.** Vercel serves prod until Phase 4.

### B6. Verify

1. `pnpm typecheck`, `pnpm lint` and `pnpm build` all pass.
2. Against a local backend that includes part A:
   - the name appears on the login page, sidebar, mobile drawer, browser tab,
     receipt PDF, loan statement, day report print and report PDF
   - changing it in Settings updates every one of those
3. Against a backend **without** the endpoint: defaults appear and nothing
   crashes.
4. A non-SUPER_ADMIN user can neither see nor open Settings.

## Part C: Ops (a new top-level `ops/` folder)

These files are inert on the old server. They replace the old server-only
scripts on the new server.

### C1. Compose file

Recommended design: a **template** `ops/compose.yaml` driven by variables,
with one compose project per slug, so that nothing ever edits YAML. For
example:

```bash
docker compose -p finerp-<slug> -f ops/compose.yaml \
  --env-file /srv/finerp/env/<slug>.deploy up -d
```

- `<slug>.deploy` holds only the non-secret values `SLUG`, `PORT` and
  `CHANNEL`.
- The service sets:
  - `image: finerp-api:${CHANNEL}`
  - `container_name: finerp-api-${SLUG}`
  - `env_file: /srv/finerp/env/${SLUG}.env`
  - `ports: ["127.0.0.1:${PORT}:8000"]`
  - `restart: unless-stopped`
  - `mem_limit: 512m`
  - logging: json-file with `max-size: 10m`, `max-file: 5`
  - a healthcheck
- Ports: dev 8100, main 8101, franchises 8102 and up.

A different design is fine if you document it in the script headers.

### C2. `ops/env/app.env.example` and `ops/env/deploy.example`

Comment every variable:

| Variable | Note |
|---|---|
| `DB_HOST` | the Neon **direct** host, never one with `-pooler` |
| `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | |
| `SECRET_KEY` | generated per franchise; main reuses old prod's |
| `ALGORITHM` | `HS256` |
| `AWS_REGION` | `ap-south-1`, the S3 region; buckets stay in Mumbai |
| `S3_BUCKET_NAME` | |
| `CORS_ORIGINS` | |
| `CORS_ORIGIN_REGEX` | leave unset while Vercel lives; empty afterwards |
| `TRUST_FORWARDED_FOR` | `true` |
| `TRUSTED_PROXY_HOPS` | `1` |
| `NIGHTLY_JOB_HOUR`, `NIGHTLY_JOB_MINUTE` | |
| `ORG_DISPLAY_NAME`, `ORG_SHORT_NAME` | |

Real env files live in `/srv/finerp/env` (chmod 600) and never in git.

### C3. `ops/lib/common.sh` and `ops/release.sh`

**Carry over the old server's `release-uat.sh` behaviour:**

- preflight checks
- refusing a dirty tree
- `--dry-run`
- migration counts before and after, with a warning if migrations landed but
  the code was rolled back
- the health semantics: `/readyz` 200 means ready, an S3-only failure is
  degraded, anything else failed
- rollback on failure
- pushing last

**`ops/release.sh production`:**

1. Fetch, then merge `origin/develop` into `production` locally.
2. Build `finerp-api:<sha>`.
3. For each slug whose `.deploy` says `CHANNEL=production`:
   1. Run migrations in a one-off container with that slug's env:
      `docker run --rm --env-file <slug>.env finerp-api:<sha> python migrate.py apply`
   2. Point the `production` tag at the new sha and recreate that slug's
      container.
   3. Wait until it is healthy.
4. On any failure, re-tag the previous sha, recreate the containers and exit
   non-zero.
5. When everything is healthy, push `production`, which triggers Cloudflare
   Pages.
6. **While Vercel is still alive, also push `uat`** to the same commit, so the
   old frontend stays in sync. Make this a setting, for example
   `MIRROR_BRANCHES=uat`, that Phase 6 removes.

**`ops/release.sh develop`:** fetch `develop`, build, then migrate and restart
dev only. No push.

**Also:**

- `--only <slug>` targets one franchise.
- Keep the previous and current sha for each channel in `/srv/finerp/state/`.

### C4. `ops/new-franchise.sh <slug> "<Display Name>" "<Short Name>"`

1. **Validate the slug.** It must match `^[a-z][a-z0-9-]{1,20}$` and must not
   be `main`, `dev`, `app`, `api` or `www`.
2. **Allocate the next free port.**
3. **Write `/srv/finerp/env/<slug>.env`** from the example:
   - generate `SECRET_KEY` with
     `python3 -c 'import secrets; print(secrets.token_urlsafe(48))'`
   - prompt for the Neon direct connection fields, and never echo the password
   - set `CORS_ORIGINS=https://<slug>.sriadithyafinance.loan` and
     `S3_BUCKET_NAME=finerp-docs-<slug>`
   - stagger `NIGHTLY_JOB_MINUTE`
4. **Write `<slug>.deploy`.**
5. **Create the bucket** `finerp-docs-<slug>` in ap-south-1 with the AWS CLI:
   SSE-S3, and block all public access.
6. **Run migrations, then set up the organisation.** Set `org_settings` to the
   display and short names, then run `create_superadmin.py` interactively.
7. **[CONFIRM] Add the tunnel ingress.** Append
   `<slug>-api.sriadithyafinance.loan → http://localhost:<port>` to
   `/etc/cloudflared/config.yml` (keep the catch-all 404 last), then restart
   cloudflared.
8. **Print the DNS step and the Pages custom-domain step.**
9. **Start the container and health-check it.**

Make it re-runnable where practical, and give it `--dry-run`.

### C5. `ops/cloudflared/config.example.yml`

- Tunnel `finerp-singapore`, with a credentials-file path placeholder.
- Ingress for `dev-api`, `api` and the transitional `mrprawns.monster`
  hostnames.
- The catch-all `http_status:404` last.

### C6. Optional: `ops/backup.sh` and systemd units

These can also wait until Phase 6. The spec is in `phase-6-backups-and-cleanup.md`.

### C7. Verify

1. `bash -n` on every script, and `shellcheck` if it is installed.
2. `docker compose -f ops/compose.yaml config` with dummy env and deploy files.
3. `--dry-run` prints a sensible plan.
4. Run nothing against a real server.

## Done when

- [ ] Parts A, B and C merged into `develop` (ask the owner before pushing or merging)
- [ ] `STATUS.md` records the branch names and PR numbers, plus any deviation
      from this file
- [ ] Phase 1b can start
