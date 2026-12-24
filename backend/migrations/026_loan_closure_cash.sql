-- =============================================================
-- Migration 026: loan_closures — payment_mode + refund_paid_on
-- Date: 2026-12-23
-- =============================================================
-- HOW TO RUN:
--   python migrate.py apply        # preferred — records in schema_migrations
--   python migrate.py status       # list applied vs. pending
--
-- Closing charges and customer refunds were stored on the closure but never
-- reached the cash book. Reports now read them from here, which needs:
--
--   payment_mode    how the money received at closing came in (settlement
--                   and/or closing charges), for the day report's mode totals.
--                   NULL on older closures and when nothing was received.
--   refund_paid_on  the day the refund left the cash book. NULL = still owed.
--                   Replaces the free-text refund_status, which is kept for
--                   old rows but no longer written.

ALTER TABLE loan_closures
    ADD COLUMN IF NOT EXISTS payment_mode payment_method;

ALTER TABLE loan_closures
    ADD COLUMN IF NOT EXISTS refund_paid_on DATE
        CONSTRAINT loan_closures_refund_paid_check
        CHECK (refund_paid_on IS NULL OR refund_due_to_customer > 0);
