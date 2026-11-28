# Franchise rollout: shared context

Snapshot date: 2026-10-11. Every agent reads this file before its phase file.
The owner (Anil) made the decisions below in a planning session; treat them
as final.

## 0. Progress so far (updated 2026-10-11)

- **Phase 0 done:**
  - leftovers on the old server stopped
  - `sriadithyafinance.loan` bought (zone Active)
  - prod safety dump taken: Postgres **18.6**, now on the owner's laptop only
  - Neon `sriadithya-finance-test` deleted
- **Phase 1 done:** PRs #84 and #85 merged into `develop`.
  - `ops/` is now **in the repo**: `compose.yaml`, `release.sh`,
    `new-franchise.sh`, `lib/common.sh`, `env/*.example` and
    `cloudflared/config.example.yml`.
  - New `backend/migrations/baseline.sql`: `migrate.py apply` on an empty DB
    loads it and records 001-025.
- **Phase 1b done:** the Phase 1 code runs on old dev and old prod; the owner
  verified it.
- **Next: Phase 2.**
- **`STATUS.md` is the live record,** including the deviations from the
  phase files and the open issues. Read it after this file.

## 1. Goal

FinERP (this repo) is the ERP for Sri Adithya Finance, an Indian
vehicle-finance NBFC. It runs today as one organisation. The owner plans to
open franchises, about 3 in the next 1-2 years. Each franchise uses the same
app but must have completely separate data.

Two other goals are part of the same work:

- **Fix today's biggest performance problem.** The server is in Mumbai and the
  database is in Ohio.
- **Make the setup portable to Azure later.**

## 2. Final decisions (do not re-open)

