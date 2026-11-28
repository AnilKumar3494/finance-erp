# Franchise rollout status

Update this file at the end of every phase. **Never put secrets here.** That
covers passwords, SECRET_KEYs, tokens, credential files and connection
strings that contain passwords.

## Phases

- [x] **Phase 0**: prep (owner), done 2026-10-11
- [x] **Phase 1**: code (part A backend, part B frontend, part C ops), done 2026-10-11 (PRs #84, #85 merged into `develop`)
- [x] **Phase 1b**: Phase 1 released to old dev and old prod, done 2026-10-11 (owner verified)
- [x] **Phase 2**: Singapore server built, dev moved, done 2026-10-12 (steps 2026-10-11; 26 h clean soak verified)
- [x] **Phase 3**: main cutover, done 2026-10-14 (cutover 2026-10-13 01:18-01:27 UTC; 2 clean nightlies; owner confirmed staff use)
- [ ] **Phase 4**: Cloudflare Pages and the new domain
- [ ] **Phase 5**: first franchise
- [ ] **Phase 6**: backups and cleanup

## Outputs for later phases

| Key | Value | Set in |
|---|---|---|
| Domain bought (date) | `sriadithyafinance.loan`, 2026-10-11, Cloudflare Registrar, auto-renew on, expires 2028; zone Active | 0 |
| Prod safety dump (date and where it's kept, not the contents) | 2026-10-11 12:21 UTC, `pg_dump` 18.4 vs server 18.6, `-Fc`, 9.9 MB, 18 tables + `schema_migrations`; kept only on owner's laptop `~/secure-backups/` (chmod 700/600), sha256 verified, server copy deleted. Needs pg_restore >= 18 | 0 |
| Env file the :8010 leftover loaded | `/home/ubuntu/finance-erp-uat/.env.neon-test` (its DB_HOST differs from both `.env.uat` and dev `.env`), so prod was not touched | 0 |
| Phase 1 branches and PRs | `feat/franchise-backend` (A + C: `5714b68`, `c800143`) = PR #84; `feat/franchise-frontend` (B: `365d542`) = PR #85. Both merged 2026-10-11; on `develop` as `30d3f20` (backend), `d4796ce` (ops), `3affef7` (frontend) | 1 |
| Deviations from `phase-1-code.md` | (1) NEW `backend/migrations/baseline.sql`: `migrate.py apply` on an empty DB loads it and records 001-025 (001 cannot build from scratch). (2) Rollback state is per slug (`state/<slug>.current` / `.previous`), not per channel; compose takes `IMAGE_TAG` so each container pins `finerp-api:<sha>`; the channel tag moves only after a full successful release. (3) `release.sh production --only <slug>` = no fetch/merge/push, brings one slug to the released `production` HEAD. (4) `release.sh` body runs inside `main()` so the merge can rewrite it safely. (5) `pnpm gen:api` was run and matched the hand-written types, but `src/api/generated.ts` is not tracked in the repo, so it was not committed. (6) PATCH with an empty body is a 422. (7) No `ops/backup.sh` (left for Phase 6). | 1 |
| New server (name, region, instance id) | finerp-app-server / ap-southeast-1 / `i-02b5fbd4cdd8ac591`, public IPv4 13.215.158.204 (not elastic; changes on stop/start, SSH alias `finerp-sg` on the owner's laptop). Ubuntu 24.04.4 arm64, t4g.medium, 30 GB gp3, 4 GB swap, SG `finerp-app-sg` (SSH from owner's 3 IPs), `ERP_Server_Role`, IMDSv2 hop limit 2 (proven: container reads S3), termination protection on. Docker 29.1.3, compose 2.40.3, psql/pg_dump 18.6, cloudflared 2026.10.0 (apt) | 2 |
| New tunnel (name, UUID) | finerp-singapore / `b69a828b-102b-4b88-bb1a-fa75225e0be3`. Config `/etc/cloudflared/config.yml` (dev routes only: `dev-api.sriadithyafinance.loan` and `sriadithya-dev.mrprawns.monster` -> :8100, catch-all 404); credentials JSON root 600 in `/etc/cloudflared/`; `cert.pem` in `~ubuntu/.cloudflared` (zone `sriadithyafinance.loan`). Old tunnel `sriadithya-uat` (`2ffbb777-...`) still serves old prod | 2 |
| Neon projects (name, region, Postgres version) | `finerp-dev` and `finerp-main`, AWS Asia Pacific 1 (Singapore), Postgres 18 (dev reports 18.6; main still empty, minor not checked), db `neondb` / owner `neondb_owner`, direct host `*.c-4.ap-southeast-1.aws.neon.tech`. Owner decided to keep these names (no `-db` suffix) | 2, 5 |
| Container ports | dev 8100, main 8101 | 2 |
| DB round trip after the move | 0.92 ms and 2.27 ms avg (2 runs of 20x `SELECT 1` from inside `finerp-api-dev`, 2026-10-11), was 195 ms Mumbai-Ohio | 2 |
| Main row counts at cutover | Exact counts on all 19 tables (incl. `schema_migrations` 25) identical source (Ohio, direct host, after stop) vs `finerp-main`: loans 4756, customers 4009, due_cycles 88670, transactions 57078, audit_logs 13122, users 17, vehicles 2488. `migrate.py status`: 0 pending, 0 drift, 25 | 3 |
| Nightly job duration after the move | dev: about 1 s (start 2026-10-11 22:00:00 UTC = 03:30 IST, summary logged 22:00:01; 13 loans scanned, 0 errors, 1x 30-day + 2x 60-day alerts). Too small to predict prod. Main baseline: last old-prod run 2026-10-12 21:30:00-22:30:53 UTC = 61 min, 1,496 loans, 0 errors (Mumbai-Ohio). Main on Singapore: first run 2026-10-13 21:30:00-21:31:10 UTC (03:00 IST 10-14) = **70 s**, 1,500 loans, 0 errors, 2 promoted to AWAITING_REVIEW (was 61 min, ~52x faster); second run 2026-10-14 21:30:00-21:31:07 UTC = **67 s**, 1,500 loans, 0 errors, 187 x 60-day alerts; dev ran separately at 22:00 UTC (13 loans, 0 errors). Dev runs 03:30 IST (`NIGHTLY_JOB_MINUTE=30`), staggered from main's 03:00 | 2, 3 |
| Cutover date and time | 2026-10-13. Old prod stopped 01:18:35 UTC (06:48:35 IST); main up 01:22:37 UTC; `sriadithya-uat` CNAME on the new tunnel ~01:27 UTC (06:57 IST). Downtime about 9 min. Owner moved the window up (app not used that day); outside IST business hours and after the old 03:00 IST nightly finished (04:00:53 IST) | 3 |
| Pages projects and their custom domains | `finerp-app` (branch `production`) -> `app.sriadithyafinance.loan`; `finerp-app-dev` (branch `develop`) -> `dev.sriadithyafinance.loan`. Both Git-connected to `AnilKumar3494/finance-erp` via the "Cloudflare Workers and Pages" GitHub app (selected repo only). Build settings: preset None, `pnpm build`, output `dist`, root `frontend`, build system v3, **no variables** (no `VITE_API_BASE_URL`; NODE_VERSION/PNPM_VERSION not needed: the log detected nodejs@22.22.0 + pnpm@10.24.0 from the repo pins), automatic production deploys on, preview branches None. Custom domains Active (auto CNAMEs to `*.pages.dev`, proxied). Bare `sriadithyafinance.loan` + `www.` -> placeholder proxied A `192.0.2.1` + Redirect Rule "bare and www to app" (static 302 to `https://app.sriadithyafinance.loan`, query string dropped). Staff switch 2026-10-19 ~16:00 UTC (21:30 IST). Earliest 4.9 (retire Vercel, drop `mrprawns.monster` tunnel hostnames + DNS, stop `uat` mirroring + delete `uat`): **2026-10-26**, with Phase 6 Part B. `mrprawns.monster` must stay registered until then (the Vercel bundle calls `sriadithya-uat.mrprawns.monster`) | 4 |
| Env file copies (6.3) | Owner's laptop `~/secure-backups/main.env` and `dev.env` (dir 700, files 600), copied 2026-10-13 straight from finerp-sg with `ssh ... cat > file` (never displayed). sha256 identical to the server files: main `7e2586511858...`, dev `bbaa09ad13dc...`. If a server file's sha256 changes (or a franchise is added), copy again. Owner decided (2026-10-13) the laptop copy is enough; no password-manager copy | 6 |
| Franchises (slug, port, bucket, Neon project) | | 5 |
| Backup bucket, schedule, last restore test | `s3://finerp-backups` (ap-southeast-1, created 2026-10-13 from finerp-sg via the role): SSE-S3, all 4 public-access blocks, ACLs disabled (BucketOwnerEnforced), versioning off, lifecycle `expire-after-30-days` (whole bucket, + abort incomplete uploads after 1 day), policy denies non-TLS. Objects `<slug>/<YYYY-MM-DD IST>.dump`. Script `ops/backup.sh` (PR #86, `989e9d6` on develop) installed at `/usr/local/sbin/finerp-backup` (root 755), units `/etc/systemd/system/finerp-backup.{service,timer}`; timer daily 20:00 UTC = 01:30 IST, Persistent. First run 2026-10-13 02:02-02:03 UTC (manual `systemctl start`): main 9,903,153 B, dev 192,623 B. Last restore test: 2026-10-13, PASSED: `main/2026-10-13.dump` into a scratch `postgres:18` (18.6) container on finerp-sg (127.0.0.1 only, removed after), exact counts identical on all 19 tables vs live `finerp-main` (read-only session); next test due ~2026-11-13 | 6 |

## Phase 3 handoff (written at the end of Phase 2, 2026-10-12)

Verified facts and corrections to `phase-3-main-cutover.md`. Where this
section and the phase file differ, this section wins; if the live systems
differ from both, stop and ask.

**Access and tooling (owner's laptop, WSL):**
- SSH aliases in `~/.ssh/config`: `finerp-sg` (new server, ubuntu@13.215.158.204,
  key `~/.ssh/finerp-singapore.pem`) and `finerp-old` (old server, ubuntu@13.127.180.138).
  Drive both servers with `ssh <alias> '<cmd>'` from the laptop; do not install
  an agent on a server. `scp -3 finerp-old:<src> finerp-sg:<dst>` works.
- Laptop `aws` CLI = `ak-laptop-readonly` (AmazonEC2ReadOnlyAccess only, region
  ap-southeast-1). It cannot read S3; run S3 checks on `finerp-sg` (instance role).
- Claude Code's safety classifier blocked `git push` to `production` in Phase 2
  even after the owner approved it; expect the same for prod pushes, stopping
  or restarting prod services, and writes to the prod DB. Hand the owner the
  exact `! <command>` instead.
- Secrets: the owner types them in a SEPARATE terminal (not `!`, whose output
  lands in chat). Server-to-server copy without printing worked well:
  `ssh finerp-sg "sed -i '/^NAME=CHANGE_ME$/d' <file>" && ssh finerp-old "grep -E '^(NAME1|NAME2)=' <src>" | ssh finerp-sg "cat >> <file>"`.
  Verify env files only by names, counts, `stat`, hash comparisons
  (`sha256sum` on each side, compare locally), never by printing values.

**Old prod facts (read-only check 2026-10-12, names only):**
- `~/finance-erp-uat/.env.uat` variables: DB_USER DB_PASSWORD DB_HOST DB_PORT
  DB_NAME AWS_REGION S3_BUCKET_NAME SECRET_KEY ALGORITHM CORS_ORIGINS
  NIGHTLY_JOB_LOCK_KEY NIGHTLY_JOB_HOUR. No `export` lines.
- ~~`NIGHTLY_JOB_LOCK_KEY` has a quoted value.~~ **Corrected in Phase 3 prep
  (2026-10-13):** it is a plain unquoted integer (anchored regex check); the
  earlier "quoted" reading came from a grep `["\x27]` class, which matches the
  digit 2. Copied as-is.
- **`DB_HOST` is the Ohio `-pooler` host.** Dump through the direct host:
  `H=${DB_HOST/-pooler/}` and `pg_dump -h "$H" ...` (as done for dev). Use the
  same for the 3.6 source counts.
- Old prod runs `fbe4f42d1bdc` on branch `uat`; `origin/production` =
  `origin/uat` = `fbe4f42d1bdc`; `develop` (`3affef7db4f2`) has 0 commits not
  in `production`. Re-check right before the cutover; if equal, 3.2's
  fast-forward is not needed.

**Corrections to the phase file:**
- **3.2 image: build only, never a real `release.sh production` before the
  restore.** A real run migrates (baseline into the empty `finerp-main`, which
  then collides with the restore), merges and pushes `production` + `uat`
  (Vercel prod build). Do `ops/release.sh production --dry-run`, then
  `sha=$(git rev-parse --short=12 origin/production); git archive "$sha":backend | docker build -t finerp-api:"$sha" -t finerp-api:production -`.
  release.sh tags with 12-char SHAs. `docker-buildx` is installed.
- **3.1 `main.env`:** start from the dev pattern (`/srv/finerp/env/dev.env`
  layout, `CHANGE_ME` placeholders, chmod 600). Set `NIGHTLY_JOB_HOUR=3` and
  `NIGHTLY_JOB_MINUTE=0` (dev runs 03:30 IST). Leave `ORG_*` unset (code
  defaults) unless the owner says otherwise; the prod display name lives in the
  restored `org_settings` row anyway. Main's SECRET_KEY must hash-match `.env.uat`.
- **3.6 / 2.7 count loop:** a working script is the Phase 2 pattern
  (`counts.sh <envfile> [strip-pooler]`, psql per table, `sslmode=require`);
  rewrite it in the scratchpad, copy to `/tmp` on each server, delete after.
- **3.11 "requests appear in docker logs" will not happen:**
  `backend/app/core/logging_config.py` sets `uvicorn.access` to WARNING. Prove
  traffic with the tunnel counter on `finerp-sg`:
  `curl -s localhost:20241/metrics | grep '^cloudflared_tunnel_total_requests '`
  before/after N requests (it moved by exactly N in Phase 2).
- **3.3 tunnel:** current `/etc/cloudflared/config.yml` has only the dev rules
  (`dev-api.sriadithyafinance.loan`, `sriadithya-dev.mrprawns.monster` -> :8100)
  and the catch-all. Add the two main rules above the catch-all, run
  `cloudflared tunnel --config /etc/cloudflared/config.yml ingress validate`,
  then `sudo systemctl restart cloudflared` (restarting also drops dev for a
  few seconds; harmless). `route dns` for `api.sriadithyafinance.loan` worked
  cleanly in Phase 2 (record shows as type "Tunnel" in the dashboard).
- **3.10 DNS:** same hand edit as dev: `mrprawns.monster` zone, `sriadithya-uat`
  CNAME -> `b69a828b-102b-4b88-bb1a-fa75225e0be3.cfargotunnel.com`, proxied.
  The old tunnel on the old server keeps its uat rule pointing at :8001; it
  becomes dead once the CNAME moves (harmless; rollback = point it back).
- **Schema:** after the restore, check whether prod has `whatsapp_reminder_log`
  / `whatsapp_settings` / `notification_logs` (Phase 0 counted 18 tables + 
  `schema_migrations`; dev has 18 + `schema_migrations` without the whatsapp
  ones). Record only; see the baseline item in Open issues.
- **Dump retention:** Neon will hold the only live copy. Ask the owner whether
  to keep `main-move.dump` on the laptop (`~/secure-backups/`, chmod 600,
  sha256) like the Phase 0 dump before deleting the server copies.
- **Audit IP check** (as in Phase 2): newest `audit_logs.ip_address` should be a
  real public IP, never 172.x / 127.0.0.1. Columns: `audit_logs(timestamp,
  action_type, target_table, ip_address)`; read-only `select` only on prod.
- **No test writes in prod.** Read-only verification only (3.11).

## Open issues

- Old-server leftover files listed in `00-context.md` (`uat_resync_full.sql.gz`
  with customer PII, `.env.neon-test`, `.env*.bak-rds*`,
  `EC2_RESYNC_FULL_INSTRUCTIONS.md`) are not covered by a Phase 0 step. Not
  deleted yet; owner to decide (otherwise Phase 6 removes the whole server).
- `containerd` is listening on 127.0.0.1:42127 on the old server, which the
  handoff docs don't mention (Docker installed there?). Localhost only, so no
  exposure. Ignore unless it matters for Phase 1b.
- `finerp-backend.service` (dev) still has `Wants=cloudflared-finerp.service`.
  Harmless now that the unit is masked; drop the line if the unit is edited.
- **Old-server release scripts break after Phase 1b (accepted, owner's call
  2026-10-11).** Phase 1 tracks `ops/lib/common.sh`; the old untracked one in
  `~/finance-erp-uat/ops/` is git-ignored (`/ops/` in `.git/info/exclude`),
  so the 1b merge silently replaces it. The 1b release itself still works
  (the script loads the old functions before merging), but any later
  `release-uat.sh` / `ops/deploy.sh` run on the old server fails at once with
  `preflight: command not found` (safely, before touching anything). Until
  Phase 3, a prod hotfix there is manual (merge, `migrate.py apply`,
  `systemctl restart finerp-backend-uat`). Backup of the old scripts and
  `data-loads/`: `~/finerp-legacy-ops-backup`. The old `wait_healthy` also
  reads `detail.checks` (the app returns `error.message.checks`), so an
  s3-only blip during the health check makes it roll back instead of warn.
- **Baseline vs real schema: checked in Phase 2 against dev (read-only, not fixed).**
  Scratch `postgres:18` bootstrapped by the image's `migrate.py apply` (loaded
  baseline, recorded 001-025) vs `pg_dump --schema-only` of the restored
  Singapore `finerp-dev`:
  1. **Baseline has 2 orphan columns dev lacks:** `customers.whatsapp_reminders_enabled`
     and `loans.reminders_enabled` (both `boolean DEFAULT true NOT NULL`). No
     migration or app code references them; they leaked from the unmerged
     WhatsApp-reminders work (`a22bfd1` / `e3a0b61`) via the local `erp-mig`
     DB. Harmless to inserts, but franchise DBs would differ from main.
  2. Dev has `notification_logs` + enum `notification_status` (PK, index on
     `customer_id`, FK to customers ON DELETE CASCADE, 0 rows); baseline omits
     them on purpose.
  3. Dev does **not** have `whatsapp_reminder_log` / `whatsapp_settings`
     (dev: 19 tables incl. `schema_migrations`). Prod was not inspected (out of
     scope in Phase 2); check it on the restored `finerp-main` in Phase 3.
  4. Cosmetic: dev's `schema_migrations` has table/column COMMENTs, the
     bootstrapped one does not.
  Decide before Phase 5 whether to drop the 2 columns from the baseline (new
  migration or baseline regen) and whether franchises need `notification_logs`.
- **`/readyz` shape.** The app reports checks under `error.message.checks`,
  not `detail.checks`; the old server's `ops/lib/common.sh` may therefore not
  detect "s3-only" correctly. The new `ops/lib/common.sh` reads both.
- **Request logs:** the phase file says requests should show in `docker logs`,
  but `backend/app/core/logging_config.py` sets `uvicorn.access` to WARNING, so
  successful requests are never logged. Use the cloudflared metrics counter
  (`curl -s localhost:20241/metrics | grep cloudflared_tunnel_total_requests`)
  to prove traffic reaches the new tunnel. Not changed.
- **Docker buildx** installed on the new server 2026-10-11 (0.30.1); builds no
  longer use the deprecated legacy builder.
- **Release image tags use 12-char SHAs** (`finerp-api:3affef7db4f2`), not the
  7-char form in the phase file.
- **First dev release had no `dev.previous`**; `release.sh` tagged the running
  image `rollback-dev` as its fallback. From the next release on, `dev.previous`
  exists.
- **Old dev's DB_HOST was the Ohio `-pooler` host;** the move dump used the same
  host with `-pooler` removed (direct). Old prod's `.env.uat` was not inspected;
  check its host form before the Phase 3 dump.
- **Old dev is stopped and disabled** (`finerp-backend`), files left in place.
  Rollback: `sriadithya-dev` CNAME back to `2ffbb777-...cfargotunnel.com`, then
  `sudo systemctl enable --now finerp-backend` on the old server. The old
  tunnel's config still has its dev ingress rule (dead, harmless).
- **Laptop AWS CLI** now uses IAM user `ak-laptop-readonly` with only
  `AmazonEC2ReadOnlyAccess` (no S3/IAM; S3 checks run on the server via the
  role), default region ap-southeast-1. Read back 2026-10-11: hop limit 2,
  HttpTokens required, termination protection true, `ERP_Server_Role`, 30 GB
  gp3. The old static key (`...TWEK`) was rejected by AWS.
- **Deferred to later (owner, 2026-10-12; review in Phase 6):**
  - `finerp-app-sg` allows SSH from 1 IP (`73.196.144.147/32`); the old
    `dev_finance_SG` allows 4. Add the other 3 only if the owner still connects
    from them; Session Manager is the fallback.
  - The new server's root EBS volume is unencrypted (env files with DB
    passwords and SECRET_KEYs live on it). Fixing it means snapshot, encrypted
    copy and volume swap; also consider turning on EBS encryption by default
    in ap-southeast-1 so later volumes are encrypted.
- **Phase 4:** the Cloudflare Pages projects must NOT set
  `VITE_API_BASE_URL`; the frontend derives each tenant's API from its
  hostname (`frontend/src/api/baseUrl.ts`).
- **Phase 5:** check whether `finance-erp-docs-uat` has a bucket CORS config
  (`aws s3api get-bucket-cors`); if so, new franchise buckets need the same.
  `new-franchise.sh` does not set one.
- **Phase 2/3:** set `NIGHTLY_JOB_HOUR=3` in main's env to keep today's
  03:00 IST run (the code default is 02:00).
- **Pre-existing, found in the Phase 3 soak (2026-10-13):** `GET /api/v1/loans/` 500s
  (`LoanResponse.interest_rate` "greater than 0", `ValidationError`) whenever a page
  includes one of 3 legacy CLOSED loans stored with `interest_rate = 0.00`
  (`61c8a055...`, `954f24bc...`, `3aa17f0d...`, created 2019-2025). The response model
  inherits the input `gt=0` rule (since `62ec781`, April). Old prod logged the same
  error on 2026-10-03 and 10-12, so not caused by the move. Main: 5 failures
  10:52-11:02 UTC on 10-13. Not fixed (fix = relax the rule on the response model,
  keep it on create/update; needs owner approval + a release).
- **Pre-existing, outside the rollout:** audit rows written in routes after the
  service has committed are never committed (confirmed for cash entries: 670
  rows, 0 audit rows locally). Tracked separately.

## Log

- 2026-10-11: handoff pack written.
- 2026-10-11: Phase 0 done. Killed the :8010 uvicorn (pid 430012, used
  `.env.neon-test`) and the :5173 vite (pid 432792). Stopped and masked
  `cloudflared-finerp` (the unit file sat in `/etc/systemd/system`, so it was
  moved to `/root/cloudflared-finerp.service.bak` before masking). `ss -tlnp`
  shows sshd, uvicorn :8000/:8001, `cloudflared.service` (pid 562, named
  tunnel), VS Code and containerd only. Domain bought. Prod dump taken and
  moved off the server. Neon `sriadithya-finance-test` deleted; 3 projects
  remain (uat, dev, ak-portfolio).
- 2026-10-11: Phase 1 code done; PRs #84 (backend + ops) and #85 (frontend) opened. Verified locally only:
  branding GET/PATCH role matrix (200/401/403/422), CORS default vs empty
  regex, baseline bootstrap of an empty DB (schema identical to a migrated
  DB), `create_superadmin.py` paths, Docker image healthy (`/readyz`: db ok,
  migrations ok, s3 fail as expected locally), real `release.sh production`
  run against a throwaway git origin + DBs (deploy, push, then a deliberate
  broken build rolled back in ~99 s with the migration warning), real
  `new-franchise.sh` run with aws/sudo/cloudflared stubbed (re-run is
  idempotent), shellcheck clean, frontend typecheck/build clean (lint and
  prettier unchanged from develop), headless-browser check 20/20 (name on
  login, sidebar, collapsed badge, drawer, tab title, receipt PDF, statement,
  day report print, report PDFs; EMPLOYEE cannot see or open Settings) and
  old-backend fallback 4/4. Nothing remote touched.
- 2026-10-11: Phase 1b done. The Phase 1 code (migration 025, branding settings,
  Settings screen) runs on old dev and old prod. The owner checked
  https://sriadithyafinance.vercel.app/settings as SUPER_ADMIN and reported
  "all good". The prod name was not changed. From now on the old server's
  `release-uat.sh` / `ops/deploy.sh` fail at preflight (see Open issues), so
  any prod fix before Phase 3 is manual.
- 2026-10-11: Phase 2 steps 2.1-2.11 done (Phase 2 not ticked: needs 1 day
  of clean running and the first nightly measurement). Server
  `i-02b5fbd4cdd8ac591` built; role from host and container OK (hop limit 2).
  `production` created from `uat` at `fbe4f42` (owner pushed). Neon
  `finerp-dev` / `finerp-main` created in Singapore (PG 18). Image
  `finerp-api:3affef7db4f2` built; Ohio dev dumped (pg_dump 18.4, direct host,
  191 KB) and restored into Singapore `finerp-dev`: exact row counts identical
  on all 19 tables, `migrate.py status` 0 pending / 0 drift / 25; dumps
  deleted on both servers. Schema check recorded in Open issues. Dev up on
  127.0.0.1:8100, `/readyz` db/s3/migrations ok; first real
  `release.sh develop` OK in 12 s (25 -> 25). Tunnel `finerp-singapore`
  running (4 sin edge connections); `dev-api` DNS via `route dns`, owner
  hand-edited the `sriadithya-dev` CNAME; both hostnames return ok (legacy
  host proven via tunnel request counter +3/3). Vercel dev E2E by owner:
  login, open finance, 2 uploads (present in S3, AES256), receipt print, 0
  errors in container logs. Audit IPs since the move: all `73.196.144.147`
  (owner's public IP), none 172.x/127.0.0.1. DB round trip 0.92 / 2.27 ms.
  Old dev `finerp-backend` stopped + disabled; old prod (`finerp-backend-uat`,
  `sriadithya-uat`, Ohio uat DB) untouched and still 200.
- 2026-10-12: Phase 2 done. Nightly job on Singapore dev: 2026-10-11
  22:00:00-22:00:01 UTC (03:30 IST), 13 loans, 0 errors. Soak check at
  19:47 UTC: `finerp-api-dev` up 27 h, 0 restarts, healthy, still on
  `3affef7db4f2`; `/readyz` ok on the server, `dev-api.sriadithyafinance.loan`
  and `sriadithya-dev.mrprawns.monster`; 0 error/traceback lines in the
  container logs; cloudflared active, 4 HA connections, 0 request errors (111
  requests), 0 ERR journal lines in 24 h. Old dev `finerp-backend` inactive;
  old prod `finerp-backend-uat` active and `sriadithya-uat` 200. Also on
  2026-10-11: `docker-buildx` installed; laptop AWS CLI moved to EC2-read-only
  user `ak-laptop-readonly` (read back hop limit 2, termination protection on).
  SSH IP list and EBS encryption deferred by the owner (see Open issues).
- 2026-10-13 01:00-01:15 UTC (06:30-06:45 IST): Phase 3 preparation 3.1-3.3
  done, nothing live touched. `main.env` (15 vars, 600) built from the dev
  layout; SECRET_KEY / ALGORITHM / NIGHTLY_JOB_LOCK_KEY piped old->new without
  printing, SECRET_KEY sha256 matches `.env.uat`; DB_* filled by owner (direct
  Singapore host, no `-pooler`). `main.deploy` = main / 8101 / production.
  `finerp-main` checked read-only: PG 18.6, 0 tables, only `public`. Server
  repo now has local branch `production` (tracks origin, `fbe4f42d1bdc`)
  checked out, which `release.sh production` requires; `release.sh production
  --dry-run` clean; image `finerp-api:fbe4f42d1bdc` (+ `:production`) built
  only, no migrate / container / state file. Tunnel: two `:8101` rules added
  (backup `config.yml.bak-phase3`), validated, cloudflared restarted (4 HA
  connections, request counter reset to 0 on restart), `daemon-reload` done
  (unit was never reloaded after the Phase 2 install). `route dns` created
  `api.sriadithyafinance.loan` (502 until main runs). Re-checked:
  origin/production = origin/uat = old prod HEAD `fbe4f42d1bdc`;
  develop/production backend+ops trees identical. Cutover not started.
- 2026-10-13: Phase 3 cutover done (Phase 3 NOT ticked: needs 2 days of staff
  use + nightly runs). C0 re-check: heads still `fbe4f42d1bdc`; old 03:00 IST
  nightly had finished (61 min, 1,496 loans, 0 errors). 01:18:35 UTC old prod
  `finerp-backend-uat` stopped (`sriadithya-uat/health` 502). Source counts
  (Ohio direct host) and `pg_dump` 18.4 via direct host (`-Fc`, 9.9 MB, 19
  TABLE DATA entries); `scp -3` to `/srv/finerp/backups/main-move.dump`
  (chmod 600), sha256 identical both sides. `finerp-main` re-checked empty,
  then `pg_restore` 18.6 `--single-transaction --exit-on-error`: exit 0 in 3 s.
  Counts diff empty (19 tables); `migrate.py status` 0 pending / 0 drift / 25.
  Schema (read-only): 19 public tables, `notification_logs` + enum
  `notification_status` present, `whatsapp_reminder_log` and
  `whatsapp_settings` ABSENT (same as dev), the baseline's 2 orphan columns
  absent. `org_settings` 0 rows (name from code defaults, unchanged); prod
  has 0 `documents`, so no preview test possible. Main started with
  `IMAGE_TAG=fbe4f42d1bdc` (release.sh's compose line), `state/main.current`
  written; `/readyz` db/s3/migrations ok locally and via
  `api.sriadithyafinance.loan`; scheduler `nightly_cycle_check @ 03:00
  Asia/Kolkata`; CORS preflight from `sriadithyafinance.vercel.app` allowed
  with credentials. Owner edited the `sriadithya-uat` CNAME (first save had a
  typo -> Cloudflare 530/1016; fixed): `/readyz` 200 5/5, tunnel counter +7
  for exactly 7 requests. Old service disabled (`is-enabled` disabled,
  inactive), nothing deleted. Owner checked the Vercel app (session kept,
  finance, collections, report): all good, no writes. Audit IPs since the
  cutover: 2 rows, both `73.196.144.147`, 0 private/loopback. Main logs 0
  error lines; the only tunnel request error was the expected pre-start 502
  on `api.` at 01:12. Ohio `sriadithya-finance-uat` untouched (keep >= 7 days,
  until at least 2026-10-20). Dump retention: owner chose to keep it; copied to
  laptop `~/secure-backups/main-move-2026-10-13.dump` (chmod 600, sha256
  `8ea562fb...` matches), server copies and `/tmp/counts.sh` deleted on both
  servers. Keep it (and the Phase 0 dump) until Phase 6 backups have a passing
  restore test. Remaining for the tick: first nightly (2026-10-13 21:30 UTC),
  second nightly, 2 days of staff use.
- 2026-10-13: Phase 6 part A (backups) done (Phase 6 NOT ticked: part B not
  started). Bucket `finerp-backups` created from
  finerp-sg (role) and every setting read back (see Outputs). PR #86
  (`ops/backup.sh` + `ops/systemd/finerp-backup.{service,timer}`)
  squash-merged by the owner as `989e9d6`; option (b): installed from
  `git show origin/develop:...` to fixed paths (script at
  `/usr/local/sbin/finerp-backup`, so the untracked file never blocks a
  release merge and a release never rewrites it mid-run), `systemd-analyze
  verify` clean, timer enabled (next 20:00 UTC). Server repo only fetched;
  `production` checkout untouched (catches up with the next normal release).
  Script reads the 5 `DB_*` keys with sed (env files are Docker-literal, never
  sourced), clears stale `PG*`, refuses `-pooler`, retries pg_dump once,
  checks `pg_restore -l` + `schema_migrations` data + size >= 20 KB and >= 50%
  of the newest S3 dump, uploads with SSE, reads the size back, always
  deletes the local file. Tested on dev only first (shellcheck 0.10.0 clean;
  6 failure paths each exit 1, nothing left locally, S3 object untouched).
  Manual run via systemd: both tenants ok, exit 0, 0 local leftovers. Restore
  test PASSED (19/19 tables equal, `schema_migrations` 25 / max 025; live
  `audit_logs` 13,124 = 13,122 at cutover + 2 since). Scratch container, workdir
  and temp scripts removed; `postgres:18` image kept on finerp-sg for the
  monthly test. Laptop dumps (`prod-safety-2026-10-11.dump`,
  `main-move-2026-10-13.dump`) may now be deleted; owner chose to KEEP both.
- 2026-10-13: 6.3 done. Owner chose laptop copies in `~/secure-backups/` (600) over
  the password manager; hashes match the server (see Outputs). Part A complete.
- 2026-10-13 02:44-02:46 UTC: released `826ac59` ("make the collateral
  vehicle optional", backend `update_loan` lets an ACTIVE loan with no vehicle
  attach one; replace/detach still 400) + `989e9d6` (`ops/backup.sh`, already
  installed by hand) with `ops/release.sh`. Owner chose to release to main
  during the Phase 3 soak. No migration (25 -> 25 on both), no env change.
  Dev: `3affef7db4f2` -> `826ac5985f73`, ready, both dev hostnames 200, new
  code present in the container (read-only grep). No functional test (no
  dev credentials given). Fresh backup before prod: `finerp-backup` run
  02:45 UTC, `main/2026-10-13.dump` 9,903,153 B (overwrote the 02:02 object,
  same key). Prod: `production` merged to `93aa54a16062`, main
  `fbe4f42d1bdc` -> `93aa54a16062`, ready, `api.` + `sriadithya-uat` `/readyz`
  200, 0 error lines in the logs; `production` and `uat` pushed (both
  `93aa54a16062`), exit 0. Server repo now has `production` at the merge, so
  the backup script's source is in sync. Vercel builds for `93aa54a`:
  `sriadithyafinance` (prod) and `finance-erp-xzjz` both success. Owner confirmed
  on prod: the amber no-vehicle caption shows on vehicle-less Awaiting-approval
  cards and not on cards with a vehicle, and in the approve dialog.
- 2026-10-13 19:50 UTC (01:20 IST 10-14): Phase 3 soak check, read-only.
  Owner released at 02:44-02:46 UTC on 10-13 (from 73.196.144.147, normal
  `release.sh`): develop gained `989e9d6` (ops backups) + `826ac59` (collateral
  vehicle optional, no migration); dev now `826ac5985f73`, main `93aa54a16062`
  (`main.previous` = `fbe4f42d1bdc`). Main up 17 h, 0 restarts, healthy;
  `/readyz` ok locally, via `api.` and `sriadithya-uat`; tunnel 4 HA
  connections, 9,907 requests, 1 request error (the known pre-start 502). Old
  prod inactive + disabled. Staff use since cutover: 211 transactions created,
  205 confirmed, 4 loans approved, 2 users; audit IPs 106.0.38.74 / .77 (staff)
  and the owner's, 0 private/loopback. Only app errors: the pre-existing
  zero-interest-rate list 500 (Open issues). First nightly on main not yet
  run (due 21:30 UTC).
- 2026-10-13 22:13 UTC: first nightly on main (read-only check). One run:
  21:30:00-21:31:10 UTC, 70 s, 1,500 loans scanned, 0 errors, 2 cycles ->
  AWAITING_REVIEW (old Mumbai-Ohio baseline 61 min). Old prod still inactive +
  disabled, so no second run; dev's own run 22:00:00-22:00:01 UTC (13 loans, 0
  errors). Main and dev up 19 h, 0 restarts, healthy; `/readyz` ok; tunnel
  request errors still 1 (the known pre-start 502). No new app errors (the
  66th grep hit is the summary line's `'errors': 0`; the rest are the known
  zero-rate list 500s). Phase 3 not ticked: second nightly + 2-day staff use
  pending.
- 2026-10-14 16:25 UTC (21:55 IST): Phase 3 soak check, read-only. Main and dev
  up 38 h, 0 restarts, healthy, still `93aa54a16062` / `826ac5985f73`;
  `/readyz` ok locally, via `api.` and `sriadithya-uat`; old prod inactive +
  disabled; tunnel 4 HA connections (one normal QUIC reconnect 16:15 UTC),
  request errors still 1; no new app errors since 10-13 (only the 5 known
  zero-rate list 500s); backup timer ran 10-13 20:00 UTC, next 10-14 20:00.
  **No staff activity on 10-14 IST** (0 audit rows, 0 transactions; tunnel
  +5 requests since 10-13 22:13 UTC), while 10-13 had 433 audit rows and 211
  transactions. Path verified working from outside: Vercel bundle calls
  `https://sriadithya-uat.mrprawns.monster/api/v1`, CORS preflight from the
  Vercel origin 200 + allow-origin, branding 200. So far 1 working day of
  staff use and 1 nightly run; Phase 3 not ticked. Asked owner whether 10-14
  was a non-working day.
- 2026-10-14 22:13 UTC: second nightly on main (read-only check). One run
  (2 summaries since cutover = one per night): 21:30:00-21:31:07 UTC, 67 s,
  1,500 loans, 0 errors, 0 promoted, notify_60_days 187 (= the 187
  CYCLE_MILESTONE_60 audit rows, system-written 21:30:02-21:31:04, no user/IP;
  last night 0, so a due-date cluster ~60 days back, not an error). Main/dev
  up 43 h, 0 restarts, healthy; `/readyz` ok locally and via `sriadithya-uat`;
  tunnel request errors still 1; no new unhandled exceptions (only the 5
  zero-rate list 500s on 10-13); backup ran 20:00:05-20:00:16 UTC; old prod
  inactive + disabled. Staff use since cutover: 211 transactions, 205
  confirmed, 4 approvals, 2 users active, 0 private/loopback IPs, but all on
  10-13 IST; no staff activity on 10-14 IST. Phase 3 still NOT ticked: waiting
  for the owner on the 2-days-of-staff-use item.
- 2026-10-14: Phase 3 done. Owner confirmed staff worked normally with no
  complaints (10-14 was not a working day; owner accepted 10-13's full day of
  use as meeting the 2-day item). Done-when: cutover time recorded (Outputs
  table), one nightly per night with durations (70 s, 67 s), staff use
  confirmed. Release main only with `ops/release.sh production` on finerp-sg.
  Keep Ohio `sriadithya-finance-uat` untouched until at least 2026-10-20.
  Open for later: zero-rate loan list 500 (fix branch
  `fix/loan-response-legacy-rates`, not released). Next: Phase 4.
- 2026-10-19: Phase 4 steps 4.1-4.8 done (Phase 4 NOT ticked: waiting for
  staff to be confirmed on `app.`). Re-checked first, read-only: `baseUrl.ts`
  on production = develop (app. -> api., <x>. -> <x>-api., env wins);
  `.node-version` 22 + `pnpm@10.24.0`; `frontend/public` has no 404.html /
  `_redirects`; CORS_ORIGINS in main.env / dev.env already held `app.` / `dev.`
  (no container recreate); heads production = uat `93aa54a16062`, develop
  `826ac5985f73`, = running images. Owner created Pages projects `finerp-app`
  and `finerp-app-dev` (first attempt landed in the Workers flow; nothing
  created there). Build of `93aa54a1`: success, nodejs 22.22.0, pnpm 10.24.0;
  develop's build is byte-identical (frontend trees equal). Bundle check on
  `*.pages.dev` and the custom domains: `baseURL: resolve(window.location.hostname,
  void 0)` (no env URL baked in), 0 `mrprawns` / `vercel.app` strings, no
  hard-coded API URL. Deep links `/finances`, `/reports`, `/finances/<id>`
  200 = index shell on `app.` and `dev.`. CORS preflight (OPTIONS
  `/api/v1/auth/me`): app.->api. 200 + allow-origin + credentials; dev.->dev-api.
  200; app.->dev-api., dev.->api., finerp-app.pages.dev->api. 400 (refused);
  vercel.app->api. still 200. `/readyz` api. + dev-api. ok (db/s3/migrations).
  Owner's browser check on `app.` (read-only): login POST to
  `api.sriadithyafinance.loan/api/v1/auth/login` 200, ~158 requests all 200
  (loans list, finance detail, documents, identity proofs), receipt PDF shows
  "Sri Adithya Finance"; on `dev.`: `/auth/me` to `dev-api.` 200. 4.7 done on
  owner's request: two proxied placeholder A records + Redirect Rule (302,
  chosen over 301 to keep the bare domain free for a future site); curl: http/
  https bare and www -> 302 `https://app.sriadithyafinance.loan/`, other hosts
  unaffected. Staff message sent 2026-10-19 ~16:00 UTC (21:30 IST). Baseline
  then: main/dev up 6 d healthy, tunnel 18,858 requests / 1 error (the known
  pre-start 502), 0 error lines in main's logs (6 h). Nothing changed on the
  server, no release, no push. Earliest 4.9: 2026-10-26 (out of scope here).
  Note: a dev bearer token appeared in a screenshot in the session; owner
  advised to change the dev password (dev only).
- 2026-10-19: owner turned OFF auto-renew for `mrprawns.monster` at Porkbun;
  it expires **2026-11-03 23:59 UTC**. The Vercel apps call
  `sriadithya-uat/-dev.mrprawns.monster`, so they break on that date
  regardless: do 4.9 (pause Vercel, remove the two tunnel hostname rules + the
  zone's records) between 2026-10-26 and 2026-11-02, and move any staff still on
  vercel.app before then. Porkbun shows 8 records in that zone (DNS on
  Cloudflare); owner to confirm none of the non-FinERP ones are still needed.
  Nothing on `sriadithyafinance.loan` depends on it.
