from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.models.restock import RestockStatus


class PendingRestockRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    sku: str
    product_name: str
    quantity: int
    status: RestockStatus
    ordered_at: datetime
    expected_arrival_at: datetime
    fulfilled_at: Optional[datetime]
    lead_time_days: float
    progress_pct: float