| # | Decision | Why |
|---|---|---|
| 1 | **A fully separate stack per franchise.** Each gets its own Neon project, backend container, S3 bucket, SECRET_KEY and env file. All franchises run the same code at the same version. | Financial and KYC data stays isolated, and the single-organisation code needs no tenant filter. A franchise that leaves gets a database dump. |
| 2 | **No combined reporting across franchises.** The owner keeps their own SUPER_ADMIN account in every franchise and monitors each one directly. | Owner's choice: "never, for now". |
| 3 | **One frontend build serves every franchise.** It picks its backend from the hostname. | One deploy. Adding a franchise means adding a domain. |
| 4 | **The organisation name is stored per franchise in the database.** A SUPER_ADMIN edits it in a Settings screen; env values supply the defaults until someone saves. Receipts and statements print **only the name** for now. | The owner wants the name changeable quickly: "Sri Adithya Finance – Vizag" now, possibly a different name later. |
| 5 | **Domain `sriadithyafinance.loan`** on Cloudflare Registrar. Staff-only for now; WhatsApp notifications come later. | Owner's choice. |
| 6 | **The server and the database both move to Singapore** (AWS ap-southeast-1 and Neon AWS Singapore). S3 buckets stay in Mumbai. | A database round trip from Mumbai to Ohio measured 195 ms; in the same region it is about 1-2 ms. The owner said any location is fine. |
| 7 | **The backend runs in Docker**, one container per franchise, managed with docker compose. | Today prod shares dev's Python virtualenv; containers fix that and make an Azure move easy. |
| 8 | **The frontend moves from Vercel Hobby to Cloudflare Pages.** | Vercel Hobby forbids commercial use, and DNS is already on Cloudflare. |
| 9 | **Franchises start with an empty book.** An import may be needed later; one-off legacy import scripts exist on the old server (`~/finance-erp-uat/ops/data-loads`). | Owner's choice, with the option kept open. |
| 10 | **All containers share one IAM instance role with S3 access.** | Owner accepted this. Tightening IAM is a later to-do. |
| 11 | **Automated backups come last (Phase 6), but take a manual pg_dump before every data move.** | Owner's sequencing. RDS is deleted, so Neon now holds the only live copy. |
| 12 | **Slugs:** `main` is Sri Adithya Finance (the owner's company) and `dev` is testing. Each franchise gets a short permanent slug, such as `vizag`, chosen later. | The slug is internal and permanent; the display name can change. |

## 3. Glossary

- **Tenant / franchise**: one isolated copy of backend, database and bucket.
  The owner's own company is the tenant `main`.
- **Slug**: the permanent lowercase id of a tenant (`main`, `dev`, `vizag`). It
  appears in container, Neon project, bucket and env file names, and in a
  franchise's web address. Staff never see it, apart from that address.
- **Display name**: what staff and customers see, such as "Sri Adithya Finance –
  Vizag". It is edited in Settings.
- **Channel**: `production` covers main plus the franchises and follows branch
  `production`. `develop` covers the dev tenant and follows branch `develop`.
- **Old world / new world**: the setup before and after this rollout.

## 4. Old world (verified 2026-10-10)

### AWS (Mumbai, ap-south-1)

- **EC2 `erp_dev_server`** (`i-0a81218ab7bf148c4`): t4g.medium ARM64, Ubuntu
  24.04, 3.7 GiB RAM plus 4 GB swap, 38 GB disk, Elastic IP `13.127.180.138`.
  **Despite its name it also runs PROD.**
- **Security group `dev_finance_SG`**: SSH from the owner's 3 IPs, plus port
  8000 from their home IP. The world-open SSH, 80 and 443 rules were removed
  on 2026-10-10.
- **IAM role `ERP_Server_Role`**: AmazonS3FullAccess,
  AmazonSSMManagedInstanceCore, and AmazonRDSFullAccess (a leftover, since RDS
  is deleted).
- **S3 buckets**: `finance-erp-docs-uat` holds PROD documents;
  `finance-erp-docs-dev` holds dev documents. Both use SSE-S3. KMS is unused:
  no `KMS_KEY_ID` is set anywhere.
- **RDS** is deleted, including snapshots. AWS costs about $23-24 a month.

### On the old server

| | DEV | PROD (called "uat") |
|---|---|---|
| Tree | `/home/ubuntu/finance-erp`, branch `develop` | `/home/ubuntu/finance-erp-uat`, a **git worktree of the dev clone**, branch `uat` |
| Service | `finerp-backend.service`, uvicorn on :8000 (0.0.0.0) | `finerp-backend-uat.service`, uvicorn on :8001 (0.0.0.0) |
| Env | `backend/.env`, auto-loaded by pydantic | `.env.uat`, the systemd EnvironmentFile |
| Virtualenv | `backend/venv` | **a symlink to the DEV venv** |
| Deploy | `~/finance-erp/deploy.sh` (untracked) | `ops/release-uat.sh`, `ops/deploy.sh`, `ops/lib/common.sh`. These were never committed and are excluded through `.git/info/exclude`. |

- **Tunnel**: `cloudflared.service` runs `/usr/bin/cloudflared` with
  `/etc/cloudflared/config.yml`, named tunnel
  `2ffbb777-cedb-4372-99bf-0d412079905c`. It routes
  `sriadithya-uat.mrprawns.monster` to :8001 and
  `sriadithya-dev.mrprawns.monster` to :8000, and it starts at boot.
- **Leftovers** (Phase 0 removes them):
  - `cloudflared-finerp.service`, a quick tunnel to :8000
  - uvicorn on 127.0.0.1:8010 (pid 430012, started 2026-09-21 for Neon testing)
  - vite on *:5173 (pid 432792)
  - the files `uat_resync_full.sql.gz` (contains customer PII),
    `.env.neon-test`, `.env*.bak-rds*` and `EC2_RESYNC_FULL_INSTRUCTIONS.md`
- **No deploy script installs Python packages.** Because the venv is shared,
  a manual `pip install` changes dev and prod at the same time.
- **How prod is released today**:
  1. `cd ~/finance-erp-uat && ./ops/release-uat.sh` merges `origin/develop`
     into `uat` locally.
  2. It applies migrations and restarts the service.
  3. It health-checks `/readyz`. An S3-only failure counts as degraded, not
     failed.
  4. On failure it rolls the code back.
  5. Last, it pushes `uat`, which triggers Vercel.
- **Old server ops scripts**: `ops/lib/common.sh` holds the health-check logic.
  `wait_healthy` polls `/readyz` for up to 90 s. It returns 0 when ready, 2 when
  only S3 fails (it parses the JSON `detail.checks`), and 1 otherwise. Ask the
  owner to `cat` the scripts if you need them verbatim. (Phase 1 found the app
  actually reports the checks under `error.message.checks`; the new
  `ops/lib/common.sh` reads both shapes.)

### Neon (all AWS US East 2, Ohio; free plan)

- `sriadithya-finance-uat`: **PROD data** (about 98 MB, about 4,700 loans).
- `sriadithya-finance-dev`: dev data (about 35 MB). This is a throwaway test
  environment, so writes there are fine.
- `sriadithya-finance-test`: a stale copy from the migration. Phase 0 deletes
  it.
- `ak-portfolio`: an unrelated personal project. **Never touch it.**
- The free plan gives each project 1 GB storage, 100 CU-hours a month,
  autoscaling to 2 CU and 10 branches. Compute sleeps after about 5 minutes
  idle.

### Domains, Vercel, Git

- **`mrprawns.monster`** is registered at Porkbun, with DNS on Cloudflare. The
  new domain goes into the same Cloudflare account.
- **Vercel (Hobby plan)**:
  - `sriadithyafinance` serves https://sriadithyafinance.vercel.app, the PROD
    frontend. It builds branch `uat` with root `frontend`, and
    `VITE_API_BASE_URL` points at the prod API.
  - `finance-erp-xzjz` serves https://finance-erp-xzjz.vercel.app, the dev
    frontend. Its `VITE_API_BASE_URL` is
    `https://sriadithya-dev.mrprawns.monster/api/v1`.
- **GitHub** `AnilKumar3494/finance-erp`: `develop` is the integration branch,
  and PRs are squash-merged into it. `uat` is live; on 2026-10-10 it contained
  all of `develop`.

### Measurements

- **Database round trip** Mumbai to Ohio: 195 ms average (20 × `SELECT 1`).
- **Nightly job** (APScheduler, 03:00 IST on prod): about 70 minutes for 1,495
  loans. Each loan is locked, read and committed one at a time.

## 5. New world (target)

| Thing | Name / value |
|---|---|
| Server | `finerp-app-server`, ap-southeast-1, t4g.medium ARM64, Ubuntu 24.04, termination protection on |
| Security group | `finerp-app-sg`: SSH from the owner's IPs only, no web ports (the tunnel brings traffic in) |
| IAM | reuse `ERP_Server_Role`; instance metadata IMDSv2 with **hop limit 2** |
| Layout | `/srv/finerp/repo` (git clone), `/srv/finerp/env` (chmod 700), `/srv/finerp/state`, `/srv/finerp/backups` |
| Env files | `/srv/finerp/env/<slug>.env` (app env, chmod 600) |
| Image | `finerp-api:<git sha>`, plus moving tags `finerp-api:production` and `finerp-api:develop` |
| Containers | `finerp-api-dev` on 127.0.0.1:8100 (develop), `finerp-api-main` on 127.0.0.1:8101 (production), `finerp-api-<slug>` on 127.0.0.1:8102 and up (production) |
| Tunnel | `finerp-singapore` (`cloudflared.service` on the new server) |
| Main addresses | `app.sriadithyafinance.loan` (frontend), `api.sriadithyafinance.loan` (backend) |
| Dev addresses | `dev.sriadithyafinance.loan`, `dev-api.sriadithyafinance.loan` |
| Franchise addresses | `<slug>.sriadithyafinance.loan`, `<slug>-api.sriadithyafinance.loan` |
| Legacy addresses | `sriadithya-uat/-dev.mrprawns.monster`: repointed to the new tunnel during the move, removed in Phase 4/6 |
| Neon (Singapore) | `finerp-main`, `finerp-dev`, `finerp-<slug>`. Use **direct** endpoints, not `-pooler`. |
| S3 (Mumbai) | main uses `finance-erp-docs-uat` (kept), dev uses `finance-erp-docs-dev` (kept), each franchise gets `finerp-docs-<slug>` (new) |
| Cloudflare Pages | `finerp-app` builds branch `production` and serves `app.` plus every franchise domain. `finerp-app-dev` builds branch `develop` and serves `dev.` |
| Git | `develop` (testing) and `production` (live; created from `uat`, which it replaces) |
| Releases | on the new server: `ops/release.sh production`, `ops/release.sh develop` |

## 6. Repo pointers

**Backend:**

- `backend/main.py`: CORS middleware (the hard-coded vercel.app regex),
  router registration, and the `/health`, `/readyz` and `/migrations`
  endpoints.
- `backend/app/core/config.py`: all settings (pydantic-settings; reads env and
  `.env`).
- `backend/app/core/scheduler.py`: the nightly job. It uses **session-level**
  `pg_try_advisory_lock` / `pg_advisory_unlock`.
- `backend/app/utils/s3.py`: every S3 call. This is the only file to change
  for Azure Blob later.
- `backend/app/utils/client_ip.py`: X-Forwarded-For handling
  (`TRUST_FORWARDED_FOR`, `TRUSTED_PROXY_HOPS`).
- `backend/app/dependencies/auth.py`: `get_current_user`, `require_admin`,
  `require_super_admin`.
- `backend/app/services/auth.py`: `create_user()` refuses SUPER_ADMIN on
  purpose; `hash_password()`.
- `backend/migrate.py` and `backend/migrations/NNN_*.sql`: the latest
  migration is `024_loans_first_emi_date.sql`.

**Frontend:**

- `frontend/src/api/client.ts`: the axios `baseURL`, currently
  `VITE_API_BASE_URL ?? '/api/v1'`.
- Hard-coded "Sri Adithya Finance":
  - `frontend/src/features/loans/branding.ts` (`ORG_NAME`), used by
    `receiptPdf.ts`, `loanStatement.ts`,
    `src/features/reports/dayReportPrint.ts` and `reportPdf.ts`
  - `src/components/nav/navConfig.ts` (`BRAND`), used by `Sidebar.tsx` and
    `MobileDrawer.tsx`
  - `src/features/auth/pages/LoginPage.tsx`
  - `frontend/index.html` (`<title>`)
- `frontend/vercel.json`: an SPA rewrite. Keep it until Vercel is retired.

**Conventions:** `CLAUDE.md`, `frontend/AGENT_CONTEXT.md` and
`backend/CODESTYLE.md`.

## 7. Safety rules for every agent

1. **Read first.** Read your phase file and this file completely, and check
   the prerequisites in `STATUS.md`.
2. **[USER] steps need the owner's hands.** That means console clicks (AWS,
   Neon, Cloudflare, GitHub), browser logins, typing passwords, and any
   command the session's safety checks block. Restoring into Neon and
   restarting prod services are typically blocked. Give the exact command and
   ask the owner to run it by typing `! <command>`.
