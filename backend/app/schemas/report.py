import uuid
from datetime import date as date_type
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.models.user import UserRole


# --------------------------------------------------
# DASHBOARD SUMMARY
# --------------------------------------------------
class DashboardSummary(BaseModel):
    total_customers: int
    total_draft_loans: int
    total_active_loans: int
    total_awaiting_closure_loans: int
    total_closed_loans: int
    total_bad_debt_proposed_loans: int
    total_bad_debt_loans: int
    total_vehicles: int
    total_documents: int

    # Financial — sourced from the due-cycles ledger for open loans.
    # total_principal_outstanding and total_pending_collections are the same
    # number expressed two ways (kept as separate fields for UI clarity).
    total_principal_outstanding: Decimal
    # Lifetime SUCCESS + REGULAR (non-down-payment) EMI collected across all
    # non-deleted loans, including CLOSED ones — so historical collections
    # don't disappear when a loan closes.
    total_amount_collected: Decimal
    total_pending_collections: Decimal
    fee_income: Decimal = Decimal("0")
    penalty_income: Decimal = Decimal("0")


# --------------------------------------------------
# LOAN PORTFOLIO
# --------------------------------------------------
class LoanPortfolioReport(BaseModel):
    total_loans: int
    draft_loans: int
    active_loans: int
    awaiting_closure_loans: int
    closed_loans: int
    bad_debt_proposed_loans: int
    bad_debt_loans: int
    total_principal: Decimal
    # total_payable = principal + interest + penalty add-ons, summed from
    # due_cycles.total_due for currently-open loans.
    total_payable: Decimal
    total_collected: Decimal
    total_outstanding: Decimal
    average_interest_rate: Decimal
    average_tenure: Decimal


# --------------------------------------------------
# COLLECTION REPORT
# --------------------------------------------------
class CollectionEntry(BaseModel):
    date: str
    total_amount: Decimal
    transaction_count: int
    cash: Decimal
    gpay: Decimal
    phonepe: Decimal
    bank_transfer: Decimal
    # Catches any PaymentMethod enum value not in the four known buckets,
    # so cash + gpay + phonepe + bank_transfer + other == total_amount holds.
    other: Decimal


class CollectionReport(BaseModel):
    period: Literal["daily", "monthly"]
    total_collected: Decimal
    total_transactions: int
    entries: list[CollectionEntry]


# --------------------------------------------------
# CUSTOMER REPORT
# --------------------------------------------------
class CustomerStat(BaseModel):
    customer_id: uuid.UUID
    customer_name: str
    mobile_number: str
    active_loans: int
    total_principal: Decimal
    total_paid: Decimal
    total_outstanding: Decimal


class CustomerReport(BaseModel):
    total_customers: int
    customers_with_active_loans: int
    page: int
    page_size: int
    results: list[CustomerStat]


# --------------------------------------------------
# EMPLOYEE PERFORMANCE
# --------------------------------------------------
class EmployeePerformance(BaseModel):
    employee_id: uuid.UUID
    employee_name: str
    role: UserRole
    # False when the user has been deactivated or soft-deleted; the row is
    # still included so historical collections are attributable.
    is_active: bool
    assigned_customers: int
    total_collections: Decimal
    transaction_count: int


class EmployeeReport(BaseModel):
    total_employees: int
    total_collections: Decimal
    total_transactions: int
    results: list[EmployeePerformance]


# --------------------------------------------------
# CHARTS
# --------------------------------------------------
class ChartEntry(BaseModel):
    month: str   # "YYYY-MM"
    amount: Decimal


# --------------------------------------------------
# MONTHLY TRENDS
# --------------------------------------------------
class MonthlyCount(BaseModel):
    month: str   # "YYYY-MM"
    count: int


class MonthlyAmount(BaseModel):
    month: str   # "YYYY-MM"
    amount: Decimal


class MonthlyTrends(BaseModel):
    new_customers: list[MonthlyCount]
    new_loans: list[MonthlyCount]
    collections: list[MonthlyAmount]


