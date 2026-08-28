from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import settings
from app.models.restock import PendingRestock, RestockStatus
from app.models.transaction import Transaction, TransactionType
from app.services.simulation import fulfill_due_restocks, queue_restock_if_needed, restock_delay


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _seed_flat_sales(db_session: Session, product_id: int, total_qty: float, days: int = 30) -> None:
    """Insert one historical SALE per day, spreading total_qty evenly across
    `days`, without going through create_transaction (so it doesn't also
    mutate current_stock).

    A flat/uniform spread gives a known, winsorization-immune avg_daily_usage
    (zero variance across days means nothing gets clipped) - a single lump
    sale is itself exactly the kind of one-day spike
    compute_avg_daily_usage's winsorizing is designed to dampen, so it no
    longer reliably produces the average its total implies.
    """
    per_day = total_qty / days
    today = _utcnow().date()
    for days_ago in range(days):
        db_session.add(
            Transaction(
                product_id=product_id,
                transaction_type=TransactionType.SALE,
                quantity=-per_day,
                created_at=datetime.combine(today - timedelta(days=days_ago), datetime.min.time(), tzinfo=timezone.utc)
                + timedelta(hours=12),
            )
        )
    db_session.commit()


def test_queue_restock_falls_back_to_static_threshold_when_no_sales_history(
    db_session: Session, product
) -> None:
    # product fixture: reorder_threshold=20, safety_stock=10, lead_time_days=5,
    # no sales history -> avg_daily_usage=0, so the dynamic reorder point
    # would collapse to just safety_stock (10). The trigger falls back to
    # the static reorder_threshold (20) instead, which 15 is still below.
    product.current_stock = 15
    db_session.commit()

    restock = queue_restock_if_needed(db_session, product)
    db_session.commit()

    assert restock is not None
    assert restock.status == RestockStatus.PENDING
    assert restock.quantity > 0
    # Arrival is compressed via restock_delay (lead_time_days * SIMULATION_TIME_SCALE_SECONDS),
    # not a literal lead_time_days-out wall-clock date.
    expected_arrival = restock.ordered_at + restock_delay(product.lead_time_days)
    assert abs((restock.expected_arrival_at - expected_arrival).total_seconds()) < 1


def test_restock_delay_scales_lead_time_days_by_time_scale_seconds() -> None:
    assert restock_delay(5.0) == timedelta(seconds=5.0 * settings.simulation_time_scale_seconds)
    assert restock_delay(0) == timedelta(0)


def test_queue_restock_triggers_off_dynamic_point_above_static_threshold(db_session: Session, product) -> None:
    # product fixture: reorder_threshold=20, safety_stock=10, lead_time_days=5.
    # 300 units sold over the 30-day lookback -> avg_daily_usage=10 ->
    # dynamic_reorder_point = 10*5 + 10 = 60, well above the static
    # threshold of 20. Stock at 40 is above the static threshold (so the
    # old threshold-only trigger would NOT have fired) but below the
    # dynamic point, so this should still trigger under the new logic.
    _seed_flat_sales(db_session, product.id, total_qty=300)
    product.current_stock = 40
    db_session.commit()

    restock = queue_restock_if_needed(db_session, product)
    db_session.commit()

    assert restock is not None
    assert restock.status == RestockStatus.PENDING


def test_queue_restock_does_nothing_when_above_dynamic_point_with_history(db_session: Session, product) -> None:
    # Same sales history as above (dynamic_reorder_point=60), but stock at
    # 100 is comfortably above both the static threshold and the dynamic
    # point, so nothing should be queued.
    _seed_flat_sales(db_session, product.id, total_qty=300)
    product.current_stock = 100
    db_session.commit()

    restock = queue_restock_if_needed(db_session, product)

    assert restock is None
    assert db_session.query(PendingRestock).count() == 0


def test_queue_restock_does_nothing_when_above_static_threshold_and_no_history(
    db_session: Session, product
) -> None:
    # No sales history -> falls back to the static reorder_threshold (20).
    # product fixture default current_stock=100 is well above it.
    restock = queue_restock_if_needed(db_session, product)

    assert restock is None
    assert db_session.query(PendingRestock).count() == 0