3. **[CONFIRM] steps: ask first.** Always ask before:
   - writing to a prod database
   - stopping or restarting prod
   - changing DNS for a live hostname
   - deleting anything (Neon projects, buckets, servers, branches, tunnels)
   - `git push`
   - merging into `develop` or `production`
4. **Secrets never go into chat, the repo, `STATUS.md` or logs.** Secrets
   here means DB passwords, SECRET_KEYs, tunnel credential JSON, deploy keys
   and tokens. Env files exist only on servers (chmod 600). Each server
   sources only its own env files. Move data between servers as dump files,
   never as credentials.
5. **Never test against prod.** Backend service functions call `db.commit()`
   themselves, so a try/finally rollback does not make a test safe.
6. **Migrations: add a new numbered SQL file; never edit an applied one.**
   Build new databases with `python migrate.py apply`: on an **empty**
   database it loads `backend/migrations/baseline.sql` (the schema at 025) and
   records 001-025, then applies anything newer (Phase 1 added this; 001 alone
   cannot build from scratch). Otherwise restore dumps **with**
   `schema_migrations`. On 2026-06-22 a schema loaded without its tracker rows
   made `migrate.py` try to replay from 001.
7. **No new pip or npm dependencies without the owner's approval.**
8. **Follow the repo conventions:**
   - Frontend style: no semicolons, single quotes, trailing commas.
   - Use primitive wrappers, not raw MUI, and no hex colours outside
     `tokens.css`.
   - UI copy: Title Case for titles and buttons, sentence case for field
     labels.
   - API errors arrive as `{error:{message,...}}`; read them with
     `serverMessage()`.
