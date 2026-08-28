from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ProductBase(BaseModel):
    sku: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=255)
    category: str = Field(..., min_length=1, max_length=128)
    unit_cost: float = Field(..., ge=0)
    supplier_id: int
    lead_time_days: float = Field(default=5.0, gt=0)
    current_stock: int = Field(default=0, ge=0)
    reorder_threshold: int = Field(default=10, ge=0)
    safety_stock: int = Field(default=5, ge=0)
    target_coverage_days: int = Field(default=10, gt=0)


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    sku: Optional[str] = Field(default=None, min_length=1, max_length=64)
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    category: Optional[str] = Field(default=None, min_length=1, max_length=128)
    unit_cost: Optional[float] = Field(default=None, ge=0)
    supplier_id: Optional[int] = None
    lead_time_days: Optional[float] = Field(default=None, gt=0)
    current_stock: Optional[int] = Field(default=None, ge=0)
    reorder_threshold: Optional[int] = Field(default=None, ge=0)
    safety_stock: Optional[int] = Field(default=None, ge=0)
    target_coverage_days: Optional[int] = Field(default=None, gt=0)


class ProductRead(ProductBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
    supplier_name: Optional[str] = None