def test_queue_restock_does_not_duplicate_when_one_already_pending(db_session: Session, product) -> None:
    product.current_stock = 15
    db_session.commit()

    first = queue_restock_if_needed(db_session, product)
    db_session.commit()
    assert first is not None

    second = queue_restock_if_needed(db_session, product)
    db_session.commit()

    assert second is None
    assert db_session.query(PendingRestock).filter(PendingRestock.status == RestockStatus.PENDING).count() == 1


def test_fulfill_due_restocks_posts_receipt_and_updates_stock(db_session: Session, product) -> None:
    product.current_stock = 15
    db_session.add(
        PendingRestock(
            product_id=product.id,
            quantity=50,
            status=RestockStatus.PENDING,
            expected_arrival_at=_utcnow() - timedelta(hours=1),
        )
    )
    db_session.commit()

    fulfilled_count = fulfill_due_restocks(db_session)

    assert fulfilled_count == 1
    db_session.refresh(product)
    assert product.current_stock == 65

    restock = db_session.query(PendingRestock).filter(PendingRestock.product_id == product.id).first()
    assert restock.status == RestockStatus.FULFILLED
    assert restock.fulfilled_at is not None

    receipts = (
        db_session.query(Transaction)
        .filter(Transaction.product_id == product.id, Transaction.transaction_type == TransactionType.RECEIPT)
        .all()
    )
    assert len(receipts) == 1
    assert receipts[0].quantity == 50


def test_fulfill_due_restocks_ignores_orders_not_yet_arrived(db_session: Session, product) -> None:
    product.current_stock = 15
    db_session.add(
        PendingRestock(
            product_id=product.id,
            quantity=50,
            status=RestockStatus.PENDING,
            expected_arrival_at=_utcnow() + timedelta(days=2),
        )
    )
    db_session.commit()

    fulfilled_count = fulfill_due_restocks(db_session)

    assert fulfilled_count == 0
    db_session.refresh(product)
    assert product.current_stock == 15

    restock = db_session.query(PendingRestock).filter(PendingRestock.product_id == product.id).first()
    assert restock.status == RestockStatus.PENDING


def test_restocks_endpoint_returns_pending_with_progress(
    client: TestClient, db_session: Session, product
) -> None:
    # Regression test for a naive-vs-aware datetime crash: SQLite hands back
    # naive datetimes for DateTime(timezone=True) columns on read, and the
    # progress_pct calculation in app/routers/restocks.py used to subtract
    # those directly against an aware datetime.now(timezone.utc), raising
    # TypeError. See _aware() in that module.
    ordered_at = _utcnow() - timedelta(days=2)
    expected_arrival_at = ordered_at + timedelta(days=4)  # 4-day span, 2 elapsed -> ~50%
    db_session.add(
        PendingRestock(
            product_id=product.id,
            quantity=40,
            status=RestockStatus.PENDING,
            ordered_at=ordered_at,
            expected_arrival_at=expected_arrival_at,
        )
    )
    db_session.commit()

    response = client.get("/restocks", params={"status": "pending"})

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    restock = body[0]
    assert restock["sku"] == product.sku
    assert restock["product_name"] == product.name
    assert restock["quantity"] == 40
    assert 40 <= restock["progress_pct"] <= 60


def test_restocks_endpoint_filters_by_status(client: TestClient, db_session: Session, product) -> None:
    db_session.add(
        PendingRestock(
            product_id=product.id,
            quantity=10,
            status=RestockStatus.FULFILLED,
            ordered_at=_utcnow() - timedelta(days=5),
            expected_arrival_at=_utcnow() - timedelta(days=1),
            fulfilled_at=_utcnow() - timedelta(days=1),
        )
    )
    db_session.commit()

    pending_response = client.get("/restocks", params={"status": "pending"})
    assert pending_response.status_code == 200
    assert pending_response.json() == []

    fulfilled_response = client.get("/restocks", params={"status": "fulfilled"})
    assert fulfilled_response.status_code == 200
    fulfilled_body = fulfilled_response.json()
    assert len(fulfilled_body) == 1
    assert fulfilled_body[0]["status"] == "fulfilled"
    assert fulfilled_body[0]["progress_pct"] == 100.0
