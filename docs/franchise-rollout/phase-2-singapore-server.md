# Phase 2: Build the Singapore server and move dev onto it

**Goal:** a new Docker server in Singapore, with dev fully served from it as
a rehearsal for Phase 3. Nothing changes for staff.

**Prerequisites:**

- Phase 0: domain bought, test project deleted, safety dump taken
- Phase 1b

**The owner provides:** AWS console access, the 3 SSH source IPs (copy them
from the old security group `dev_finance_SG`), Cloudflare access and GitHub
repo admin (for the deploy key).

**Release freeze:** from this phase until Phase 3 is done, avoid prod
releases. If one is unavoidable, release it with the old server's
`release-uat.sh`; Phase 3, step 3.2 then fast-forwards `production`.

## Steps

### 2.1 [USER] Launch the server

In EC2, **region Asia Pacific (Singapore) ap-southeast-1**:

| Setting | Value |
|---|---|
| Name | `finerp-app-server` |
| AMI | Ubuntu Server 24.04 LTS, **arm64** |
| Instance type | t4g.medium |
| Key pair | new `finerp-singapore` (key pairs are per region), or import the owner's existing public key |
| Network | default VPC, public subnet, **auto-assign public IPv4: enable**. It needs outbound internet. No Elastic IP: nothing connects in, because the tunnel brings traffic. |
| Security group | new `finerp-app-sg`. Inbound: SSH 22 from the owner's 3 IPs only. Outbound: all. |
| Storage | 30 GB gp3 |
| IAM instance profile | `ERP_Server_Role` (IAM is global) |
| Metadata | IMDSv2 required, **response hop limit 2**. Containers need the extra hop; with 1, S3 fails inside Docker. |
| Termination protection | on |

**Session Manager** (EC2 → Connect) works as a fallback to SSH: the role
includes AmazonSSMManagedInstanceCore.

### 2.2 Base setup (on the new server)

- `sudo apt update && sudo apt -y upgrade`. Leave the timezone as UTC.
- Create a 4 GB swap file, like the old server has.
- Install:
  - `git`, `curl`, `jq`, and `flock` (in `util-linux`, normally preinstalled;
    `release.sh` needs it)
  - `docker.io` and `docker-compose-v2` (Ubuntu packages). Check that
    `docker compose version` works.
  - AWS CLI v2 (official installer or snap)
  - `postgresql-client-18` from the PGDG apt repo. Prod Neon runs Postgres
    **18.6**, and the Phase 0 dump was made with `pg_dump` 18.4.
  - `cloudflared` from Cloudflare's apt repo (pkg.cloudflare.com). Install the
    apt package only.
- `sudo usermod -aG docker ubuntu`, then log in again.

**Verify the role, including from inside a container** (this proves the hop
limit):

```bash
aws sts get-caller-identity                       # shows ERP_Server_Role
aws s3 ls s3://finance-erp-docs-dev | head -3
docker run --rm amazon/aws-cli s3 ls s3://finance-erp-docs-dev | head -3
```

### 2.3 Layout, repo and the production branch

```bash
sudo mkdir -p /srv/finerp/{env,state,backups} && sudo chown -R ubuntu: /srv/finerp && chmod 700 /srv/finerp/env
ssh-keygen -t ed25519 -f ~/.ssh/finerp_deploy -N '' -C finerp-app-server
```

- **[USER]** Add `~/.ssh/finerp_deploy.pub` in GitHub → repo Settings → Deploy
  keys, with **write access**. Releases push `production`.
- Add an `~/.ssh/config` entry so `github.com` uses that key.
- Clone the repo:
  `git clone git@github.com:AnilKumar3494/finance-erp.git /srv/finerp/repo`
- **[CONFIRM]** Create `production` from `uat`:

  ```bash
  git -C /srv/finerp/repo push origin origin/uat:refs/heads/production
  ```

  Vercel keeps building `uat` until it is retired. Until then `release.sh`
  mirrors every push to `uat`.

### 2.4 [USER] Create the Neon projects

- Create **`finerp-dev`** and **`finerp-main`** in **AWS Asia Pacific
  (Singapore)**.