9. **Git:** commit or push only when the owner says so. Branch off `develop`;
   PRs are squash-merged.
10. **Ask instead of guessing** on UX or design questions.
11. **When done**, update `STATUS.md` (no secrets) and report the
    verification evidence.

## 8. Gotchas

1. **Neon pooled endpoints break the nightly job lock.** The scheduler uses
   session-level advisory locks, which PgBouncer transaction pooling breaks.
   Use the direct host, the one without `-pooler`.
2. **IMDSv2 hop limit must be 2 on the new server.** Otherwise containers
   cannot get the instance role's credentials, S3 calls fail, and `/readyz`
   shows `s3: fail`.
3. **Client IPs inside Docker.** cloudflared reaches containers through the
   Docker bridge, so the app sees a 172.x address as the peer. Set
   `TRUST_FORWARDED_FOR=true` and `TRUSTED_PROXY_HOPS=1`, and bind container
   ports to 127.0.0.1 only. `client_ip.py` then takes the right-most
   X-Forwarded-For entry, which Cloudflare appends. Without this, every user
   shares one rate-limit bucket and audit logs record the bridge IP.
4. **`AWS_REGION` is the S3 region.** Keep `ap-south-1`, because the buckets
   stay in Mumbai even though the server moves to Singapore.
5. **CORS on the old servers depends on a hard-coded regex** in
   `backend/main.py` that allows the two vercel.app projects. Phase 1 moves it
   into a setting whose **default is that same regex**, so the old servers keep
   working. Phase 6 removes the default.
