# Phase 3: Move main (live data) to Singapore

**Goal:** live data and the live backend run on the Singapore server after a
pause of about 15 minutes. Staff keep using
https://sriadithyafinance.vercel.app unchanged.

**Prerequisites:**

- Phase 2 done and stable for at least 1 day
- Phase 1b done, so old prod and the new server run the same code
- The Phase 0 safety dump exists

**Every step here touches production.** Ask the owner before each
[CONFIRM].

## Preparation (the day before)

### 3.1 Main env file

Create `/srv/finerp/env/main.env` (chmod 600):

| Variable | Value |
|---|---|
| `DB_*` | Singapore `finerp-main` (direct host), still empty |
| `SECRET_KEY` | **identical to old prod's** (`~/finance-erp-uat/.env.uat`), so nobody is logged out. The owner copies it; never in chat. |
| `S3_BUCKET_NAME` | `finance-erp-docs-uat` |
| `AWS_REGION` | `ap-south-1` |
| `NIGHTLY_JOB_HOUR` | `3` (copy `NIGHTLY_JOB_LOCK_KEY` from `.env.uat` too) |
| `CORS_ORIGINS` | `https://app.sriadithyafinance.loan`. The default regex still covers `sriadithyafinance.vercel.app`. |
| `TRUST_FORWARDED_FOR` | `true` |
| `TRUSTED_PROXY_HOPS` | `1` |

Also create `/srv/finerp/env/main.deploy` with `SLUG=main`, `PORT=8101` and
`CHANNEL=production`.

### 3.2 Image

Build `finerp-api:production` from `origin/production` with
`ops/release.sh production --dry-run` first.

Check that `git rev-parse origin/production` equals the old server's
`git -C ~/finance-erp-uat rev-parse HEAD`. Phase 1b made them identical.

If they differ, a prod release went out through the old server after Phase 2.
Fast-forward `production` to `origin/uat` (**[CONFIRM]** the push) and rebuild
the image.

### 3.3 Tunnel

- Add two ingress rules to `/etc/cloudflared/config.yml`, above the catch-all:
  - `api.sriadithyafinance.loan` → `http://localhost:8101`
  - `sriadithya-uat.mrprawns.monster` → `http://localhost:8101`
- Restart cloudflared.
- **[CONFIRM]** Create the CNAME for `api.sriadithyafinance.loan`. It returns
  an error until main runs, which is harmless because nobody uses it yet.
- Don't touch the `mrprawns` uat record yet.

### 3.4 Pick the window

- Outside business hours IST.
- **Not between 02:45 and 04:30 IST**, when the old nightly job runs (03:00,
  about 70 minutes).
- **[USER]** The owner tells staff about a 15-minute pause.

## Cutover (about 30 minutes)

### 3.5 [USER][CONFIRM] Stop old prod

On the old server:

```bash
sudo systemctl stop finerp-backend-uat
```

https://sriadithya-uat.mrprawns.monster/health must now fail. From here
until 3.10, prod is down.

### 3.6 Source row counts

Take exact counts for every table on the old server. Use the loop from
Phase 2, step 2.7, sourcing `~/finance-erp-uat/.env.uat`. Save the result to
`src-counts.txt`.

### 3.7 [USER][CONFIRM] Dump and restore

1. **Old server:**

   ```bash
   cd ~/finance-erp-uat && (set -a; . ./.env.uat; set +a; \
     PGPASSWORD="$DB_PASSWORD" pg_dump -h "$DB_HOST" -p "${DB_PORT:-5432}" -U "$DB_USER" -d "$DB_NAME" \
     -Fc --no-owner --no-privileges -f /tmp/main-move.dump)
   ```

2. **Owner's machine:**

   ```bash
   scp -3 ubuntu@<old>:/tmp/main-move.dump ubuntu@<new>:/srv/finerp/backups/
   ```

3. **New server:**

   ```bash
   (set -a; . /srv/finerp/env/main.env; set +a; \
     PGPASSWORD="$DB_PASSWORD" pg_restore -h "$DB_HOST" -p "${DB_PORT:-5432}" -U "$DB_USER" -d "$DB_NAME" \
     --no-owner --no-privileges /srv/finerp/backups/main-move.dump)
   ```

### 3.8 Verify the data

- Take destination counts with the same loop and `diff` them against
  `src-counts.txt`. The diff **must be empty**.
- `docker run --rm --env-file /srv/finerp/env/main.env finerp-api:production python migrate.py status`
  shows nothing pending.

### 3.9 Start main

```bash
docker compose -p finerp-main -f ops/compose.yaml --env-file /srv/finerp/env/main.deploy up -d
curl -s localhost:8101/readyz   # all ok
```

### 3.10 [USER][CONFIRM] Switch the live hostname

In the `mrprawns.monster` zone, edit the `sriadithya-uat` CNAME from
`2ffbb777-...cfargotunnel.com` to `<new-uuid>.cfargotunnel.com`.

### 3.11 Verify, read-only

- https://sriadithya-uat.mrprawns.monster/readyz returns ok, and the requests
  appear in `docker logs finerp-api-main`.
- https://sriadithyafinance.vercel.app: an existing session still works,
  because the SECRET_KEY is the same.
- Open a finance, the collections list, a report and a document preview. The
  preview uses a presigned URL from the Mumbai bucket.
- **Don't create test data in prod.**
- **[USER]** Tell staff to resume. Watch `docker logs -f finerp-api-main`
  while the first real entries come in.

### 3.12 [USER][CONFIRM] Keep the old prod service stopped

On the old server:

```bash
sudo systemctl disable finerp-backend-uat
```

Delete nothing on the old server until Phase 6.

## After the cutover

- **From now on, release only with `/srv/finerp/repo/ops/release.sh production`.**
  **Never run the old server's `release-uat.sh` again.**
- **The next morning:** confirm exactly one nightly run (Singapore), and
  record its duration.
- **Keep the Ohio `sriadithya-finance-uat` untouched for at least 7 days.** It
  sleeps when idle and costs nothing.
- **Backups:** Neon is the only live copy. Setting up Phase 6, part A soon is
  strongly advised.

## Rollback

Rollback is only clean in the **first few hours**. After that, entries made in
Singapore would be lost.

1. `docker compose -p finerp-main ... down`
2. Point the `sriadithya-uat` CNAME back to
   `2ffbb777-cedb-4372-99bf-0d412079905c.cfargotunnel.com`.
3. On the old server, run `sudo systemctl enable --now finerp-backend-uat`.

If staff have already entered real data in Singapore, **dump `finerp-main`
first** and ask the owner how to reconcile before rolling back.

## Done when

- [ ] Staff have worked normally for at least 2 days on the new backend
- [ ] One nightly run per night, with its duration recorded
- [ ] Cutover time recorded in `STATUS.md`
