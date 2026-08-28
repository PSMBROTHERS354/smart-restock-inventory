from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from app.schemas.anomaly import AnomalyDayRead


class ReorderMetricsRead(BaseModel):
    product_id: int
    sku: str
    name: str
    category: str
    supplier_name: Optional[str] = None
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
    anomalies: List[AnomalyDayRead]

    model_config = ConfigDict(from_attributes=True)


class ReorderRecommendationList(BaseModel):
    items: List[ReorderMetricsRead]
    count: int