# --------------------------------------------------
# DAY REPORT (daily cash book)
# --------------------------------------------------
class DayReportReceipt(BaseModel):
    transaction_id: uuid.UUID   # the closure id for CLOSING_CHARGES
    loan_id: uuid.UUID
    loan_number: str
    hp_number: str | None
    customer_id: uuid.UUID
    customer_name: str
    transaction_type: str   # REGULAR | DOWN_PAYMENT | CLOSING_CHARGES
    payment_mode: str
    cycle_number: int | None
    collected_by: str | None
    amount: Decimal
    ta_amount: Decimal = Decimal("0")   # Travelling Allowance collected on this receipt
    ta_kept_by_collector: bool = False   # then it is in no total


class DayReportPayment(BaseModel):
    loan_id: uuid.UUID
    loan_number: str
    hp_number: str | None
    customer_id: uuid.UUID
    customer_name: str
    description: str
    amount: Decimal


class DayReportEntry(BaseModel):
    """A capital/expense cash entry appearing in the day book."""

    entry_id: uuid.UUID
    entry_type: str   # CAPITAL_IN | OTHER_INCOME | EXPENSE | CAPITAL_OUT
    category: str | None
    notes: str | None
    amount: Decimal


class DayReportDay(BaseModel):
    date: date_type
    opening_balance: Decimal
    closing_balance: Decimal
    # Include the cash entries (entries_in / entries_out), not just loan money.
    total_receipts: Decimal
    total_payments: Decimal
    emi_collection: Decimal
    ta_collection: Decimal = Decimal("0")
    down_payments: Decimal
    closing_charges: Decimal
    refunds: Decimal
    receipts: list[DayReportReceipt]
    payments: list[DayReportPayment]
    entries_in: list[DayReportEntry]
    entries_out: list[DayReportEntry]


class DayReport(BaseModel):
    date1: date_type
    date2: date_type
    # Rolling cash-book position: collections + capital/other income −
    # disbursements − expenses/withdrawals, cumulative since first record.
    opening_balance: Decimal
    closing_balance: Decimal
    total_receipts: Decimal
    total_payments: Decimal
    total_emi_collection: Decimal
    total_ta_collection: Decimal = Decimal("0")
    total_down_payments: Decimal
    total_closing_charges: Decimal
    total_refunds: Decimal
    total_capital_in: Decimal
    total_other_income: Decimal
    total_expenses: Decimal
    total_capital_out: Decimal
    cash: Decimal
    gpay: Decimal
    phonepe: Decimal
    bank_transfer: Decimal
    other: Decimal
    # One section per day WITH activity; quiet days are omitted (balances
    # still roll straight through them).
    days: list[DayReportDay]


# --------------------------------------------------
# RECEIVED INTEREST
# --------------------------------------------------
class ReceivedInterestRow(BaseModel):
    loan_id: uuid.UUID
    loan_number: str
    hp_number: str | None
    customer_id: uuid.UUID
    customer_name: str
    amount_paid: Decimal
    received_interest: Decimal
    transaction_count: int


class ReceivedInterestReport(BaseModel):
    date1: date_type
    date2: date_type
    total_amount_paid: Decimal
    total_received_interest: Decimal
    results: list[ReceivedInterestRow]


# --------------------------------------------------
# HP OUTSTANDING / HP RECEIVABLE (as-of-now, open loans)
# --------------------------------------------------
class HpOutstandingRow(BaseModel):
    loan_id: uuid.UUID
    loan_number: str
    hp_number: str | None
    customer_id: uuid.UUID
    customer_name: str
    branch_point: str | None
    status: str
    principal: Decimal
    payable: Decimal
    collected: Decimal
    outstanding: Decimal


class HpOutstandingReport(BaseModel):
    total_loans: int
    total_customers: int = 0
    total_principal: Decimal
    total_payable: Decimal
    total_collected: Decimal
    total_outstanding: Decimal
    results: list[HpOutstandingRow]


class HpReceivableRow(BaseModel):
    loan_id: uuid.UUID
    loan_number: str
    hp_number: str | None
    customer_id: uuid.UUID
    customer_name: str
    outstanding: Decimal
    receivable_interest: Decimal


class HpReceivableReport(BaseModel):
    total_loans: int
    total_customers: int = 0
    total_outstanding: Decimal
    total_receivable_interest: Decimal
    results: list[HpReceivableRow]


# --------------------------------------------------
# HP REGISTER (all executed finances)
# --------------------------------------------------
class HpRegisterRow(BaseModel):
    loan_id: uuid.UUID
    loan_number: str
    hp_number: str | None
    customer_id: uuid.UUID
    customer_name: str
    customer_mobile: str
    vehicle_plate: str | None
    approval_date: date_type | None
    principal: Decimal
    interest_rate: Decimal | None
    tenure: int | None
    total_payable: Decimal
    status: str


