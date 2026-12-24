-- =============================================================
-- Migration 027: transactions — ta_kept_by_collector
-- Date: 2026-12-24
-- =============================================================
-- HOW TO RUN:
--   python migrate.py apply        # preferred — records in schema_migrations
--   python migrate.py status       # list applied vs. pending
--
-- Travelling Allowance (ta_amount, migration 021) is either handed to the
-- business or kept by the employee who collected it. Whoever records the
-- payment now says which:
--
--   FALSE  business money: cash received and income in the reports.
--   TRUE   kept by the collector: shown for information, in no total.
--
-- Rows from before this migration are FALSE: the P&L already counted their TA
-- as income.

ALTER TABLE transactions
    ADD COLUMN IF NOT EXISTS ta_kept_by_collector BOOLEAN NOT NULL DEFAULT FALSE;
