"""
Loan closure service.

Handles the admin-triggered transition out of ACTIVE / AWAITING_CLOSURE /
BAD_DEBT_PROPOSED into a terminal state (CLOSED or BAD_DEBT), writing a
`loan_closures` row with full audit fields.
"""
import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.loan import Loan, LoanStatus
from app.models.loan_closure import ClosureType, LoanClosure
from app.schemas.loan_closure import LoanCloseRequest
from app.services.transaction import (
    get_loan_transaction_summary,
    record_settlement_payment,
)
from app.utils.audit import write_audit
from app.utils.time import today_in_tz


def _iso(d: Optional[date]) -> Optional[str]:
    return d.isoformat() if d else None


# Loan statuses from which closure is allowed.
_CLOSEABLE_STATUSES = {
    LoanStatus.ACTIVE,
    LoanStatus.AWAITING_CLOSURE,
    LoanStatus.BAD_DEBT_PROPOSED,
}


def close_loan(
    db: Session,
    loan: Loan,
    data: LoanCloseRequest,
    closed_by: uuid.UUID,
    *,
    request: Optional[Request] = None,
) -> LoanClosure:
    """
    Finalise a loan. Caller must hold a `with_for_update` lock on the loan.

    Rules:
      - Loan must be in one of: ACTIVE, AWAITING_CLOSURE, BAD_DEBT_PROPOSED.
      - NORMAL_TENURE / EARLY_FORECLOSURE require outstanding == 0.
      - NEGOTIATED_SETTLEMENT may have outstanding > 0; amount_written_off
        must equal outstanding - final_settlement_amount. The settlement
        amount is recorded as a payment dated closure_date.
      - WRITE_OFF: amount_written_off must equal current outstanding; goes
        to BAD_DEBT terminal state.
      - At most one active (non-superseded, non-deleted) closure per loan
        (DB enforces via partial unique index uq_loan_closures_loan_active).
    """
    if loan.status not in _CLOSEABLE_STATUSES:
        raise ValueError(
            f"Loan cannot be closed from status {loan.status.value}"
        )

    # Explicit pre-check: surface a clean domain error rather than letting
    # the partial unique index `uq_loan_closures_loan_active` blow up as
    # a 500 from IntegrityError.
    existing = get_active_closure_for_loan(db, loan.id)
    if existing is not None:
        raise ValueError(
            f"An active closure already exists for this loan "
            f"(closure id={existing.id})"
        )

    summary = get_loan_transaction_summary(db, loan)
    outstanding: Decimal = summary["outstanding"]

    # The closure date is also the cash-book date of any money that moves here.
    today = today_in_tz(settings.REPORTS_TIMEZONE)
    closed_on = data.closure_date or today
    if closed_on > today:
        raise ValueError("Closure date cannot be in the future")

    # Validate per closure_type.
    if data.closure_type in (ClosureType.NORMAL_TENURE, ClosureType.EARLY_FORECLOSURE):
        if outstanding > Decimal("0.00"):
            raise ValueError(
                f"Cannot close as {data.closure_type.value} — outstanding balance "
                f"is {outstanding}. Use NEGOTIATED_SETTLEMENT or WRITE_OFF, "
                "or collect the balance first."
            )
        if data.amount_written_off and data.amount_written_off > 0:
            raise ValueError(
                "amount_written_off must be 0 for "
                f"{data.closure_type.value} closures"
            )
        new_status = LoanStatus.CLOSED

    elif data.closure_type == ClosureType.NEGOTIATED_SETTLEMENT:
        expected_writeoff = (outstanding - data.final_settlement_amount).quantize(Decimal("0.01"))
        if expected_writeoff < 0:
            raise ValueError(
                "final_settlement_amount exceeds outstanding balance "
                f"({data.final_settlement_amount} > {outstanding})"
            )
        if data.amount_written_off != expected_writeoff:
            raise ValueError(
                f"amount_written_off ({data.amount_written_off}) must equal "
                f"outstanding ({outstanding}) - final_settlement_amount "
                f"({data.final_settlement_amount}) = {expected_writeoff}"
            )
        if data.final_settlement_amount > 0:
            record_settlement_payment(
                db,
                loan,
                amount=data.final_settlement_amount,
                payment_mode=data.payment_mode,
                paid_on=closed_on,
                received_by=closed_by,
                request=request,
            )
        new_status = LoanStatus.CLOSED

    elif data.closure_type == ClosureType.WRITE_OFF:
        if data.amount_written_off != outstanding:
            raise ValueError(
                f"amount_written_off ({data.amount_written_off}) must equal "
                f"outstanding ({outstanding}) for WRITE_OFF closures"
            )
        if data.final_settlement_amount > 0:
            raise ValueError(
                "final_settlement_amount must be 0 for WRITE_OFF closures"
            )
        new_status = LoanStatus.BAD_DEBT
    else:
        raise ValueError(f"Unknown closure_type: {data.closure_type}")

    closure = LoanClosure(
        loan_id=loan.id,
        closure_type=data.closure_type,
        closing_charges=(
            Decimal("0.00") if data.charge_waived else data.closing_charges
        ),
        charge_waived=data.charge_waived,
        waiver_reason=data.waiver_reason,
        payment_mode=data.payment_mode if data.receives_money else None,
        final_settlement_amount=data.final_settlement_amount,
        outstanding_at_closure=outstanding,
        amount_written_off=data.amount_written_off,
        refund_due_to_customer=data.refund_due_to_customer,
        refund_paid_on=closed_on if data.refund_paid else None,
        closure_date=closed_on,
        noc_issued=data.noc_issued,
        noc_reference=data.noc_reference,
        closure_remarks=data.closure_remarks,
        supporting_document_id=data.supporting_document_id,
        closed_by_id=closed_by,
        created_by_id=closed_by,
    )
    db.add(closure)

    before_status = loan.status.value
    loan.status = new_status
    loan.updated_by_id = closed_by

    db.flush()  # FK-safe; route owns the commit

    # LC1: closure is the single most consequential admin action —
    # write-offs, NOCs, refunds. The audit row lives in the same
    # transaction as the closure + loan-status flip thanks to the route
    # committing once below this call.
    write_audit(
        db,
        action_type="LOAN_CLOSE",
        target_table="loans",
        record_id=loan.id,
        user_id=closed_by,
        old_data={"loan_status": before_status},
        new_data={
            "closure_id": str(closure.id),
            "loan_status": loan.status.value,
            "closure_type": closure.closure_type.value,
            "outstanding_at_closure": str(closure.outstanding_at_closure),
            "final_settlement_amount": str(closure.final_settlement_amount),
            "amount_written_off": str(closure.amount_written_off),
            "closing_charges": str(closure.closing_charges),
            "charge_waived": closure.charge_waived,
            "refund_due_to_customer": str(closure.refund_due_to_customer),
            "refund_paid_on": _iso(closure.refund_paid_on),
            "noc_issued": closure.noc_issued,
            "closure_date": closure.closure_date.isoformat(),
        },
        request=request,
    )
    return closure


