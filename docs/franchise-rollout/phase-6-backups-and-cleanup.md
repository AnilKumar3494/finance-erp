# Phase 6: Backups and cleanup

**Goal:** automatic daily backups of every tenant, and nothing left of the
old world.

**Prerequisites:**

- **Part A (backups)** can start any time after Phase 3, and sooner is safer.
  RDS is gone, so Neon holds the only live copy of the data.
- **Part B (cleanup)** needs at least 7 days of normal use after Phase 4, and
  a verified restore test from part A.

**Ask the owner before every deletion in this phase.**

## Part A: Backups

### 6.1 [USER][CONFIRM] Create the backup bucket

| Setting | Value |
|---|---|
| Name | `finerp-backups` |
| Region | ap-southeast-1 |
| Encryption | SSE-S3 |
| Public access | block all |
| Lifecycle | expire objects after 30 days |

### 6.2 `ops/backup.sh` (in the repo; skip if Phase 1 already wrote it)

- For each `/srv/finerp/env/*.env`:
  1. Run `pg_dump -Fc --no-owner --no-privileges` against the direct
     endpoint.
  2. Upload the result to `s3://finerp-backups/<slug>/<YYYY-MM-DD>.dump`.
  3. Delete the local file.
- Keep going if one tenant fails, but exit non-zero at the end.
- Log to the journal.

### 6.3 Back up the env files

The env files hold the only copies of the DB credentials and SECRET_KEYs.
**[USER]** The owner picks where copies live:

- AWS SSM Parameter Store (SecureString), or
- a password manager, or
- encrypted copies in `finerp-backups`

Losing an env file can be recovered from (reset the Neon password; a new
SECRET_KEY only logs staff out), but it is a nuisance.

### 6.4 systemd units

Add `ops/systemd/finerp-backup.service` and `ops/systemd/finerp-backup.timer`:

- Run daily at 01:30 IST (20:00 UTC), before the nightly jobs.
- `Persistent=true`.
- Install both into `/etc/systemd/system` and enable the timer.

### 6.5 Restore test (now, then monthly)

1. Restore the latest `main` dump into a scratch database. A Neon branch of
   `finerp-main` works; free projects allow 10 branches.
2. Compare exact row counts with the live database.
3. Record the date and result in `STATUS.md`.
4. Delete the scratch branch afterwards.

### 6.6 How to check backups

- `systemctl list-timers | grep finerp`
- `journalctl -u finerp-backup -n 50`
- `aws s3 ls s3://finerp-backups/main/ | tail`

Alerting can come later, for example through WhatsApp once notifications exist.

## Part B: Cleanup

### 6.7 Preserve the legacy import scripts

- Copy `~/finance-erp-uat/ops/data-loads/*.py` and its two instruction `.md`
  files from the old server into the repo under `ops/legacy-data-loads/`.
- **Do NOT copy the `sql/` folder or any `.sql.gz`.** They contain customer
  data.
- Review the scripts for secrets, then [CONFIRM] before committing.

### 6.8 Remove the old server

1. Terminate EC2 `erp_dev_server` (`i-0a81218ab7bf148c4`, Mumbai). Disable
   termination protection first if it is on.
2. **Release the Elastic IP `13.127.180.138`.** An unattached Elastic IP keeps
   billing.
3. Delete the security group `dev_finance_SG` and the Mumbai key pair
   `key_erp_dev_server`, if nothing else uses them.

Terminating the server also removes the old PII dump and stale env files that
live on it.

### 6.9 Delete the old Neon projects

- Delete the Ohio projects `sriadithya-finance-uat` and
  `sriadithya-finance-dev`, but only after the restore test in 6.5 has passed.
- **Never touch `ak-portfolio`.**

### 6.10 Cloudflare

- Delete the old tunnel `2ffbb777-cedb-4372-99bf-0d412079905c` (Zero Trust →
  Networks → Tunnels).
- Delete any leftover `sriadithya-*` records in the `mrprawns.monster` zone.

### 6.11 Vercel

Delete the projects `sriadithyafinance` and `finance-erp-xzjz`, if Phase 4
hasn't already.

### 6.12 Code cleanup PR

1. Change the `CORS_ORIGIN_REGEX` default to none, which drops the vercel.app
   regex.
2. Delete `frontend/vercel.json`.
3. Remove `MIRROR_BRANCHES` and `uat` mirroring from `release.sh`, and delete
   the `uat` branch [CONFIRM].
4. Rewrite the "Deploy / environment" section of the repo's `CLAUDE.md` for
   the new setup:
   - the Singapore server and containers
   - the tunnel and the new hostnames
   - Neon Singapore with direct endpoints
   - Cloudflare Pages
   - the release, backup and new-franchise commands

### 6.13 IAM

Detach `AmazonRDSFullAccess` from `ERP_Server_Role`. Scoping S3 down is a later
decision for the owner.

## Done when

- [ ] Daily backups run, and a restore test has passed
- [ ] The env files are backed up
- [ ] The old server, Elastic IP, Ohio Neon projects, old tunnel and Vercel
      projects are gone
- [ ] `CLAUDE.md` describes the new setup
- [ ] `STATUS.md` final update
