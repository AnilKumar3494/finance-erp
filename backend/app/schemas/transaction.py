import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, model_validator

from app.models.transaction import (
    PaymentMethod,
    PunctualityStatus,
    TransactionStatus,
    TransactionType,
)


# --------------------------------------------------
# FIELDS (shape only — shared by input and response)
# --------------------------------------------------
# No range rules here: TransactionResponse serialises stored rows, and legacy
# imports can predate the input rules. A rule here would 500 the transaction
# and every list page holding it. Input rules live on TransactionBase.
class TransactionFields(BaseModel):
    loan_id: uuid.UUID
    amount: Decimal
    payment_mode: PaymentMethod
    ta_amount: Decimal = Field(
        Decimal("0"),
        description="Travelling Allowance collected with this EMI (separate income; not part of the EMI amount or loan balance).",
    )
    ta_kept_by_collector: bool = False
    notes: Optional[str] = None


# --------------------------------------------------
# BASE (input rules)
# --------------------------------------------------
class TransactionBase(TransactionFields):
    amount: Decimal = Field(
        ...,
        gt=0,
        max_digits=15,
        decimal_places=2,
        description="Payment amount must be positive",
    )
    ta_amount: Decimal = Field(
        Decimal("0"),
        ge=0,
        max_digits=15,
        decimal_places=2,
        description="Travelling Allowance collected with this EMI (separate income; not part of the EMI amount or loan balance).",
    )
    notes: Optional[str] = Field(None, max_length=1000)


# --------------------------------------------------
# CREATE
# --------------------------------------------------
class TransactionCreate(TransactionBase):
    collected_by_id: Optional[uuid.UUID] = Field(
        None, description="Defaults to current user if not provided"
    )
    idempotency_key: Optional[str] = Field(
        None,
        max_length=64,
        description="Client-generated key to prevent duplicate submissions",
    )

    # When the customer actually paid. Used to allocate the payment to the
    # correct due-cycle and (later) compute days_late. Defaults to today.
    effective_payment_date: Optional[date] = Field(
        None,
        description="Actual payment date; defaults to today. Drives cycle allocation.",
    )

    # Required: every payment must be allocated to a cycle. The FE seeds this
    # with the worst-unpaid cycle (or the next UPCOMING one) so the dropdown
    # is always pre-selected — admin just confirms or changes the pick. The
    # earlier "leave it blank and the system picks" path was a UX trap: it
    # let admins silently produce NULL-cycle SUCCESS transactions that
    # bypassed the cycle ledger entirely. See PR / commit history.
    due_cycle_id: uuid.UUID = Field(
        ...,
        description="Cycle to allocate this payment to. Required.",
    )

    ta_kept_by_collector: Optional[bool] = Field(
        None,
        description="Required with a TA: true when the collector keeps it, false when it is business money.",
    )

    @model_validator(mode="after")
    def _ta_needs_an_owner(self) -> "TransactionCreate":
        if self.ta_amount > 0 and self.ta_kept_by_collector is None:
            raise ValueError(
                "Say whether the TA is business money or kept by the employee"
            )
        return self


# --------------------------------------------------
# UPDATE
# --------------------------------------------------
# All fields optional — the service applies only what's actually present in
# the payload (model_dump(exclude_unset=True)). Status changes still go
# through /confirm or /fail. Editing a SUCCESS transaction is gated to admins
# at the route level; PENDING/FAILED edits are open to any user in scope of
# the loan so a misclick on the field can be corrected without admin help.
class TransactionUpdate(BaseModel):
    notes: Optional[str] = Field(None, max_length=1000)
    due_cycle_id: Optional[uuid.UUID] = Field(
        None,
        description="Reallocate this payment to a different cycle on the same loan.",
    )
    amount: Optional[Decimal] = Field(
        None,
        gt=0,
        max_digits=15,
        decimal_places=2,
        description="Correct the recorded amount.",
    )
    ta_amount: Optional[Decimal] = Field(
        None,
        ge=0,
        max_digits=15,
        decimal_places=2,
        description="Correct the Travelling Allowance collected with this payment.",
    )
    ta_kept_by_collector: Optional[bool] = Field(
        None,
        description="Correct who the TA belongs to. Required when adding a TA to a payment that had none.",
    )
    effective_payment_date: Optional[date] = Field(
        None,
        description="Correct the date the customer actually paid.",
    )
    payment_mode: Optional[PaymentMethod] = Field(
        None,
        description="Correct the payment mode (CASH / GPAY / etc.).",
    )


# --------------------------------------------------
# RESPONSE
# --------------------------------------------------
class TransactionResponse(TransactionFields):
    id: uuid.UUID
    status: TransactionStatus
    transaction_type: TransactionType
    collected_by_id: Optional[uuid.UUID]
    is_deleted: bool
    created_by_id: Optional[uuid.UUID]
    updated_by_id: Optional[uuid.UUID]
    idempotency_key: Optional[str] = None

    # Lifecycle fields (NEW)
    effective_payment_date: date
    punctuality_status: PunctualityStatus
    due_cycle_id: Optional[uuid.UUID] = None

    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# --------------------------------------------------
# LIST RESPONSE
# --------------------------------------------------
class TransactionListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_collected: Decimal
    results: list[TransactionResponse]


# --------------------------------------------------
# LOAN SUMMARY (Outstanding balance)
# --------------------------------------------------
class LoanTransactionSummary(BaseModel):
    loan_id: uuid.UUID
    principal: Decimal
    total_payable: Decimal
    total_paid: Decimal
    total_pending: Decimal
    outstanding: Decimal
    transaction_count: int


# --------------------------------------------------
# PENDING CONFIRMATIONS WORKLIST
# Cross-loan list of PENDING transactions awaiting an admin's confirm/fail,
# joined to loan + customer (+ the allocated cycle) so the Collections &
# Actions surface can show who/what without a per-row lookup.
# --------------------------------------------------
class PendingConfirmationItem(BaseModel):
    id: uuid.UUID  # transaction id
    loan_id: uuid.UUID
    loan_number: str
    hp_number: Optional[str] = None

    customer_id: uuid.UUID
    customer_name: str
    customer_mobile: str

    amount: Decimal
    payment_mode: PaymentMethod
    effective_payment_date: date
    collected_by_id: Optional[uuid.UUID] = None
    created_at: datetime

    # Allocated cycle (left-joined; legacy rows may be unallocated)
    due_cycle_id: Optional[uuid.UUID] = None
    cycle_number: Optional[int] = None
    cycle_due_date: Optional[date] = None


class PendingConfirmationListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pending_amount: Decimal
    results: list[PendingConfirmationItem]
