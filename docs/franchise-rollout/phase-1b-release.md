# Phase 1b: Release Phase 1 to the current (old) servers

**Goal:** run the Phase 1 code on today's dev and prod, so that the move to
Singapore later carries no code change. Change one thing at a time.

**Prerequisites:** Phase 1 merged into `develop`.

**Where:** the old server (`ubuntu@ip-172-31-19-229`, Mumbai). The owner runs
the commands; an agent guides and checks the results.

## Steps

### 1b.1 Check that no Python dependency changed

```bash
cd ~/finance-erp && git fetch -q origin && git diff HEAD..origin/develop -- backend/requirements.txt
```

The output must be empty. If it isn't, **stop**: the shared virtualenv would
need a manual `pip install`, which changes prod too. Ask the owner how to
proceed.

### 1b.2 [USER] Deploy dev

```bash
~/finance-erp/deploy.sh
```

This pulls `develop`, applies migration 025 and restarts
`finerp-backend.service`. Its health check rolls the code back if `/readyz`
fails.

### 1b.3 Verify dev

- https://sriadithya-dev.mrprawns.monster/migrations shows 025 as applied and
  nothing pending.
- `https://sriadithya-dev.mrprawns.monster/api/v1/settings/branding` returns the
  defaults.
- Check which branch the Vercel project `finance-erp-xzjz` builds; it is
  probably `develop`. Once it has rebuilt, check
  https://finance-erp-xzjz.vercel.app:
  - the login page shows the name
  - a SUPER_ADMIN sees Settings, saves a new name, and sees it in the sidebar
    and on a receipt PDF
  - an ADMIN does not see Settings
- Dev is a throwaway test environment, so writes there are fine.

### 1b.4 [USER][CONFIRM] Release prod

```bash
cd ~/finance-erp-uat
./ops/release-uat.sh --dry-run   # should list the Phase 1 commits and announce migration 025
./ops/release-uat.sh             # merge -> migrate -> restart -> health check -> push uat (Vercel builds)
```

The script rolls back by itself if the health check fails. The owner must
run it, because an agent may be blocked from restarting the prod service.

### 1b.5 Verify prod

- https://sriadithya-uat.mrprawns.monster/migrations shows 025 applied.
- https://sriadithyafinance.vercel.app:
  - once Vercel has rebuilt, the login page still says "Sri Adithya Finance"
    (the env default)
  - data loads, which shows CORS still works through the default regex
  - a receipt PDF shows the name
- **Don't change the name in prod** unless the owner asks.

## Rollback

- **Backend health check fails:** the script resets the code automatically.
  Migration 025 is additive and old code ignores the table, so the database
  needs no rollback.
- **Backend healthy but the frontend broken:** revert the Phase 1 PR(s) on
  `develop` (ask the owner first) and release again.

## Done when

- [ ] Old dev and old prod both run the Phase 1 code
- [ ] The only visible change is the Settings screen for SUPER_ADMIN
- [ ] `STATUS.md` updated
