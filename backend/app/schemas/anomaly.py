from __future__ import annotations

from datetime import date
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class AnomalyDayRead(BaseModel):
    day: date
    quantity: float
    expected_mean: float
    std_dev: float
    z_score: Optional[float]
    anomaly_type: str
    explanation: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class AnomalyList(BaseModel):
    product_id: int
    sku: str
    lookback_days: int
    anomalies: List[AnomalyDayRead]
    count: int


class ProductAnomalySummary(BaseModel):
    product_id: int
    sku: str
    name: str
    category: str
    anomalies: List[AnomalyDayRead]
    count: int


class AllAnomaliesResponse(BaseModel):
    items: List[ProductAnomalySummary]
    count: int
