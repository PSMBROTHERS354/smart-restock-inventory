from __future__ import annotations

import logging
import statistics
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.config import settings
from app.models.product import Product
from app.models.transaction import Transaction, TransactionType
from app.services.llm_client import chat_completion

logger = logging.getLogger(__name__)

ANOMALY_Z_THRESHOLD = 2.0


@dataclass
class AnomalyDay:
    day: date
    quantity: float
    expected_mean: float
    std_dev: float
    z_score: Optional[float]
    anomaly_type: str  # "spike" | "drop_to_zero"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _daily_sale_totals(db: Session, product_id: int, start: date, end: date) -> Dict[date, float]:
    start_dt = datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc)
    end_dt = datetime.combine(end, datetime.min.time(), tzinfo=timezone.utc) + timedelta(days=1)

    rows = (
        db.query(Transaction.created_at, Transaction.quantity)
        .filter(
            Transaction.product_id == product_id,
            Transaction.transaction_type == TransactionType.SALE,
            Transaction.created_at >= start_dt,
            Transaction.created_at < end_dt,
        )
        .all()
    )

    totals: Dict[date, float] = {start + timedelta(days=i): 0.0 for i in range((end - start).days + 1)}
    for created_at, quantity in rows:
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        day = created_at.date()
        if day in totals:
            totals[day] += abs(quantity)
    return totals


def get_daily_usage_series(
    db: Session,
    product_id: int,
    lookback_days: Optional[int] = None,
    exclude_today: bool = True,
) -> Dict[date, float]:
    """Daily SALE quantity series over the lookback window.

    By default the current date is excluded: today is still accumulating
    simulation/live transactions, so a partial day isn't comparable to the
    complete historical days it would otherwise be measured against. The start
    of the window stays anchored at `lookback_days` back from today either way;
    excluding today just drops it from the end rather than reaching further
    into the past to backfill the count.
    """
    days = lookback_days or settings.demand_lookback_days
    today = _utcnow().date()
    start = today - timedelta(days=days - 1)
    end = (today - timedelta(days=1)) if exclude_today else today
    return _daily_sale_totals(db, product_id, start, end)


def detect_usage_anomalies(
    db: Session,
    product: Product,
    lookback_days: Optional[int] = None,
    exclude_today: bool = True,
) -> List[AnomalyDay]:
    """Flag days whose sales volume is a statistical outlier over the lookback window.

    Two independent conditions count as an anomaly:
      - a spike: usage > mean + ANOMALY_Z_THRESHOLD * std_dev
      - an unexpected drop to zero: usage == 0 while it's more than
        ANOMALY_Z_THRESHOLD std_devs below an otherwise-established nonzero mean
    A day that's zero because the product simply has sporadic, low-volume sales
    (i.e. zero is within normal variance) is not flagged. Today is excluded from
    the series by default (see get_daily_usage_series) so its still-accumulating
    count can't skew the baseline or itself be falsely flagged.
    """
    totals = get_daily_usage_series(db, product.id, lookback_days, exclude_today=exclude_today)
    values = list(totals.values())
    if len(values) < 2:
        return []

    mean = statistics.mean(values)
    std_dev = statistics.pstdev(values)
    if std_dev == 0:
        return []

    anomalies: List[AnomalyDay] = []
    for day in sorted(totals):
        qty = totals[day]
        z = (qty - mean) / std_dev

        if z > ANOMALY_Z_THRESHOLD:
            anomaly_type = "spike"
        elif qty == 0 and z < -ANOMALY_Z_THRESHOLD:
            anomaly_type = "drop_to_zero"
        else:
            continue

        anomalies.append(
            AnomalyDay(
                day=day,
                quantity=qty,
                expected_mean=round(mean, 2),
                std_dev=round(std_dev, 2),
                z_score=round(z, 2),
                anomaly_type=anomaly_type,
            )
        )

    return anomalies


_EXPLANATION_SYSTEM_PROMPT = (
    "You are an inventory analyst. Given stats describing one unusual day of sales "
    "for a product, write a brief, concrete response in this exact two-part form: "
    "a 1-2 sentence plausible explanation for what caused it, then a short "
    "recommended action starting with 'Recommended: '. For a spike, consider things "
    "like a bulk order, a promotion, or a data entry error, and whether the new level "
    "should be treated as a baseline. For a drop to zero, consider a stocking, listing, "
    "or system issue. Do not hedge with generic disclaimers; commit to the single most "
    "plausible read given the numbers."
)

# In-process cache so repeated page loads/polls of the same still-current
# anomaly don't re-trigger a Groq call every time; keyed on the values that
# define a specific anomaly occurrence.
_explanation_cache: Dict[Tuple[int, str, str, float], str] = {}


def _fallback_explanation(anomaly: AnomalyDay) -> str:
    if anomaly.anomaly_type == "spike":
        return (
            f"Usage on {anomaly.day.isoformat()} ({anomaly.quantity:.0f} units) was well above "
            f"the typical {anomaly.expected_mean:.1f}/day average — possible bulk order or "
            "promotion. Recommended: confirm before treating as new baseline."
        )
    return (
        f"No sales recorded on {anomaly.day.isoformat()} despite a typical "
        f"{anomaly.expected_mean:.1f}/day average — possible stocking or listing issue. "
        "Recommended: worth checking."
    )


def explain_anomaly(product: Product, anomaly: AnomalyDay, use_llm: bool = True) -> str:
    """AI-generated 1-2 sentence explanation + recommended action for one
    detected anomaly, with a cache to avoid redundant Groq calls and a
    deterministic fallback if Groq is unavailable (same pattern as
    app/services/query_agent.py::summarize).

    use_llm=False skips the Groq call entirely and returns the templated
    fallback directly - callers with many anomalies to explain (e.g. the
    GET /products/anomalies/all endpoint) use this to cap how many actually
    hit the network, since a real call per anomaly doesn't scale to a page
    that can have dozens of them flagged at once.
    """
    cache_key = (product.id, anomaly.day.isoformat(), anomaly.anomaly_type, anomaly.quantity)
    cached = _explanation_cache.get(cache_key)
    if cached is not None:
        return cached

    if not use_llm:
        explanation = _fallback_explanation(anomaly)
        _explanation_cache[cache_key] = explanation
        return explanation

    messages = [
        {"role": "system", "content": _EXPLANATION_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Product: {product.name} ({product.sku}), category: {product.category}\n"
                f"Anomaly type: {anomaly.anomaly_type}\n"
                f"Date: {anomaly.day.isoformat()}\n"
                f"Actual quantity sold that day: {anomaly.quantity}\n"
                f"Expected mean: {anomaly.expected_mean}/day, std dev: {anomaly.std_dev}\n"
                f"Z-score: {anomaly.z_score}"
            ),
        },
    ]

    try:
        explanation = chat_completion(messages, temperature=0.4).strip()
        if not explanation:
            explanation = _fallback_explanation(anomaly)
    except Exception:
        logger.exception("Groq anomaly explanation failed")
        explanation = _fallback_explanation(anomaly)

    _explanation_cache[cache_key] = explanation
    return explanation
