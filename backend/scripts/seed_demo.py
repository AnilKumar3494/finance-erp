"""
Fill a DEMO database with invented customers, vehicles, finances and payments.

Everything here is made up. Aadhaar numbers start with 1 and PANs carry an
unused holder-type letter, so neither can belong to a real person.

Loans are played forward through the real services (approve, collect, confirm,
classify, close), so balances, penalties and reports agree with each other.
Timestamps are then backdated to match the story. Dates are relative to today:
re-run with --reset to freshen a demo that has gone stale.

Safety: refuses any database whose name does not end in "_demo".

Run from the backend root with the demo database's env vars exported:
  python migrate.py apply
  DEMO_PASSWORD=... python scripts/seed_demo.py [--reset]
Set DEMO_STAFF_PASSWORD too to give the field staff logins their own password.
"""
import argparse
import logging
import os
import random
import sys
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import main  # noqa: E402,F401  registers all mappers

from sqlalchemy import text  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.models.cash_entry import CashEntryType  # noqa: E402
from app.models.due_cycle import CycleStatus  # noqa: E402
from app.models.loan_closure import ClosureType  # noqa: E402
from app.models.org_settings import OrgSettings  # noqa: E402
from app.models.personnel import PersonnelRole  # noqa: E402
from app.models.transaction import PaymentMethod, PunctualityStatus, Transaction  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402
from app.models.vehicle import AssetStatus, AssetType  # noqa: E402
from app.schemas.cash_entry import CashEntryCreate  # noqa: E402
from app.schemas.customer import CustomerCreate  # noqa: E402
from app.schemas.loan import LoanCreate  # noqa: E402
from app.schemas.loan_closure import LoanCloseRequest  # noqa: E402
from app.schemas.personnel import LoanPersonnelCreate, PersonnelCreate  # noqa: E402
from app.schemas.transaction import TransactionCreate  # noqa: E402
from app.schemas.user import UserCreate  # noqa: E402
from app.schemas.vehicle import VehicleCreate  # noqa: E402
from app.services.auth import hash_password  # noqa: E402
from app.services.bad_debt import propose_bad_debt, review_proposal  # noqa: E402
from app.services.cash_entry import create_cash_entry  # noqa: E402
from app.services.customer import create_customer  # noqa: E402
from app.services.due_cycle import list_cycles_for_loan  # noqa: E402
from app.services.finance import cycle_due_date  # noqa: E402
from app.services.loan import approve_loan, create_loan  # noqa: E402
from app.services.loan_closure import close_loan  # noqa: E402
from app.services.penalty import apply_penalty, compute_shortfall, mark_cycle_paid_on_time  # noqa: E402
from app.services.personnel import add_to_loan, create_personnel  # noqa: E402
from app.services.transaction import (  # noqa: E402
    confirm_transaction,
    create_transaction,
    get_loan_transaction_summary,
)
from app.services.vehicle import create_vehicle  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
TODAY = date.today()
rng = random.Random(20261)

SURNAMES = [
    "Addala", "Bandaru", "Chintala", "Dasari", "Eluri", "Gudivada", "Injeti",
    "Jonnala", "Kandula", "Lingam", "Mandava", "Nallamilli", "Palaparthi",
    "Ravuri", "Sabbella", "Tadepalli", "Uppala", "Vemuri", "Yarlagadda",
]
GIVEN_NAMES = [
    "Appa Rao", "Bhavani", "Chandra Sekhar", "Durga Prasad", "Eswara Rao",
    "Ganesh", "Hari Krishna", "Jaya Lakshmi", "Kiran Kumar", "Lalitha",
    "Mohan Babu", "Naga Raju", "Padmavathi", "Ramesh", "Satyanarayana",
    "Srinivas", "Trinadh", "Uma Devi", "Venkatesh", "Vijaya",
]
# (village, pincode, branch)
PLACES = [
    ("Tuni", "533401", "Tuni"), ("Payakaraopeta", "531126", "Tuni"),
    ("Annavaram", "533406", "Tuni"), ("Pithapuram", "533450", "Kakinada"),
    ("Samalkot", "533440", "Kakinada"), ("Peddapuram", "533437", "Kakinada"),
    ("Rajanagaram", "533294", "Rajahmundry"), ("Kadiyam", "533126", "Rajahmundry"),
    ("Dowleswaram", "533125", "Rajahmundry"),
]
# (make, model, low value, high value, tenures)
MODELS = [
    ("Hero", "Splendor Plus", 62000, 88000, (12, 18)),
    ("Honda", "Activa 6G", 70000, 96000, (12, 18)),
    ("TVS", "Apache RTR 160", 95000, 130000, (12, 18, 24)),
    ("Bajaj", "RE Compact", 170000, 260000, (18, 24, 30)),
    ("Piaggio", "Ape City", 180000, 270000, (18, 24, 30)),
    ("Tata", "Ace Gold", 380000, 560000, (24, 30, 36)),
    ("Mahindra", "Bolero Pickup", 520000, 820000, (24, 30, 36)),
    ("Maruti Suzuki", "Swift Dzire", 350000, 640000, (24, 30, 36)),
    ("Mahindra", "575 DI Tractor", 420000, 680000, (24, 30, 36)),
    ("Swaraj", "744 FE Tractor", 430000, 700000, (24, 30, 36)),
]
COLORS = ["White", "Black", "Red", "Blue", "Silver", "Grey"]
MODES = (
    [PaymentMethod.CASH] * 5 + [PaymentMethod.PHONEPE] * 3
    + [PaymentMethod.GPAY] * 2 + [PaymentMethod.BANK_TRANSFER]
)

