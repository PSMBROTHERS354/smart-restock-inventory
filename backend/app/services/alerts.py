from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.models.alert import Alert, AlertSeverity, AlertStatus, AlertType
from app.models.product import Product
from app.services.demand import (
    compute_avg_daily_usage,
    compute_days_until_stockout,
    compute_reorder_point,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _build_explanation(
    product: Product,
    avg_daily: float,
    reorder_point: float,
    days_left: float | None,
) -> str:
    parts = [
        f"Stock at {product.current_stock}, static threshold is {product.reorder_threshold}, "
        f"dynamic reorder point is {reorder_point:.0f}.",
    ]
    if avg_daily > 0:
        parts.append(f"Consuming ~{avg_daily:.1f}/day.")
    if days_left is not None:
        parts.append(f"Will stock out in ~{days_left:.1f} days at current rate.")
    return " ".join(parts)


def _resolve_if_healthy(product: Product, alert: Alert) -> bool:
    """Resolve `alert` in place if stock has recovered above the static
    reorder_threshold. Returns True if it was resolved.

    Deliberately checks the static threshold alone, not the dynamic reorder
    point (a more demand-aware signal used elsewhere for reorder sizing and
    restock triggering): if avg_daily_usage runs unrealistically high (e.g.
    simulation activity concentrated on one product), the dynamic point can
    balloon past any real restock size, and requiring it here too would
    leave the alert permanently stuck open. The static threshold is the
    simple, stable "is this a healthy stock level" ceiling.
    """
    if product.current_stock > product.reorder_threshold:
        alert.status = AlertStatus.RESOLVED
        alert.resolved_at = _utcnow()
        return True
    return False


def _has_recent_alert(
    db: Session,
    product_id: int,
    alert_type: AlertType,
) -> bool:
    cooldown = timedelta(hours=settings.alert_cooldown_hours)
    cutoff = _utcnow() - cooldown
    return (
        db.query(Alert)
        .filter(
            Alert.product_id == product_id,
            Alert.alert_type == alert_type,
            Alert.status == AlertStatus.ACTIVE,
            Alert.triggered_at >= cutoff,
        )
        .first()
        is not None
    )


def _active_alert(db: Session, product_id: int) -> Alert | None:
    return (
        db.query(Alert)
        .filter(
            Alert.product_id == product_id,
            Alert.status == AlertStatus.ACTIVE,
            Alert.alert_type.in_([AlertType.LOW_STOCK, AlertType.STOCKOUT]),
        )
        .first()
    )


def evaluate_product_alerts(db: Session, product: Product) -> Alert | None:
    avg_daily = compute_avg_daily_usage(db, product)
    reorder_point = compute_reorder_point(avg_daily, product.lead_time_days, product.safety_stock)
    days_left = compute_days_until_stockout(product.current_stock, avg_daily)

    # Fetched once and tracked through rather than re-queried after
    # resolving: this session is autoflush=False, so a second query
    # wouldn't see the pending status change and would hand back the same
    # (already-resolved) row to be mutated again below.
    existing = _active_alert(db, product.id)
    if existing is not None and _resolve_if_healthy(product, existing):
        existing = None

    if product.current_stock <= 0:
        alert_type = AlertType.STOCKOUT
        severity = AlertSeverity.CRITICAL
        message = f"STOCKOUT: {product.name} ({product.sku}) has zero inventory."
    elif product.current_stock <= reorder_point or product.current_stock <= product.reorder_threshold:
        alert_type = AlertType.LOW_STOCK
        if days_left is not None and days_left < 2:
            severity = AlertSeverity.CRITICAL
        elif product.current_stock <= product.reorder_threshold:
            severity = AlertSeverity.WARNING
        else:
            severity = AlertSeverity.INFO
        message = (
            f"Low stock: {product.name} ({product.sku}) at {product.current_stock} units."
        )
    else:
        return None

    explanation = _build_explanation(product, avg_daily, reorder_point, days_left)

    # A product should only ever have one active LOW_STOCK/STOCKOUT alert at
    # a time. If one is already open (and wasn't just resolved above),
    # refresh it in place (type, severity, message, explanation) instead of
    # stacking a new row alongside it - otherwise a product that dips from
    # stockout to merely low, or bounces around the threshold, accumulates
    # duplicate alerts that each freeze whatever was true when they fired.
    if existing is not None:
        existing.alert_type = alert_type
        existing.severity = severity
        existing.message = message
        existing.explanation = explanation
        return existing

    if _has_recent_alert(db, product.id, alert_type):
        return None

    alert = Alert(
        product_id=product.id,
        alert_type=alert_type,
        severity=severity,
        status=AlertStatus.ACTIVE,
        message=message,
        explanation=explanation,
        triggered_at=_utcnow(),
    )
    db.add(alert)
    return alert
