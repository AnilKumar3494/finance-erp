# Phase 0: Prep (owner, about 1 hour)

**Goal:** tidy the old server, buy the domain, take a safety copy of prod and
delete the stale Neon project.

**Prerequisites:** none. This phase can run at the same time as Phase 1.

**Who:** the owner. An agent can guide and explain, but most steps are
[USER].

## Steps

### 0.1 [USER] Stop the leftovers on the old server

SSH into the old server (`ubuntu@ip-172-31-19-229`, Mumbai):

```bash
tr '\0' ' ' < /proc/430012/cmdline; echo   # which env file the :8010 backend loaded
ps -o pid,lstart,cmd -p 430012,432792      # confirm both are still the same processes
kill 430012                                # leftover test backend on 127.0.0.1:8010
kill 432792                                # leftover vite dev server on :5173
sudo systemctl stop cloudflared-finerp && sudo systemctl mask cloudflared-finerp
```

- `mask` stops `finerp-backend.service` (dev) from starting the extra tunnel
  again through its `Wants=`.
- Record in `STATUS.md` which env file the 8010 command line named.
  - If it was `.env.uat`, that backend ran a second nightly job against prod
    with a different lock key. Add an open issue: a later agent should look
    for duplicate nightly effects, such as duplicate CAP_CROSSED_ADVISORY
    audit rows.
  - If it was `.env.neon-test`, it only touched the stale test project.

**Verify:** `sudo ss -tlnp` lists only sshd, uvicorn on :8000 and :8001, and
cloudflared. VS Code server ports may also appear if the owner is connected.

### 0.2 [USER] Buy the domain

- Buy `sriadithyafinance.loan` on Cloudflare Registrar, in the same Cloudflare
  account that holds `mrprawns.monster`.
- Keep **auto-renew on**. If the domain lapses, the app's address stops
  working.

**Verify:** the zone shows as Active under Websites in the Cloudflare
dashboard.

### 0.3 [USER][CONFIRM] Take a safety dump of prod

**Run on the old server.** It sources prod's own env file, so no secrets are
typed:

```bash
pg_dump --version   # must be >= the Neon server major version (see next line)
cd ~/finance-erp-uat && (set -a; . ./.env.uat; set +a; \
  PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -p "${DB_PORT:-5432}" -U "$DB_USER" -d "$DB_NAME" -Atc 'show server_version')
cd ~/finance-erp-uat && (set -a; . ./.env.uat; set +a; \
  PGPASSWORD="$DB_PASSWORD" pg_dump -h "$DB_HOST" -p "${DB_PORT:-5432}" -U "$DB_USER" -d "$DB_NAME" \
  -Fc --no-owner --no-privileges -f ~/prod-safety-$(date +%F).dump)
pg_restore --list ~/prod-safety-*.dump | grep -c 'TABLE DATA'   # should be well above 0
```

If `pg_dump` is older than the server, install the matching client from the
PGDG apt repo first.

**Copy it off the server** from the owner's machine, then delete the
server copy:

```bash
scp ubuntu@<old-server>:~/prod-safety-*.dump ~/secure-backups/
ssh ubuntu@<old-server> 'rm ~/prod-safety-*.dump'
```

The dump contains customer KYC data. Keep it private and never commit it.

### 0.4 [USER][CONFIRM] Delete the stale Neon project

- Delete `sriadithya-finance-test`.
- Do this only after step 0.1, because the 8010 backend may have been using
  it.
- **Never touch `ak-portfolio`.**

### 0.5 You don't need to rotate the Neon passwords

The old passwords were exposed in an earlier chat, but no rotation is needed.
The new Singapore projects come with fresh credentials, and the Ohio projects
are deleted in Phase 6.

## Done when

- [ ] Leftover processes stopped, the extra tunnel masked, and the 8010 env file recorded
- [ ] Domain bought, with auto-renew on
- [ ] Safety dump taken, stored off the server, and its date and location
      (not its contents) recorded in `STATUS.md`
- [ ] `sriadithya-finance-test` deleted
- [ ] `STATUS.md` updated