# Story per finance -> how many. See play(). Two more stories work but are left
# out because the reports do not yet reconcile for them:
#   "settled" - principal forgiven in a negotiated settlement is never booked.
#   "late"    - a penalised shortfall is spread onto later EMIs but also stays
#               on its own EMI, so reports count it twice.
SCENARIOS = (
    ["good"] * 31 + ["grace"] * 12 + ["overdue"] * 9
    + ["closed"] * 12 + ["foreclosed"] * 3
    + ["awaiting_closure"] * 2 + ["bad_debt_proposed"] * 3 + ["written_off"] * 2
    + ["draft_ready"] * 3 + ["draft_incomplete"] * 2
)


def money(value, step=1) -> Decimal:
    return Decimal(int(round(float(value) / step)) * step)


def at(day: date) -> datetime:
    """A plausible office-hours moment on `day`, never in the future."""
    moment = datetime.combine(day, time(rng.randint(10, 17), rng.randint(0, 59)), IST)
    return min(moment, datetime.now(IST) - timedelta(minutes=5))


class Demo:
    def __init__(self, db, password: str, staff_password: str):
        self.db = db
        self.password = password
        self.staff_password = staff_password
        self.stamps: list[tuple[str, dict]] = []  # backdating SQL, run last
        self.serial = 0

    def stamp(self, table: str, row_id, day: date, *columns: str) -> None:
        cols = columns or ("created_at", "updated_at")
        sets = ", ".join(f"{c} = :ts" for c in cols)
        self.stamps.append(
            (f"UPDATE {table} SET {sets} WHERE id = :id", {"ts": at(day), "id": row_id})
        )

    # -------------------------------------------------- people
    def users(self) -> None:
        made = {}
        for username, name, role in [
            ("owner", "Demo Owner", UserRole.SUPER_ADMIN),
            ("demo", "Demo Admin", UserRole.ADMIN),
            ("ravi", "Ravi (Field Staff)", UserRole.EMPLOYEE),
            ("lakshmi", "Lakshmi (Field Staff)", UserRole.EMPLOYEE),
            ("suresh", "Suresh (Field Staff)", UserRole.EMPLOYEE),
        ]:
            data = UserCreate(
                username=username, email=f"{username}@example.com",
                full_name=name,
                password=self.staff_password if role == UserRole.EMPLOYEE else self.password,
            )
            user = User(
                username=data.username, email=data.email, full_name=data.full_name,
                role=role, password_hash=hash_password(data.password),
            )
            self.db.add(user)
            made[username] = user
        self.db.add(OrgSettings(id=1, display_name="Demo Vehicle Finance", short_name="Demo"))
        self.db.commit()
        self.admin = made["demo"].id
        # One collector per branch, so per-employee reports have a pattern.
        self.staff = {
            "Tuni": made["ravi"].id,
            "Kakinada": made["lakshmi"].id,
            "Rajahmundry": made["suresh"].id,
        }
        for user in made.values():
            self.stamp("users", user.id, TODAY - timedelta(days=720))

    def identity(self) -> dict:
        self.serial += 1
        n = self.serial
        place = PLACES[n % len(PLACES)]
        born = date(rng.randint(1968, 2000), rng.randint(1, 12), rng.randint(1, 28))
        who = {
            # Coprime list lengths: no repeated full name within 380 people.
            "full_name": f"{SURNAMES[n % 19]} {GIVEN_NAMES[n % 20]}",
            "mobile_number": f"60000{n:05d}",
            "date_of_birth": born,
            "address_line_1": f"D.No. {rng.randint(1, 12)}-{rng.randint(10, 199)}, "
                              + rng.choice(["Main Road", "Ramalayam Street", "Market Road"]),
            "mandal_village": place[0],
            "pincode": place[1],
        }
        if n % 4:
            who["aadhaar_number"] = f"1000{n:08d}"
        else:
            who["pan_number"] = f"DEMXA{n:04d}Z"
        return who

    def customer(self, day: date):
        who = self.identity()
        branch = next(p[2] for p in PLACES if p[0] == who["mandal_village"])
        row = create_customer(
            self.db, CustomerCreate(**who, branch_point=branch), self.admin,
            assigned_employee_id=self.staff[branch],
        )
        self.stamp("customers", row.id, day)
        return row

    def vehicle(self, day: date, *, inventory=False, status=None):
        make, model, low, high, tenures = MODELS[rng.randrange(len(MODELS))]
        value = money(rng.uniform(low, high), 1000)
        n = self.serial * 7 + rng.randint(1000, 9000)
        self.plates = getattr(self, "plates", 0) + 1
        row = create_vehicle(
            self.db,
            VehicleCreate(
                type=AssetType.INVENTORY if inventory else AssetType.COLLATERAL,
                plate_number=f"AP{rng.choice(['05', '39', '40'])}"
                             f"{rng.choice('ABCDEFGH')}{rng.choice('JKLMNPQR')}{1000 + self.plates * 37}",
                make=make, model=model, year=day.year - rng.randint(0, 5),
                color=rng.choice(COLORS),
                chassis_number=f"DEMOCH{self.plates:04d}{n}",
                engine_number=f"DEMOEN{self.plates:04d}{n}",
                market_value=value,
                purchase_cost=money(value * Decimal("0.9"), 1000) if inventory else value,
                status=status or AssetStatus.WITH_CUSTOMER,
            ),
            self.admin,
        )
        self.stamp("vehicles", row.id, day)
        return row, value, tenures

    # -------------------------------------------------- money
    def collect(self, loan, cycle, amount: Decimal, day: date, confirm=True):
        txn = create_transaction(
            self.db,
            TransactionCreate(
                loan_id=loan.id, amount=amount, payment_mode=rng.choice(MODES),
                collected_by_id=self.collector, effective_payment_date=day,
                due_cycle_id=cycle.id,
            ),
            self.collector,
        )
        self.stamp("transactions", txn.id, day)
        if confirm:
            confirm_transaction(self.db, txn, self.admin)
            self.db.refresh(cycle)
            self.db.refresh(loan)
        return txn

    def set_punctuality(self, cycle, status: PunctualityStatus) -> None:
        self.db.query(Transaction).filter(Transaction.due_cycle_id == cycle.id).update(
            {Transaction.punctuality_status: status}, synchronize_session=False
        )

    def pay_on_time(self, loan, cycle) -> bool:
        due = compute_shortfall(cycle)
        day = max(cycle.due_date - timedelta(days=rng.randint(0, 4)), loan.approval_date)
        if due <= 0 or day > TODAY:
            return False
        self.collect(loan, cycle, due, day)
        return True

    def pay_with_grace(self, loan, cycle) -> bool:
        """Paid in full a few days late; the admin lets it pass."""
        day = cycle.due_date + timedelta(days=rng.randint(2, 6))
        due = compute_shortfall(cycle)
        if day > TODAY or due <= 0:
            return False
        self.collect(loan, cycle, due, day)
        if cycle.cycle_status == CycleStatus.AWAITING_REVIEW:
            mark_cycle_paid_on_time(self.db, cycle, self.admin, "Few days late - grace given")
            self.set_punctuality(cycle, PunctualityStatus.PAID_ON_TIME)
            self.db.commit()
            self.stamp("due_cycles", cycle.id, day, "classified_at")
        return True

    def pay_short_with_penalty(self, loan, cycle) -> bool:
        """Part payment; balance + penalty is spread over the later EMIs."""
        judged = cycle.due_date + timedelta(days=rng.randint(5, 12))
        due = compute_shortfall(cycle)
        if judged > TODAY or due <= 0:
            return False
        self.collect(loan, cycle, money(due * Decimal(rng.choice(["0.5", "0.6", "0.7"])), 100), cycle.due_date)
        event = apply_penalty(
            self.db, cycle, loan, judged, self.admin, "Part payment - balance carried forward"
        )
        self.set_punctuality(cycle, PunctualityStatus.LATE_PAYMENT)
        self.db.commit()
        self.stamp("due_cycles", cycle.id, judged, "classified_at")
        self.stamp("penalty_events", event.id, judged, "created_at")
        return True

    def close(self, loan, kind: ClosureType, day: date, remarks: str) -> None:
        owed = get_loan_transaction_summary(self.db, loan)["outstanding"]
        settled = money(owed * Decimal("0.6"), 500) if kind == ClosureType.NEGOTIATED_SETTLEMENT else Decimal(0)
        clean = kind in (ClosureType.NORMAL_TENURE, ClosureType.EARLY_FORECLOSURE)
        day = min(day, TODAY)
        closure = close_loan(
            self.db, loan,
            LoanCloseRequest(
                closure_type=kind, final_settlement_amount=settled,
                amount_written_off=Decimal(0) if clean else owed - settled,
                payment_mode=PaymentMethod.CASH if settled else None,
                closure_date=day, noc_issued=clean,
                noc_reference=f"NOC-{loan.hp_number}" if clean else None,
                closure_remarks=remarks,
            ),
            self.admin,
        )
        self.db.commit()
        self.stamp("loan_closures", closure.id, day)

    # -------------------------------------------------- one finance, start to now
    def play(self, scenario: str, number: int) -> None:
        months_ago = {
            "closed": rng.randint(15, 21), "awaiting_closure": 13,
            "foreclosed": rng.randint(12, 18), "settled": rng.randint(13, 18),
            "written_off": rng.randint(14, 19), "bad_debt_proposed": rng.randint(9, 13),
            "overdue": rng.randint(5, 13), "late": rng.randint(5, 14),
            "grace": rng.randint(3, 11), "good": rng.randint(0, 14),
        }.get(scenario, 0)
        draft = scenario.startswith("draft")
        start = TODAY - timedelta(days=rng.randint(0, 5) if draft else months_ago * 30 + rng.randint(1, 28))

        customer = self.customer(start)
        self.collector = customer.assigned_employee_id
        vehicle, value, tenures = self.vehicle(start)
        tenure = 12 if scenario in ("closed", "awaiting_closure") else rng.choice(tenures)
        principal = money(value * Decimal(rng.choice(["0.60", "0.65", "0.70", "0.75"])), 1000)
        first_due = cycle_due_date(start, 1).replace(day=rng.choice([5, 10, 15, 20, 25]))
        if first_due < start + timedelta(days=15):
            first_due = cycle_due_date(first_due, 1)

        terms = {} if scenario == "draft_incomplete" else {
            "hp_number": f"DVF{1000 + number}", "principal": principal,
            "interest_rate": Decimal(rng.choice([14, 16, 18, 20, 22])),
            "tenure": tenure, "first_emi_date": first_due,
            "processing_fee": money(principal * Decimal("0.015"), 100),
            "documentation_fee": Decimal(rng.choice([500, 750, 1000])),
            "rto_fee": Decimal(rng.choice([0, 1200, 1800])),
        }
        loan = create_loan(
            self.db, LoanCreate(customer_id=customer.id, vehicle_id=vehicle.id, **terms), self.collector
        )
        self.stamp("loans", loan.id, start)

        if scenario != "draft_incomplete" and number % 3:
            person = create_personnel(self.db, PersonnelCreate(**self.identity()), self.collector)
            link = add_to_loan(
                self.db, loan.id,
                LoanPersonnelCreate(
                    personnel_id=person.id,
                    role=PersonnelRole.CO_HIRER if number % 7 == 0 else PersonnelRole.GUARANTOR,
                    relationship_to_hirer=rng.choice(["Brother", "Father", "Friend", "Spouse", "Neighbour"]),
                ),
                self.collector,
            )
            self.db.commit()
            self.stamp("personnel", person.id, start)
            self.stamp("loan_personnel", link.id, start)
        if draft:
            return

        approve_loan(self.db, loan, self.admin, approval_date=start)
        cycles = list_cycles_for_loan(self.db, loan.id)
        past = [c for c in cycles if c.due_date <= TODAY]

        # How many of the due EMIs were paid before the story turned.
        stop = {
            "overdue": len(past) - rng.choice([1, 1, 2, 2, 3]),
            "bad_debt_proposed": len(past) - rng.randint(4, 5),
            "written_off": 4, "settled": 6, "foreclosed": 7,
        }.get(scenario, len(cycles))
        stop = max(stop, 1)

        for index, cycle in enumerate(cycles[:stop]):
            self.db.refresh(cycle)
            if scenario == "grace" and index % 3 == 1:
                paid = self.pay_with_grace(loan, cycle)
            elif scenario == "late" and index in (2, 6) and index < len(cycles) - 1:
                paid = self.pay_short_with_penalty(loan, cycle)
            else:
                paid = self.pay_on_time(loan, cycle)
            if not paid:
                break

        if scenario == "overdue" and number % 2 and stop < len(past):
            # Something came in, just not the full EMI.
            cycle = cycles[stop]
            self.collect(loan, cycle, money(compute_shortfall(cycle) * Decimal("0.4"), 100),
                         min(cycle.due_date + timedelta(days=3), TODAY))
        elif scenario == "closed":
            self.close(loan, ClosureType.NORMAL_TENURE, cycles[-1].due_date + timedelta(days=3),
                       "All EMIs received. Documents returned to the hirer.")
        elif scenario == "foreclosed":
            cycle = cycles[stop]
            day = min(cycle.due_date, TODAY)
            self.collect(loan, cycle, get_loan_transaction_summary(self.db, loan)["outstanding"], day)
            self.close(loan, ClosureType.EARLY_FORECLOSURE, day + timedelta(days=1),
                       "Hirer cleared the full balance before the end of the tenure.")
        elif scenario == "settled":
            self.close(loan, ClosureType.NEGOTIATED_SETTLEMENT, cycles[stop + 2].due_date,
                       "Settled at a reduced amount after discussion with the hirer.")
        elif scenario in ("bad_debt_proposed", "written_off"):
            day = min(cycles[stop + 3].due_date + timedelta(days=10), TODAY)
            proposal = propose_bad_debt(
                self.db, loan, self.collector,
                "Hirer not reachable for several months; guarantor unwilling to pay.",
            )
            self.db.commit()
            self.stamp("bad_debt_proposals", proposal.id, day, "proposed_at", "created_at", "updated_at")
            if scenario == "written_off":
                day += timedelta(days=12)
                review_proposal(self.db, proposal, loan, "APPROVE", self.admin, "Vehicle seized; balance not recoverable.")
                self.db.commit()
                self.stamp("bad_debt_proposals", proposal.id, day, "reviewed_at", "updated_at")
                self.close(loan, ClosureType.WRITE_OFF, day, "Written off after vehicle seizure.")
                vehicle.status = AssetStatus.SEIZED
                self.db.commit()

    def pending_receipts(self, wanted=6) -> None:
        """Payments field staff logged today or yesterday, awaiting the admin."""
        rows = self.db.execute(text("""
            SELECT DISTINCT ON (l.id) l.id AS loan_id, d.id AS cycle_id
            FROM loans l JOIN due_cycles d ON d.loan_id = l.id
            WHERE l.status = 'ACTIVE' AND d.total_received < d.total_due
            ORDER BY l.id, d.cycle_number"""), {}).all()
        from app.models.due_cycle import DueCycle
        from app.models.loan import Loan
        from app.models.customer import Customer

        candidates = []
        for loan_id, cycle_id in rows:
            cycle = self.db.get(DueCycle, cycle_id)
            if TODAY <= cycle.due_date <= TODAY + timedelta(days=25):
                candidates.append((cycle.due_date, str(loan_id), self.db.get(Loan, loan_id), cycle))
        candidates.sort(key=lambda c: c[:2])
        for i, (_, _, loan, cycle) in enumerate(candidates[:wanted]):
            self.collector = self.db.get(Customer, loan.customer_id).assigned_employee_id
            self.collect(loan, cycle, compute_shortfall(cycle), TODAY - timedelta(days=i % 2), confirm=False)

    def cash_book(self) -> None:
        def entry(kind, day, amount, category, notes=None):
            row = create_cash_entry(
                self.db,
                CashEntryCreate(entry_type=kind, entry_date=day, amount=amount, category=category, notes=notes),
                self.admin,
            )
            self.stamp("cash_entries", row.id, day)

        first = self.db.execute(text("SELECT min(approval_date) FROM loans")).scalar()
        opening = first - timedelta(days=7)
        month = first.replace(day=1)
        while month <= TODAY:
            for dom, amount, category in [
                (2, 12000, "Office Rent"), (5, 54000, "Salaries"),
                (9, rng.randint(18, 32) * 100, "Electricity & Internet"),
                (16, rng.randint(35, 70) * 100, "Fuel & Travel"),
                (22, rng.randint(8, 22) * 100, "Stationery & Printing"),
            ]:
                day = month.replace(day=dom)
                if opening <= day <= TODAY:
                    entry(CashEntryType.EXPENSE, day, Decimal(amount), category)
            if month.month % 3 == 0 and month.replace(day=18) <= TODAY:
                entry(CashEntryType.OTHER_INCOME, month.replace(day=18), money(rng.randint(3000, 9000), 100), "Insurance Commission")
            month = cycle_due_date(month, 1)

        # Enough capital that the cash position never goes negative.
        low = self.db.execute(text("""
            WITH moves AS (
              SELECT approval_date AS d, -principal AS amt FROM loans WHERE approval_date IS NOT NULL
              UNION ALL SELECT effective_payment_date, amount FROM transactions WHERE status = 'SUCCESS'
              UNION ALL SELECT entry_date, CASE WHEN entry_type IN ('EXPENSE', 'CAPITAL_OUT')
                                                THEN -amount ELSE amount END FROM cash_entries),
            daily AS (SELECT d, sum(amt) AS amt FROM moves GROUP BY d)
            SELECT min(run) FROM (SELECT sum(amt) OVER (ORDER BY d) AS run FROM daily) r""")).scalar()
        capital = money(-low + 400000, 100000)
        half = money(capital * Decimal("0.6"), 100000)
        entry(CashEntryType.CAPITAL_IN, opening, half, "Partner Capital", "Partner A")
        entry(CashEntryType.CAPITAL_IN, opening, capital - half, "Partner Capital", "Partner B")

    def backdate(self) -> None:
        for sql, params in self.stamps:
            self.db.execute(text(sql), params)
        self.db.commit()

    def run(self) -> None:
        self.users()
        order = SCENARIOS[:]
        rng.shuffle(order)
        for number, scenario in enumerate(order, start=1):
            self.play(scenario, number)
        for status in (AssetStatus.IN_YARD, AssetStatus.IN_YARD, AssetStatus.IN_YARD,
                       AssetStatus.MAINTENANCE, AssetStatus.SOLD):
            self.vehicle(TODAY - timedelta(days=rng.randint(10, 120)), inventory=True, status=status)
        self.pending_receipts()
        self.cash_book()
        self.backdate()