- Use **Postgres 18**, the same major as the Ohio projects (prod is 18.6).
- Use the **direct** connection host, the one without `-pooler`. The nightly
  job's session advisory locks break behind the pooler.
- The owner enters connection details only on the server, never in chat.

### 2.5 Dev env file

Create `/srv/finerp/env/dev.env` from `ops/env/app.env.example` (chmod 600):

| Variable | Value |
|---|---|
| `DB_*` | Singapore `finerp-dev` (direct host) |
| `SECRET_KEY`, `S3_BUCKET_NAME` | **copied by the owner** from the old server's `~/finance-erp/backend/.env`. The bucket is `finance-erp-docs-dev`. |
| `AWS_REGION` | `ap-south-1` |
| `CORS_ORIGINS` | `https://dev.sriadithyafinance.loan`, plus `http://localhost:5173` if the owner wants local frontend work against it. The default regex still covers `finance-erp-xzjz.vercel.app`. |
| `TRUST_FORWARDED_FOR` | `true` |
| `TRUSTED_PROXY_HOPS` | `1` |
| `ORG_DISPLAY_NAME`, `ORG_SHORT_NAME` | defaults |

Also create `/srv/finerp/env/dev.deploy` with `SLUG=dev`, `PORT=8100` and
`CHANNEL=develop`.

### 2.6 Build the image only. Do NOT run a real release yet.

**Important:** don't run `ops/release.sh develop` (without `--dry-run`)
before step 2.7. It runs migrations, and `migrate.py apply` on an empty
database loads `backend/migrations/baseline.sql`. The database would then no
longer be empty, and the restore in 2.7 would collide with it.

```bash
cd /srv/finerp/repo && git checkout develop && git pull --ff-only
ops/release.sh develop --dry-run          # check the plan only
sha=$(git rev-parse --short HEAD)
git archive "$sha":backend | docker build -t finerp-api:"$sha" -t finerp-api:develop -
```

`release.sh` builds the same way, from `git archive <sha>:backend`.

### 2.7 [USER][CONFIRM] Copy dev data from Ohio to Singapore

Each server uses only its own env file; the data moves as a dump file.

1. **On the old server** (Mumbai), dump Ohio dev:

   ```bash
   cd ~/finance-erp && (set -a; . backend/.env; set +a; \
     PGPASSWORD="$DB_PASSWORD" pg_dump -h "$DB_HOST" -p "${DB_PORT:-5432}" -U "$DB_USER" -d "$DB_NAME" \
     -Fc --no-owner --no-privileges -f /tmp/dev-move.dump)
   ```

2. **From the owner's machine**, copy it across:

   ```bash
   scp -3 ubuntu@<old>:/tmp/dev-move.dump ubuntu@<new>:/srv/finerp/backups/
   ```

3. **On the new server**, restore into the empty `finerp-dev`:

   ```bash
   (set -a; . /srv/finerp/env/dev.env; set +a; \
     PGPASSWORD="$DB_PASSWORD" pg_restore -h "$DB_HOST" -p "${DB_PORT:-5432}" -U "$DB_USER" -d "$DB_NAME" \
     --no-owner --no-privileges /srv/finerp/backups/dev-move.dump)
   ```

**Notes:**

- `pg_dump`'s major version must be at least Neon's. Upgrade the old server's
  client from PGDG if needed.
- Some ownership or extension warnings during restore are normal. Read them,
  then rely on the counts below.

**Verify:** exact row counts for every table match between source and
destination. Run this on each side with that side's env, then `diff` the two
files:

```bash
psql ... -Atc "select table_name from information_schema.tables where table_schema='public' and table_type='BASE TABLE' order by 1" \
  | while read t; do echo "$t $(psql ... -Atc "select count(*) from \"$t\"")"; done > counts.txt
```

Then:

```bash
docker run --rm --env-file /srv/finerp/env/dev.env finerp-api:develop python migrate.py status   # 0 pending
```

Delete the dump on both servers afterwards.

