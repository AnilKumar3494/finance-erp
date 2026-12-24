-- =============================================================
-- Migration 028: transactions — TA is the employee's unless said otherwise
-- Date: 2026-12-24
-- =============================================================
-- HOW TO RUN:
--   python migrate.py apply        # preferred — records in schema_migrations
--   python migrate.py status       # list applied vs. pending
--
-- 027 counted Travelling Allowance as business money by default. The owner
-- wants the opposite: TA counts in the books only when someone marks it as
-- business money. So the default flips, and TA recorded before anyone could
-- choose (i.e. before 027 was applied) is no longer counted.

ALTER TABLE transactions
    ALTER COLUMN ta_kept_by_collector SET DEFAULT TRUE;

UPDATE transactions
   SET ta_kept_by_collector = TRUE
 WHERE ta_amount > 0
   AND NOT ta_kept_by_collector
   AND created_at < (SELECT applied_at FROM schema_migrations WHERE version = '027');