def main_cli() -> int:
    parser = argparse.ArgumentParser(description="Seed a demo database with invented data.")
    parser.add_argument("--reset", action="store_true", help="empty the demo database first")
    args = parser.parse_args()

    if not settings.DB_NAME.endswith("_demo"):
        sys.exit(f"Refusing: database '{settings.DB_NAME}' does not end in '_demo'.")
    password = os.environ.get("DEMO_PASSWORD")
    if not password:
        sys.exit("Set DEMO_PASSWORD (8+ characters, one capital, one digit).")
    logging.getLogger().setLevel(logging.ERROR)

    db = SessionLocal()
    try:
        # Thousands of small service commits: skip the per-commit disk wait.
        db.execute(text("SET synchronous_commit = off"))
        db.commit()
        if args.reset:
            tables = db.execute(text(
                "SELECT string_agg(format('%I', tablename), ', ') FROM pg_tables "
                "WHERE schemaname = 'public' AND tablename <> 'schema_migrations'"
            )).scalar()
            db.execute(text(f"TRUNCATE {tables} CASCADE"))
            db.commit()
        elif db.query(User.id).first():
            sys.exit("Database already has users. Re-run with --reset to replace the demo data.")

        Demo(db, password, os.environ.get("DEMO_STAFF_PASSWORD") or password).run()

        print(f"Seeded {settings.DB_NAME} on {settings.DB_HOST}:{settings.DB_PORT}")
        for status, count in db.execute(text("SELECT status::text, count(*) FROM loans GROUP BY 1 ORDER BY 1")):
            print(f"  {status:20} {count}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main_cli())
