from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.models.product import Product
from app.services.anomaly import ANOMALY_Z_THRESHOLD, AnomalyDay, detect_usage_anomalies, get_daily_usage_series


@dataclass
class ReorderMetrics:
    product_id: int
    sku: str
    name: str
    category: str
    supplier_name: Optional[str]
    current_stock: int
    avg_daily_usage: float
    lead_time_days: float
    safety_stock: int
    reorder_threshold: int
    dynamic_reorder_point: float
    suggested_reorder_qty: int
    days_until_stockout: Optional[float]
    needs_reorder: bool
    reasoning: str
    anomalies: List[AnomalyDay]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# Ceiling on how far avg_daily_usage can push the *dynamic* component of the
# reorder point (avg_daily_usage * lead_time_days) past the product's own
# static reorder_threshold. A demand-aware reorder point running a few times
# past the static threshold is normal and expected (that's the whole point
# of it being demand-aware); this only stops a runaway estimate - e.g. a
# product touched disproportionately by the simulation ticker, or any other
# source of bad history - from pushing the reorder point to a multiple of
# the threshold no realistic restock would ever clear.
MAX_DYNAMIC_POINT_THRESHOLD_MULTIPLE = 4


def compute_avg_daily_usage(
    db: Session,
    product: Product,
    lookback_days: Optional[int] = None,
) -> float:
    """Average daily usage over the lookback window (today included,
    matching this function's historical window semantics -
    app/services/anomaly.py excludes today by default for its own,
    different purpose of not comparing a partial day against complete ones),
    with two layers of protection against a runaway estimate:

    1. Winsorizing: any single day above mean + ANOMALY_Z_THRESHOLD * std_dev
       is clipped down to that ceiling before averaging, using the same
       daily series and threshold the anomaly detector itself uses. Guards
       against an isolated outlier day (a data glitch, a one-off bulk
       order) permanently skewing the average - but a *sustained* elevated
       period has little room to be clipped this way, since every day is
       already close to the mean.
    2. A hard ceiling (see MAX_DYNAMIC_POINT_THRESHOLD_MULTIPLE) on the
       result itself, sized so the dynamic reorder point it produces can
       never exceed a sane multiple of the product's own static threshold -
       this is what catches a sustained elevated period winsorizing can't.
    """
    days = lookback_days or settings.demand_lookback_days
    daily_totals = get_daily_usage_series(db, product.id, lookback_days=days, exclude_today=False)
    values = list(daily_totals.values())
    if not values:
        return 0.0

    std_dev = statistics.pstdev(values)
    if std_dev > 0:
        mean = statistics.mean(values)
        ceiling = mean + (ANOMALY_Z_THRESHOLD * std_dev)
        values = [min(v, ceiling) for v in values]

    avg = sum(values) / days

    max_dynamic_component = (MAX_DYNAMIC_POINT_THRESHOLD_MULTIPLE * product.reorder_threshold) - product.safety_stock
    if max_dynamic_component <= 0 or product.lead_time_days <= 0:
        return avg
    return min(avg, max_dynamic_component / product.lead_time_days)


def compute_reorder_point(avg_daily_usage: float, lead_time_days: float, safety_stock: int) -> float:
    return (avg_daily_usage * lead_time_days) + safety_stock


def compute_suggested_reorder_qty(
    avg_daily_usage: float,
    target_coverage_days: int,
    current_stock: int,
) -> int:
    target = avg_daily_usage * target_coverage_days
    return max(0, int(round(target - current_stock)))


def compute_days_until_stockout(current_stock: int, avg_daily_usage: float) -> Optional[float]:
    if avg_daily_usage <= 0:
        return None
    return round(current_stock / avg_daily_usage, 1)


def get_reorder_metrics(db: Session, product: Product) -> ReorderMetrics:
    avg_daily = compute_avg_daily_usage(db, product)
    dynamic_point = compute_reorder_point(avg_daily, product.lead_time_days, product.safety_stock)
    suggested_qty = compute_suggested_reorder_qty(
        avg_daily, product.target_coverage_days, product.current_stock
    )
    days_left = compute_days_until_stockout(product.current_stock, avg_daily)

    static_breach = product.current_stock <= product.reorder_threshold
    dynamic_breach = product.current_stock <= dynamic_point
    needs_reorder = static_breach or dynamic_breach

    if avg_daily > 0:
        reasoning = (
            f"Based on {avg_daily:.1f} units/day usage and {product.lead_time_days:.0f}-day lead time, "
            f"reorder point is {dynamic_point:.0f} (incl. {product.safety_stock} safety stock). "
        )
        if days_left is not None:
            reasoning += f"At current burn rate, stock lasts ~{days_left:.1f} days. "
        if needs_reorder:
            reasoning += f"Suggested order: {suggested_qty} units to cover {product.target_coverage_days} days."
        else:
            reasoning += "Stock levels are healthy."
    else:
        reasoning = "Insufficient sales history to compute demand rate."

    anomalies = detect_usage_anomalies(db, product)

    return ReorderMetrics(
        product_id=product.id,
        sku=product.sku,
        name=product.name,
        category=product.category,
        supplier_name=product.supplier_name,
        current_stock=product.current_stock,
        avg_daily_usage=round(avg_daily, 2),
        lead_time_days=product.lead_time_days,
        safety_stock=product.safety_stock,
        reorder_threshold=product.reorder_threshold,
        dynamic_reorder_point=round(dynamic_point, 1),
        suggested_reorder_qty=suggested_qty,
        days_until_stockout=days_left,
        needs_reorder=needs_reorder,
        reasoning=reasoning,
        anomalies=anomalies,
    )