6. **Keep main's SECRET_KEY identical to old prod's,** so nobody is logged out
   at cutover. Each franchise gets a new key.
7. **The new domain logs staff out once,** because tokens are stored per web
   address.
8. **`cloudflared tunnel route dns` can attach the login zone to hostnames
   from another zone.** Always check the resulting record in the dashboard.
   For `mrprawns.monster` hostnames, edit the CNAME by hand: target
   `<tunnel-uuid>.cfargotunnel.com`, proxied.
9. **pg_dump's major version must be at least the server's.** Neon runs
   Postgres 18 (prod 18.6). Use `postgresql-client-18` from the PGDG apt repo.
   The old server already has `pg_dump` 18.4.
10. **Run one uvicorn worker per container.** The nightly scheduler runs
    in-process.
11. **Only the server-side CLI may create a SUPER_ADMIN** (Phase 1, A4). The
    API refuses on purpose.
12. **Stale shell variables win over `.env`.** pydantic-settings prefers real
    environment variables, so exported `DB_*` values in a shell silently
    override the file. Use a fresh shell or `--env-file`.
13. **There is no backend test harness and no frontend test runner.**
14. **Free-tier Neon sleeps after about 5 minutes idle,** so the first request
    afterwards is slower. Keeping it awake 24/7 would exceed the free 100
    CU-hours.
15. **On the new server, install cloudflared only from the apt package.** The
    old server has a leftover second binary in `/usr/local/bin`.
16. **The old server's release scripts no longer work (since Phase 1b).** The
    tracked `ops/lib/common.sh` replaced the old untracked one, so
    `release-uat.sh` and `ops/deploy.sh` fail at preflight. Until Phase 3,
    any prod fix on the old server is manual: merge, `migrate.py apply`,
    `systemctl restart finerp-backend-uat`. After Phase 3, release only with
    `ops/release.sh` on the new server. A backup of the old scripts is at
    `~/finerp-legacy-ops-backup` on the old server.
17. **Never run a real `release.sh` against an empty database you plan to
    restore into.** `migrate.py apply` on an empty DB loads `baseline.sql`,
    and the restore would then collide with it. Restore first, then release.
18. **`/readyz` reports its checks under `error.message.checks`,** not
    `detail.checks`.