def set_refund_paid(
    db: Session,
    loan: Loan,
    paid_on: Optional[date],
    user_id: uuid.UUID,
    request: Optional[Request] = None,
) -> LoanClosure:
    """
    Record the day a closed loan's refund was handed to the customer, which is
    what takes it out of the cash book. None undoes that. Caller holds the loan
    lock and commits.
    """
    closure = get_active_closure_for_loan(db, loan.id)
    if closure is None or closure.refund_due_to_customer <= 0:
        raise ValueError("This loan has no refund due to the customer")
    if paid_on is not None:
        if paid_on > today_in_tz(settings.REPORTS_TIMEZONE):
            raise ValueError("Refund date cannot be in the future")
        if paid_on < closure.closure_date:
            raise ValueError("Refund date cannot be before the closure date")

    before = closure.refund_paid_on
    closure.refund_paid_on = paid_on
    closure.updated_by_id = user_id
    write_audit(
        db,
        action_type="LOAN_REFUND_UPDATE",
        target_table="loan_closures",
        record_id=closure.id,
        user_id=user_id,
        old_data={"refund_paid_on": _iso(before)},
        new_data={
            "refund_paid_on": _iso(paid_on),
            "refund_due_to_customer": str(closure.refund_due_to_customer),
        },
        request=request,
    )
    return closure


def get_active_closure_for_loan(
    db: Session, loan_id: uuid.UUID
) -> Optional[LoanClosure]:
    """The currently-active (non-superseded, non-deleted) closure row, if any."""
    return (
        db.query(LoanClosure)
        .filter(
            LoanClosure.loan_id == loan_id,
            LoanClosure.is_deleted.is_(False),
            LoanClosure.superseded_by_id.is_(None),
        )
        .first()
    )
