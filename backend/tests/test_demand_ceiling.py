from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.transaction import Transaction, TransactionType
from app.services.demand import MAX_DYNAMIC_POINT_THRESHOLD_MULTIPLE, compute_avg_daily_usage


def _seed_flat_daily_sales(db_session: Session, product_id: int, qty_per_day: float, days: int = 30) -> None:
    today = datetime.now(timezone.utc).date()
    for days_ago in range(days):
        db_session.add(
            Transaction(
                product_id=product_id,
                transaction_type=TransactionType.SALE,
                quantity=-qty_per_day,
                created_at=datetime.combine(today - timedelta(days=days_ago), datetime.min.time(), tzinfo=timezone.utc)
                + timedelta(hours=12),
            )
        )
    db_session.commit()


def test_sustained_high_demand_is_capped_relative_to_static_threshold(db_session: Session, product) -> None:
    # product fixture: reorder_threshold=20, safety_stock=10, lead_time_days=5
    # -> max dynamic component = 4*20 - 10 = 70, cap = 70/5 = 14/day.
    # A sustained (not spiky - winsorizing wouldn't touch this) 90/day
    # pattern, like a product touched disproportionately often by the
    # simulation ticker, must still come out capped rather than reported
    # (and acted on) at face value.
    _seed_flat_daily_sales(db_session, product.id, qty_per_day=90.0)

    avg = compute_avg_daily_usage(db_session, product)

    assert avg == 14.0
    dynamic_reorder_point = avg * product.lead_time_days + product.safety_stock
    assert dynamic_reorder_point == MAX_DYNAMIC_POINT_THRESHOLD_MULTIPLE * product.reorder_threshold


def test_normal_demand_relative_to_threshold_is_unaffected_by_ceiling(db_session: Session, product) -> None:
    # 10/day against this fixture's threshold=20 implies a dynamic reorder
    # point of 10*5+10=60 (3x threshold) - comfortably under the 4x ceiling,
    # so the ceiling must not touch an ordinary, expected reorder-point
    # relationship.
    _seed_flat_daily_sales(db_session, product.id, qty_per_day=10.0)
    assert compute_avg_daily_usage(db_session, product) == 10.0


def test_ceiling_scales_with_each_products_own_threshold(db_session: Session, product) -> None:
    # Same 90/day pattern, but on a product with a much larger threshold -
    # the cap should scale up accordingly rather than being a flat number.
    product.reorder_threshold = 200
    product.safety_stock = 10
    product.lead_time_days = 5.0
    db_session.commit()

    _seed_flat_daily_sales(db_session, product.id, qty_per_day=90.0)

    avg = compute_avg_daily_usage(db_session, product)

    # max dynamic component = 4*200-10 = 790, cap = 790/5 = 158/day - above
    # 90, so this product's genuinely high (but proportionate) demand passes
    # through untouched.
    assert avg == 90.0
