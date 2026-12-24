"""
Cash-entry service — the capital & expenses ledger.

Read helpers used by both the CRUD routes and the day report, so the two
surfaces never disagree on what counts as money in vs money out.
"""
import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import Request
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.models.cash_entry import (
    CASH_IN_TYPES,
    CashEntry,
    CashEntryType,
)
from app.utils.audit import write_audit

_ZERO = Decimal("0.00")


def _d(value) -> Decimal:
    return _ZERO if value is None else Decimal(str(value))


def _audit(
    db: Session,
    action: str,
    entry: CashEntry,
    user_id: uuid.UUID,
    request: Optional[Request],
    *,
    old: Optional[dict] = None,
    new: Optional[dict] = None,
) -> None:
    """Call BEFORE the commit, so the entry and its history land together."""
    write_audit(
        db,
        action_type=f"CASH_ENTRY_{action}",
        target_table="cash_entries",
        record_id=entry.id,
        user_id=user_id,
        old_data=old,
        new_data=new,
        request=request,
    )


def _snapshot(entry: CashEntry) -> dict:
    """`notes` is free text and may name people; excluded."""
    return {
        "entry_type": entry.entry_type.value,
        "entry_date": str(entry.entry_date),
        "amount": str(entry.amount),
        "category": entry.category,
    }


def create_cash_entry(
    db: Session, data, user_id: uuid.UUID, request: Optional[Request] = None
) -> CashEntry:
    entry = CashEntry(
        entry_type=data.entry_type,
        entry_date=data.entry_date,
        amount=data.amount,
        category=data.category,
        notes=data.notes,
        created_by_id=user_id,
        updated_by_id=user_id,
    )
    db.add(entry)
    db.flush()
    db.refresh(entry)
    _audit(db, "CREATED", entry, user_id, request, new=_snapshot(entry))
    db.commit()
    db.refresh(entry)
    return entry


def get_cash_entry(db: Session, entry_id: uuid.UUID) -> Optional[CashEntry]:
    return (
        db.query(CashEntry)
        .filter(CashEntry.id == entry_id, CashEntry.is_deleted == False)
        .first()
    )


def update_cash_entry(
    db: Session,
    entry: CashEntry,
    data,
    user_id: uuid.UUID,
    request: Optional[Request] = None,
) -> CashEntry:
    old = _snapshot(entry)
    for field in ("entry_type", "entry_date", "amount", "category", "notes"):
        value = getattr(data, field)
        if value is not None:
            setattr(entry, field, value)
    entry.updated_by_id = user_id
    db.flush()
    db.refresh(entry)
    _audit(db, "UPDATED", entry, user_id, request, old=old, new=_snapshot(entry))
    db.commit()
    db.refresh(entry)
    return entry


def delete_cash_entry(
    db: Session,
    entry: CashEntry,
    user_id: uuid.UUID,
    request: Optional[Request] = None,
) -> None:
    _audit(db, "DELETED", entry, user_id, request, old=_snapshot(entry))
    entry.soft_delete(user_id)
    db.commit()


def list_cash_entries(
    db: Session,
    *,
    date1: date,
    date2: date,
    entry_type: Optional[CashEntryType] = None,
) -> dict:
    """
    Entries in [date1, date2] (newest first) plus per-type rollups over the
    same window. The rollups always cover ALL types in the window — even when
    a type filter narrows the rows — so the KPI cards don't jump around as
    the user flips filters.
    """
    base = db.query(CashEntry).filter(
        CashEntry.is_deleted == False,
        CashEntry.entry_date >= date1,
        CashEntry.entry_date <= date2,
    )

    def _type_sum(t: CashEntryType):
        return func.coalesce(
            func.sum(case((CashEntry.entry_type == t, CashEntry.amount), else_=0)), 0
        )

    sums = (
        base.with_entities(
            _type_sum(CashEntryType.CAPITAL_IN).label("capital_in"),
            _type_sum(CashEntryType.OTHER_INCOME).label("other_income"),
            _type_sum(CashEntryType.EXPENSE).label("expenses"),
            _type_sum(CashEntryType.CAPITAL_OUT).label("capital_out"),
        )
        .first()
    )

    rows_q = base
    if entry_type is not None:
        rows_q = rows_q.filter(CashEntry.entry_type == entry_type)
    rows = rows_q.order_by(
        CashEntry.entry_date.desc(), CashEntry.created_at.desc()
    ).all()

    capital_in = _d(sums.capital_in)
    other_income = _d(sums.other_income)
    expenses = _d(sums.expenses)
    capital_out = _d(sums.capital_out)

    return {
        "total": len(rows),
        "total_in": capital_in + other_income,
        "total_out": expenses + capital_out,
        "capital_in": capital_in,
        "other_income": other_income,
        "expenses": expenses,
        "capital_out": capital_out,
        "results": rows,
    }


def cash_entry_net_before(db: Session, day: date) -> Decimal:
    """Net (in − out) of all entries strictly before `day` — feeds the
    day report's opening position."""
    row = (
        db.query(
            func.coalesce(
                func.sum(
                    case(
                        (CashEntry.entry_type.in_(CASH_IN_TYPES), CashEntry.amount),
                        else_=-CashEntry.amount,
                    )
                ),
                0,
            )
        )
        .filter(CashEntry.is_deleted == False, CashEntry.entry_date < day)
        .scalar()
    )
    return _d(row)


def cash_entries_in_range(db: Session, date1: date, date2: date) -> list[CashEntry]:
    """All non-deleted entries in [date1, date2], oldest first — for the day
    report's per-day sections."""
    return (
        db.query(CashEntry)
        .filter(
            CashEntry.is_deleted == False,
            CashEntry.entry_date >= date1,
            CashEntry.entry_date <= date2,
        )
        .order_by(CashEntry.entry_date.asc(), CashEntry.created_at.asc())
        .all()
    )


def cash_entry_type_sums(
    db: Session,
    date1: Optional[date] = None,
    date2: Optional[date] = None,
) -> dict[CashEntryType, Decimal]:
    """Per-type amount sums, optionally windowed — feeds the P&L and the
    balance sheet's capital account. Types with no entries are simply absent."""
    q = db.query(
        CashEntry.entry_type,
        func.coalesce(func.sum(CashEntry.amount), 0),
    ).filter(CashEntry.is_deleted == False)
    if date1 is not None:
        q = q.filter(CashEntry.entry_date >= date1)
    if date2 is not None:
        q = q.filter(CashEntry.entry_date <= date2)
    return {t: _d(total) for t, total in q.group_by(CashEntry.entry_type).all()}


def expense_category_sums(db: Session, date1: date, date2: date) -> list[tuple[Optional[str], Decimal]]:
    """EXPENSE entries in [date1, date2] grouped by category, biggest first —
    the expense side of the P&L statement."""
    rows = (
        db.query(
            CashEntry.category,
            func.coalesce(func.sum(CashEntry.amount), 0).label("amount"),
        )
        .filter(
            CashEntry.is_deleted == False,
            CashEntry.entry_type == CashEntryType.EXPENSE,
            CashEntry.entry_date >= date1,
            CashEntry.entry_date <= date2,
        )
        .group_by(CashEntry.category)
        .order_by(func.sum(CashEntry.amount).desc())
        .all()
    )
    return [(category, _d(amount)) for category, amount in rows]
