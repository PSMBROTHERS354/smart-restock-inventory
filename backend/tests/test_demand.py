from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.transaction import Transaction, TransactionType
from app.services.demand import compute_avg_daily_usage


def _seed_daily_sales(db_session: Session, product_id: int, days_ago_to_qty: dict) -> None:
    today = datetime.now(timezone.utc).date()
    for days_ago, qty in days_ago_to_qty.items():
        db_session.add(
            Transaction(
                product_id=product_id,
                transaction_type=TransactionType.SALE,
                quantity=-qty,
                created_at=datetime.combine(today - timedelta(days=days_ago), datetime.min.time(), tzinfo=timezone.utc)
                + timedelta(hours=12),
            )
        )
    db_session.commit()


def _make_roomy_product(db_session: Session, supplier) -> Product:
    """A product with a threshold generous enough that the
    MAX_DYNAMIC_POINT_THRESHOLD_MULTIPLE ceiling never engages for the
    values used in these tests - isolates winsorization behavior from the
    separate hard-ceiling protection."""
    product = Product(
        sku="ROOMY-001",
        name="Roomy Widget",
        category="Widgets",
        unit_cost=5.0,
        supplier_id=supplier.id,
        lead_time_days=5.0,
        current_stock=2000,
        reorder_threshold=1000,
        safety_stock=10,
        target_coverage_days=10,
    )
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)
    return product


def test_avg_daily_usage_is_zero_with_no_sales_history(db_session: Session, product) -> None:
    assert compute_avg_daily_usage(db_session, product) == 0.0


def test_avg_daily_usage_flat_history_is_exact(db_session: Session, product) -> None:
    # Uniform values have zero variance, so winsorizing is a no-op, and
    # 10/day is well under this fixture's ceiling (threshold=20, lead=5,
    # safety=10 -> max dynamic component (4*20-10)/5 = 14/day).
    _seed_daily_sales(db_session, product.id, {d: 10.0 for d in range(30)})
    assert compute_avg_daily_usage(db_session, product) == 10.0


def test_avg_daily_usage_winsorizes_a_single_spike_day(db_session: Session, supplier) -> None:
    # 29 days flat at 10, one day spiked to 300 - a lump this extreme should
    # get winsorized down rather than dragging the 30-day average way up.
    # Uses a roomy product so the separate hard ceiling doesn't also engage,
    # isolating winsorizing's own behavior.
    product = _make_roomy_product(db_session, supplier)
    days = {d: 10.0 for d in range(1, 30)}
    days[0] = 300.0
    _seed_daily_sales(db_session, product.id, days)

    avg = compute_avg_daily_usage(db_session, product)

    naive_avg = (29 * 10.0 + 300.0) / 30
    assert avg < naive_avg
    # Still pulled up somewhat by the spike (it's not fully discarded), but
    # nowhere near the raw mean.
    assert 10.0 < avg < naive_avg


def test_avg_daily_usage_winsorizing_does_not_clip_sustained_uniform_demand(
    db_session: Session, supplier
) -> None:
    # A genuinely elevated but uniform 30-day pattern (every day close to
    # the mean) has little room to be clipped by winsorizing alone - it only
    # dampens isolated spikes, not a sustained elevated baseline. Uses a
    # roomy product so the separate hard ceiling (which *does* catch a
    # sustained elevated pattern - see test_demand_ceiling.py) doesn't also
    # engage here.
    product = _make_roomy_product(db_session, supplier)
    _seed_daily_sales(db_session, product.id, {d: 90.0 for d in range(30)})
    assert compute_avg_daily_usage(db_session, product) == 90.0


def test_avg_daily_usage_clips_multiple_spikes_independently(db_session: Session, supplier) -> None:
    product = _make_roomy_product(db_session, supplier)
    days = {d: 5.0 for d in range(1, 28)}
    days[0] = 250.0
    days[15] = 250.0
    _seed_daily_sales(db_session, product.id, days)

    avg = compute_avg_daily_usage(db_session, product)

    naive_avg = (27 * 5.0 + 2 * 250.0) / 30
    assert avg < naive_avg
