from __future__ import annotations

import logging
import random
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models.product import Product
from app.models.restock import PendingRestock, RestockStatus
from app.models.transaction import Transaction, TransactionType
from app.schemas.transaction import TransactionCreate
from app.services.demand import get_reorder_metrics
from app.services.inventory import create_transaction

logger = logging.getLogger(__name__)

# Shared with app/seed.py: historical and live-generated days must be drawn
# from the same per-event distribution, or every day the live ticker touches
# will look like a statistical outlier next to the seeded history purely
# because it came from a different generator.
SALE_PROBABILITY = 0.9

# Midpoint of the 5-15 events/product/day range app/seed.py::_events_today
# draws from, used only to estimate a product's true daily depletion (see
# expected_daily_sale_volume) - not a literal per-tick guarantee.
AVG_EVENTS_PER_DAY = 10

# Upper bound of that same range: a hard per-product daily cap on simulated
# sale/adjustment events. Without this, run_simulation_tick's uniform random
# product choice has no relationship to product count or tick interval - at
# the default 15s interval, a ~90-product catalog implies ~60 touches/product/
# day on average, several times the realistic range, which runs
# avg_daily_usage away for whichever products get over-selected. That
# inflates their dynamic reorder point until it's higher than any real
# restock, which in turn left alerts permanently stuck unable to resolve.
MAX_EVENTS_PER_PRODUCT_PER_DAY = 15


def sample_sale_qty(product: Product) -> int:
    """Per-event sale size, loosely scaled to the product's own operating buffer."""
    return random.randint(1, max(1, int(product.reorder_threshold * 0.15)))


def sample_adjustment_qty() -> int:
    return random.choice([-5, -3, 3, 5])


def expected_daily_sale_volume(product: Product) -> float:
    """Estimate of a product's real daily depletion under sample_sale_qty,
    fired ~AVG_EVENTS_PER_DAY times/day at SALE_PROBABILITY.

    app/seed.py uses this (rather than the coarse velocity tier it assigns
    products at creation time) to trigger and size historical restocks,
    since the tier only shapes reorder_threshold indirectly and can be off
    from what the shared per-event sampler actually generates by several
    times over - sizing restocks off the tier left most products stocking
    out while their order was still in transit.
    """
    max_per_event = max(1, int(product.reorder_threshold * 0.15))
    avg_qty_per_event = (1 + max_per_event) / 2
    return AVG_EVENTS_PER_DAY * SALE_PROBABILITY * avg_qty_per_event


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def restock_delay(lead_time_days: float) -> timedelta:
    """Real wall-clock delay standing in for a product's lead_time_days.

    lead_time_days itself is never touched - it stays the real business
    figure for reorder-point math (app/services/demand.py) and anything
    displayed to the user. This only compresses how long a queued restock's
    receipt actually takes to fire, so the simulation doesn't require
    waiting the literal number of real days for a restock to land.
    """
    return timedelta(seconds=lead_time_days * settings.simulation_time_scale_seconds)


def fulfill_due_restocks(db: Session) -> int:
    """Post a RECEIPT for every pending restock whose lead time has elapsed."""
    now = _utcnow()
    due = (
        db.query(PendingRestock)
        .filter(
            PendingRestock.status == RestockStatus.PENDING,
            PendingRestock.expected_arrival_at <= now,
        )
        .all()
    )

    fulfilled = 0
    for restock in due:
        product = db.query(Product).filter(Product.id == restock.product_id).first()
        if product is None:
            restock.status = RestockStatus.CANCELLED
            continue

        restock.status = RestockStatus.FULFILLED
        restock.fulfilled_at = now
        payload = TransactionCreate(
            product_id=product.id,
            transaction_type=TransactionType.RECEIPT,
            quantity=restock.quantity,
            notes="Restock order fulfilled",
        )
        create_transaction(db, payload)
        fulfilled += 1

    db.commit()
    return fulfilled