class HpRegisterReport(BaseModel):
    total_loans: int
    total_customers: int = 0
    total_principal: Decimal
    total_payable: Decimal
    results: list[HpRegisterRow]


# --------------------------------------------------
# FEES COLLECTED (processing / documentation / DSC / RTO)
# --------------------------------------------------
class FeeRow(BaseModel):
    loan_id: uuid.UUID
    loan_number: str
    hp_number: str | None
    customer_id: uuid.UUID
    customer_name: str
    customer_mobile: str
    approval_date: date_type | None
    status: str
    processing_fee: Decimal
    documentation_fee: Decimal
    dsc_fee: Decimal
    rto_fee: Decimal
    total_fee: Decimal
    penalty_charged: Decimal = Decimal("0.00")


class FeeReport(BaseModel):
    total_loans: int
    total_customers: int = 0
    total_processing_fee: Decimal
    total_documentation_fee: Decimal
    total_dsc_fee: Decimal
    total_rto_fee: Decimal
    total_fees: Decimal
    total_penalties: Decimal = Decimal("0.00")
    results: list[FeeRow]


# --------------------------------------------------
# VEHICLE REGISTER (collateral & inventory valuation)
# --------------------------------------------------
class VehicleRegisterRow(BaseModel):
    vehicle_id: uuid.UUID
    plate_number: str
    make: str | None
    model: str | None
    year: int | None
    type: str
    status: str
    market_value: Decimal
    purchase_cost: Decimal
    # The finance this vehicle is pledged against, if any (latest linked loan).
    hp_number: str | None
    loan_id: uuid.UUID | None
    customer_name: str | None


class VehicleRegisterReport(BaseModel):
    total_vehicles: int
    total_market_value: Decimal
    total_purchase_cost: Decimal
    # Keyed by AssetStatus value, zero-filled for every status.
    status_counts: dict[str, int]
    results: list[VehicleRegisterRow]


# --------------------------------------------------
# PROFIT & LOSS / BALANCE SHEET
# --------------------------------------------------
class PnlExpenseCategory(BaseModel):
    category: str | None
    amount: Decimal


class CollectorCollectionRow(BaseModel):
    collector_id: uuid.UUID
    collector_name: str
    role: str
    is_active: bool
    total_amount: Decimal
    ta_amount: Decimal   # all TA collected, including what was kept
    ta_kept: Decimal
    transaction_count: int
    cash: Decimal
    gpay: Decimal
    phonepe: Decimal
    bank_transfer: Decimal
    other: Decimal


class CollectionByCollectorReport(BaseModel):
    date1: date_type
    date2: date_type
    total_collected: Decimal
    total_ta: Decimal
    total_ta_kept: Decimal
    total_transactions: int
    results: list[CollectorCollectionRow]


class PnlReport(BaseModel):
    date1: date_type
    date2: date_type
    collections: Decimal
    interest_received: Decimal
    ta_income: Decimal = Decimal("0")
    other_income: Decimal
    closing_charges: Decimal
    fee_income: Decimal = Decimal("0")
    penalty_income: Decimal = Decimal("0")
    total_income: Decimal
    total_expenses: Decimal
    expenses_by_category: list[PnlExpenseCategory]
    net_profit: Decimal


class BalanceSheetReport(BaseModel):
    as_of: date_type
    # Assets
    cash_in_hand: Decimal
    receivable_principal: Decimal
    unearned_interest: Decimal
    penalty_receivable: Decimal = Decimal("0")
    receivable_total: Decimal
    total_assets: Decimal
    open_loans: int
    # Funded by
    capital_in: Decimal
    capital_out: Decimal
    capital_net: Decimal
    interest_earned: Decimal
    ta_income: Decimal
    other_income: Decimal
    closing_charges: Decimal
    fee_income: Decimal = Decimal("0")
    penalty_income: Decimal = Decimal("0")
    expenses: Decimal
    refund_cost: Decimal
    bad_debt_written_off: Decimal
    settlement_loss: Decimal
    retained_earnings: Decimal
    customer_overpayments: Decimal
    total_funded: Decimal
    difference: Decimal