**Read-only schema check: `baseline.sql` against the real schema.** Do this
before Phase 5 relies on the baseline. The local DB had 3 tables that no
migration creates (`notification_logs`, `whatsapp_reminder_log`,
`whatsapp_settings`), and they were left out of `baseline.sql`. Prod has 18
tables against 16 app tables, so it probably has them too.

1. Run `pg_dump --schema-only` against the restored `finerp-dev`.
2. Compare it with the schema a fresh scratch DB gets from `baseline.sql`.
3. Record the differences in `STATUS.md`.

Don't fix anything in this phase; report it.

### 2.8 Start dev, then run the first real release

```bash
docker compose -p finerp-dev -f ops/compose.yaml --env-file /srv/finerp/env/dev.deploy up -d
curl -s localhost:8100/readyz   # db, s3 and migrations all ok
```

- If `s3` fails, recheck the hop limit and the role.
- `/readyz` reports its checks under `error.message.checks`, not
  `detail.checks`. The new `ops/lib/common.sh` reads both.

Now run `ops/release.sh develop` for real, to prove the release path. There
are no migrations pending, so it only rebuilds and recreates dev.

This first release has **no previous image to roll back to**; from the second
release on, `/srv/finerp/state/dev.previous` exists. Releases need the
`.deploy` file and `flock`.

### 2.9 Tunnel

1. **[USER]** `cloudflared tunnel login`: authorise in the browser and pick
   the `sriadithyafinance.loan` zone.
2. `cloudflared tunnel create finerp-singapore`. Record the tunnel UUID in
   `STATUS.md`, but never the credentials JSON.
3. Write `/etc/cloudflared/config.yml` from `ops/cloudflared/config.example.yml`:
   - `dev-api.sriadithyafinance.loan` → `http://localhost:8100`
   - `sriadithya-dev.mrprawns.monster` → `http://localhost:8100`
   - catch-all 404 last
4. `sudo cloudflared service install`, then check that `cloudflared.service`
   is enabled and running.
5. **[CONFIRM] DNS:**
   - `cloudflared tunnel route dns finerp-singapore dev-api.sriadithyafinance.loan`
   - In the dashboard, check the record: a CNAME to
     `<uuid>.cfargotunnel.com`, proxied, in the `sriadithyafinance.loan` zone.
   - **Legacy dev hostname:** in the `mrprawns.monster` zone's DNS page, edit
     the `sriadithya-dev` CNAME by hand from `2ffbb777-...cfargotunnel.com` to
     `<new-uuid>.cfargotunnel.com`. Don't use `route dns` across zones.

### 2.10 Verify end to end

- `https://dev-api.sriadithyafinance.loan/readyz` and
  `https://sriadithya-dev.mrprawns.monster/readyz` both return ok, and the
  requests appear in `docker logs finerp-api-dev`.
- On https://finance-erp-xzjz.vercel.app: log in, open a finance, upload a
  document and print a receipt. Dev is a throwaway environment, so writes are
  fine.
- **Client IP:** do an audited action in dev, then check that the newest
  `audit_logs.ip_address` is the owner's public IP, not 172.x or 127.0.0.1.
- **Measure** and record in `STATUS.md`:
  - the database round trip from the container (expect about 1-3 ms)
  - the next nightly job's duration, from
    `docker logs finerp-api-dev 2>&1 | grep 'nightly job summary'` and its
    start time

### 2.11 [USER][CONFIRM] Stop the old dev backend

Stop it so only one dev runs:

```bash
sudo systemctl stop finerp-backend && sudo systemctl disable finerp-backend
```

Run this on the old server. Leave its files in place for rollback.

## Rollback

1. Point the `sriadithya-dev` CNAME back to `2ffbb777-cedb-4372-99bf-0d412079905c.cfargotunnel.com`.
2. On the old server, run `sudo systemctl enable --now finerp-backend`.

## Done when

- [ ] Dev has been served from Singapore for at least 1 day without errors
- [ ] Measurements recorded
- [ ] Tunnel UUID and Neon project details (names, region, Postgres version)
      recorded in `STATUS.md`
- [ ] Old dev backend stopped