def queue_restock_if_needed(db: Session, product: Product) -> Optional[PendingRestock]:
    """Place a restock order once stock reaches the dynamic reorder point and
    none is already in flight.

    Triggers off the same dynamic reorder point (avg_daily_usage * lead_time
    + safety_stock) that app/services/alerts.py and the reorder-recommendation
    endpoint use, rather than the static reorder_threshold field - the two
    were inconsistent, since threshold breach and dynamic-point breach don't
    happen at the same stock level in general. reorder_threshold is still
    stored and shown on product cards, and is used as the trigger only as a
    fallback when there isn't yet enough sales history to compute a
    meaningful dynamic point (avg_daily_usage == 0, at which point the
    dynamic point collapses to just safety_stock and would trigger far too
    late for a brand-new product).
    """
    # Check for an in-flight order first (cheap) before computing metrics
    # (which aggregates recent transactions), so a product with a pending
    # restock skips that work entirely.
    existing = (
        db.query(PendingRestock)
        .filter(PendingRestock.product_id == product.id, PendingRestock.status == RestockStatus.PENDING)
        .first()
    )
    if existing is not None:
        return None

    metrics = get_reorder_metrics(db, product)
    trigger_point = metrics.dynamic_reorder_point if metrics.avg_daily_usage > 0 else product.reorder_threshold
    if product.current_stock > trigger_point:
        return None

    # Fall back to a threshold-based floor when there isn't yet enough sales
    # history for a meaningful suggested_reorder_qty (e.g. a brand-new product).
    quantity = max(
        metrics.suggested_reorder_qty,
        product.reorder_threshold - product.current_stock + product.safety_stock,
        1,
    )

    now = _utcnow()
    restock = PendingRestock(
        product_id=product.id,
        quantity=quantity,
        status=RestockStatus.PENDING,
        ordered_at=now,
        expected_arrival_at=now + restock_delay(product.lead_time_days),
        notes=f"Auto-queued at stock={product.current_stock}, trigger_point={trigger_point:.1f}",
    )
    db.add(restock)
    return restock


def _todays_event_counts(db: Session) -> Dict[int, int]:
    """product_id -> count of simulated SALE/ADJUSTMENT events so far today.
    RECEIPTs aren't counted - they come from the restock cycle, not this
    per-tick event budget."""
    today_start = datetime.combine(_utcnow().date(), datetime.min.time(), tzinfo=timezone.utc)
    rows = (
        db.query(Transaction.product_id, func.count(Transaction.id))
        .filter(
            Transaction.transaction_type.in_([TransactionType.SALE, TransactionType.ADJUSTMENT]),
            Transaction.created_at >= today_start,
        )
        .group_by(Transaction.product_id)
        .all()
    )
    return dict(rows)


def run_simulation_tick() -> None:
    db: Session = SessionLocal()
    try:
        fulfill_due_restocks(db)

        products = db.query(Product).all()
        if not products:
            logger.debug("Simulation tick skipped: no products in database")
            return

        todays_counts = _todays_event_counts(db)
        eligible: List[Product] = [
            p for p in products if todays_counts.get(p.id, 0) < MAX_EVENTS_PER_PRODUCT_PER_DAY
        ]
        if not eligible:
            logger.debug("Simulation tick skipped: every product already at its daily event cap")
            return

        product = random.choice(eligible)

        if random.random() < SALE_PROBABILITY:
            txn_type = TransactionType.SALE
            qty = -sample_sale_qty(product)
            notes = "Simulated sale"
        else:
            txn_type = TransactionType.ADJUSTMENT
            qty = sample_adjustment_qty()
            notes = "Simulated inventory adjustment"

        payload = TransactionCreate(
            product_id=product.id,
            transaction_type=txn_type,
            quantity=qty,
            unit_price=product.unit_cost if txn_type == TransactionType.SALE else None,
            notes=notes,
        )
        create_transaction(db, payload)

        queue_restock_if_needed(db, product)
        db.commit()

        logger.info(
            "Simulation %s for product %s qty=%s at %s",
            txn_type.value,
            product.sku,
            qty,
            _utcnow().isoformat(),
        )
    except Exception:
        db.rollback()
        logger.exception("Simulation tick failed")
    finally:
        db.close()
