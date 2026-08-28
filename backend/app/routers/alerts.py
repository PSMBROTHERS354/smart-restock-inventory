from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.alert import Alert, AlertSeverity, AlertStatus
from app.schemas.alert import AlertRead

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=List[AlertRead])
def list_alerts(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status_filter: Optional[AlertStatus] = Query(None, alias="status"),
    severity: Optional[AlertSeverity] = None,
    active_only: bool = Query(True),
    db: Session = Depends(get_db),
) -> List[Alert]:
    query = db.query(Alert)
    if active_only and status_filter is None:
        query = query.filter(Alert.status == AlertStatus.ACTIVE)
    elif status_filter is not None:
        query = query.filter(Alert.status == status_filter)
    if severity is not None:
        query = query.filter(Alert.severity == severity)
    return query.order_by(Alert.triggered_at.desc()).offset(skip).limit(limit).all()
