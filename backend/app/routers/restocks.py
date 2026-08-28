from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.restock import PendingRestock, RestockStatus
from app.schemas.restock import PendingRestockRead

router = APIRouter(prefix="/restocks", tags=["restocks"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    # SQLite hands back naive datetimes even for DateTime(timezone=True)
    # columns; the values are always stored/written as UTC, so treat a
    # naive value as UTC rather than the local zone.
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _progress_pct(restock: PendingRestock) -> float:
    ordered_at = _aware(restock.ordered_at)
    expected_arrival_at = _aware(restock.expected_arrival_at)
    total = (expected_arrival_at - ordered_at).total_seconds()
    if total <= 0:
        return 100.0
    elapsed = (_utcnow() - ordered_at).total_seconds()
    return max(0.0, min(100.0, (elapsed / total) * 100))


def _to_read(restock: PendingRestock) -> PendingRestockRead:
    data = {c.name: getattr(restock, c.name) for c in restock.__table__.columns}
    data["sku"] = restock.product.sku
    data["product_name"] = restock.product.name
    data["lead_time_days"] = restock.product.lead_time_days
    data["progress_pct"] = round(_progress_pct(restock), 1)
    return PendingRestockRead.model_validate(data)


@router.get("", response_model=List[PendingRestockRead])
def list_restocks(
    status_filter: Optional[RestockStatus] = Query(RestockStatus.PENDING, alias="status"),
    db: Session = Depends(get_db),
) -> List[PendingRestockRead]:
    query = db.query(PendingRestock).options(joinedload(PendingRestock.product))
    if status_filter is not None:
        query = query.filter(PendingRestock.status == status_filter)
    restocks = query.order_by(PendingRestock.expected_arrival_at).all()
    return [_to_read(r) for r in restocks]
