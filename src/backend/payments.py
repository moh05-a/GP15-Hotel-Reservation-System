"""Local simulation only. Debit rows stay immutable. Each adjustment points at its debit."""

from sqlalchemy import CheckConstraint, Column, ForeignKey, Integer, String, select
from sqlalchemy.orm import Session

from .core import Base, audit, digest, now, require


class PaymentTransaction(Base):
    __tablename__ = "payment_transaction"
    id = Column(Integer, primary_key=True)
    reservation_id = Column(ForeignKey("reservation.id"), nullable=False, index=True)
    original_id = Column(ForeignKey("payment_transaction.id"))
    attempt_id = Column(String, unique=True, nullable=False)
    fingerprint = Column(String, nullable=False)
    kind = Column(String, nullable=False)
    amount = Column(Integer, nullable=False)
    status = Column(String, nullable=False)
    at = Column(Integer, nullable=False)
    __table_args__ = (
        CheckConstraint(
            "amount>=0 AND ((kind IN ('Booking','Additional') AND original_id IS NULL) OR (kind IN ('Refund','Reversal') AND original_id IS NOT NULL AND amount>0))"
        ),
        CheckConstraint(
            "status IN ('Successful','Failed','Pending','Reversed','Refunded','NeedsReconciliation')"
        ),
    )


def record(db, rid, kind, amount, status, key, fp, original=None):
    row = PaymentTransaction(
        reservation_id=rid,
        original_id=original,
        attempt_id=key,
        kind=kind,
        amount=amount,
        status=status,
        at=now(db),
        fingerprint=fp,
    )
    db.add(row)
    db.flush()
    audit(db, "payment." + kind, "PaymentTransaction", row.id, outcome=status)
    return row


def prior(db, key, fp):
    p = db.scalar(
        select(PaymentTransaction).where(PaymentTransaction.attempt_id == key)
    )
    require(
        not p or p.fingerprint == fp, "Attempt key already used for another request."
    )
    return p


def reverse(db, p):
    if p.amount:
        record(
            db,
            p.reservation_id,
            "Reversal",
            p.amount,
            "Reversed",
            p.attempt_id + ":reverse",
            p.fingerprint,
            p.id,
        )


def simulate(db, r, kind, amount, mode, key, fp):
    """A simulated approval outside the final commit needs a compensating record on rollback."""
    rid = r.id
    status = {
        "approve": "Successful",
        "decline": "Failed",
        "uncertain": "NeedsReconciliation",
    }[mode]
    if mode == "approve":
        db.info["debit"] = True

        def recover(app):
            with Session(app.engine, info={"clock": app.clock}) as recovery:
                recovery.connection().exec_driver_sql("BEGIN IMMEDIATE")
                if not prior(recovery, key, fp):
                    debit = record(recovery, rid, kind, amount, "Successful", key, fp)
                    reverse(recovery, debit)
                    audit(
                        recovery,
                        "commit.failed",
                        "Reservation",
                        rid,
                        outcome="Reversed",
                        system=True,
                    )
                recovery.commit()

        db.info["recover"] = recover
    return record(db, rid, kind, amount, status, key, fp)


def check_clear(db, r):
    require(
        not db.scalar(
            select(PaymentTransaction.id).where(
                PaymentTransaction.reservation_id == r.id,
                PaymentTransaction.status.in_(["Pending", "NeedsReconciliation"]),
            )
        ),
        "A payment needs review. Contact reception before retrying.",
    )


def queue_refund(db, r, amount, key):
    if not amount:
        return
    # Commit the change and durable adjustment intents first. Then settle in a fresh transaction.
    rows = list(
        db.scalars(
            select(PaymentTransaction)
            .where(PaymentTransaction.reservation_id == r.id)
            .order_by(PaymentTransaction.id)
        )
    )
    pending = []
    for p in rows:
        if p.status != "Successful":
            continue
        available = p.amount - sum(
            a.amount
            for a in rows
            if a.original_id == p.id
            and a.status in ("Refunded", "Reversed", "Pending", "NeedsReconciliation")
        )
        part = min(available, amount)
        if part > 0:
            row = record(
                db,
                r.id,
                "Refund",
                part,
                "Pending",
                f"refund:{r.id}:{key}:{p.id}",
                digest(key),
                p.id,
            )
            pending.append(row.id)
            amount -= part
        if not amount:
            break
    require(amount == 0, "Refund exceeds settled payments.")

    def finish(app):
        settle(app, pending)

    db.info["after"] = finish


def settle(app, ids=None):
    with Session(app.engine, info={"clock": app.clock}) as db:
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
        q = select(PaymentTransaction).where(
            PaymentTransaction.kind == "Refund", PaymentTransaction.status == "Pending"
        )
        if ids is not None:
            q = q.where(PaymentTransaction.id.in_(ids))
        for p in db.scalars(q):
            p.status = "Refunded"
            audit(db, "refund.settled", "PaymentTransaction", p.id, system=True)
        db.commit()
