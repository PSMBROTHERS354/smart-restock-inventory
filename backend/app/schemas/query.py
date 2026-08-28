from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)


class QueryFilters(BaseModel):
    category: Optional[str] = None
    supplier_name: Optional[str] = None
    sku: Optional[str] = None
    needs_reorder: Optional[bool] = None
    max_days_until_stockout: Optional[float] = None
    min_days_until_stockout: Optional[float] = None
    max_current_stock: Optional[int] = None
    min_current_stock: Optional[int] = None
    limit: Optional[int] = Field(default=None, gt=0, le=200)


class QueryMatch(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: int
    sku: str
    name: str
    category: str
    current_stock: int
    reorder_threshold: int
    avg_daily_usage: float
    days_until_stockout: Optional[float]
    needs_reorder: bool
    supplier_name: Optional[str] = None


class QueryResponse(BaseModel):
    question: str
    filters: QueryFilters
    products: List[QueryMatch]
    count: int
    summary: str
    warning: Optional[str] = None
