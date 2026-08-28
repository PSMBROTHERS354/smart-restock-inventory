from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.alert import AlertSeverity, AlertStatus, AlertType


class AlertBase(BaseModel):
    product_id: int
    alert_type: AlertType
    severity: AlertSeverity
    message: str = Field(..., min_length=1)
    explanation: Optional[str] = None


class AlertCreate(AlertBase):
    status: AlertStatus = AlertStatus.ACTIVE


class AlertUpdate(BaseModel):
    status: Optional[AlertStatus] = None
    explanation: Optional[str] = None


class AlertRead(AlertBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: AlertStatus
    triggered_at: datetime
    resolved_at: Optional[datetime]
    created_at: datetime
