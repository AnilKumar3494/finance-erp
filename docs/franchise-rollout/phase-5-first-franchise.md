# Phase 5: Bring up the first franchise

**Goal:** one franchise fully working: its own database, bucket, backend,
addresses and name, with the owner as SUPER_ADMIN.

**Prerequisites:** Phase 4 done.

**The owner provides:**

| Input | Example |
|---|---|
| Slug: permanent, lowercase, short | `vizag` |
| Display name | "Sri Adithya Finance – Vizag" |
| Short name | "Vizag" |
| Owner's SUPER_ADMIN username and email for this franchise | |

Staff accounts can be created later from the Team screen. The franchise
**starts empty**, with no data import.

## Steps

### 5.1 [USER] Create the Neon project

- Name it `finerp-<slug>`, in **AWS Asia Pacific (Singapore)**, on the same
  Postgres major as `finerp-main`.
- Have the **direct** connection details ready, the host without `-pooler`.

### 5.2 Run the script (on the new server)

```bash
cd /srv/finerp/repo
ops/new-franchise.sh <slug> "<Display Name>" "<Short Name>" --dry-run   # review the plan
ops/new-franchise.sh <slug> "<Display Name>" "<Short Name>"
```

- **[USER]** The owner types the Neon password and the SUPER_ADMIN password
  at the prompts.
- **[CONFIRM]** Ask before the tunnel step.
- The script:
  - writes `/srv/finerp/env/<slug>.env` and `<slug>.deploy`
  - creates the bucket `finerp-docs-<slug>` (Mumbai, SSE-S3, public access
    blocked)
  - runs the migrations
  - sets the name
  - creates the SUPER_ADMIN
  - adds `<slug>-api.sriadithyafinance.loan` to the tunnel
  - starts `finerp-api-<slug>` and health-checks it

### 5.3 [CONFIRM] DNS

Create the CNAME `<slug>-api.sriadithyafinance.loan` →
`<tunnel-uuid>.cfargotunnel.com`, proxied. The script prints this step. You
can use `cloudflared tunnel route dns finerp-singapore <slug>-api.sriadithyafinance.loan`,
then check the record in the dashboard.

### 5.4 [USER] Pages domain

In `finerp-app` → Custom domains, add `<slug>.sriadithyafinance.loan`.

### 5.5 Verify

1. `https://<slug>-api.sriadithyafinance.loan/readyz` returns ok.
2. `https://<slug>.sriadithyafinance.loan` shows the franchise name on the login
   page and in the browser tab.
3. Log in as the owner's SUPER_ADMIN, and confirm that Settings shows the
   franchise name.
4. Create a test customer and finance, and upload a document. Check that it
   lands in `finerp-docs-<slug>` with `aws s3 ls`. Print a receipt and check
   that it shows the franchise name.
5. **Isolation check:** the test customer does **not** appear in main, and
   main's data does not appear in the franchise.
6. Ask the owner whether to delete the test records or keep them.

### 5.6 Releases

`ops/release.sh production` now deploys this franchise together with main,
because its `.deploy` file says `CHANNEL=production`.

## Done when

- [ ] The franchise is usable at `<slug>.sriadithyafinance.loan`
- [ ] The owner has SUPER_ADMIN access
- [ ] `STATUS.md` records the slug, port, bucket and Neon project name (no secrets)
