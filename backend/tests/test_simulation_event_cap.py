from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.transaction import Transaction, TransactionType
from app.services.simulation import MAX_EVENTS_PER_PRODUCT_PER_DAY, _todays_event_counts


def test_max_events_per_product_per_day_matches_seed_upper_bound() -> None:
    # app/seed.py::_events_today draws random.randint(5, 15) - this cap must
    # match that upper bound, or historical and live-generated days drift
    # apart again (the exact bug this cap was added to prevent).
    assert MAX_EVENTS_PER_PRODUCT_PER_DAY == 15


def test_todays_event_counts_counts_sale_and_adjustment_not_receipt(db_session: Session, product) -> None:
    today_noon = datetime.now(timezone.utc).replace(hour=12, minute=0, second=0, microsecond=0)
    for txn_type, qty in [
        (TransactionType.SALE, -1),
        (TransactionType.SALE, -1),
        (TransactionType.ADJUSTMENT, 3),
        (TransactionType.RECEIPT, 50),
    ]:
        db_session.add(
            Transaction(
                product_id=product.id,
                transaction_type=txn_type,
                quantity=qty,
                created_at=today_noon,
            )
        )
    db_session.commit()

    counts = _todays_event_counts(db_session)

    # 2 sales + 1 adjustment counted; the receipt is excluded since restocks
    # are governed by the separate restock cycle, not this event budget.
    assert counts.get(product.id) == 3


def test_todays_event_counts_ignores_prior_days(db_session: Session, product) -> None:
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)
    db_session.add(
        Transaction(
            product_id=product.id,
            transaction_type=TransactionType.SALE,
            quantity=-1,
            created_at=yesterday,
        )
    )
    db_session.commit()

    counts = _todays_event_counts(db_session)

    assert counts.get(product.id, 0) == 0


def test_todays_event_counts_empty_when_no_transactions(db_session: Session, product) -> None:
    assert _todays_event_counts(db_session) == {}
