from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.transaction import TransactionType


class TransactionBase(BaseModel):
    product_id: int
    transaction_type: TransactionType
    quantity: int = Field(..., description="Positive for receipts; negative for sales/adjustments")
    unit_price: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = None


class TransactionCreate(TransactionBase):
    pass


class TransactionRead(TransactionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
