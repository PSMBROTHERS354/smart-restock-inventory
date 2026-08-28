import enum
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Enum, ForeignKey, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import AwareDateTime, Base

if TYPE_CHECKING:
    from app.models.product import Product


class RestockStatus(str, enum.Enum):
    PENDING = "pending"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"


class PendingRestock(Base):
    """A restock order placed by the simulation when a product's stock trends
    low. Tracked separately from Transaction so a product can't have more than
    one restock in flight at once, and so the receipt only posts once
    lead_time_days has actually elapsed."""

    __tablename__ = "pending_restocks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[RestockStatus] = mapped_column(
        Enum(RestockStatus), nullable=False, default=RestockStatus.PENDING, index=True
    )
    ordered_at: Mapped[datetime] = mapped_column(
        AwareDateTime(), server_default=func.now(), nullable=False
    )
    expected_arrival_at: Mapped[datetime] = mapped_column(AwareDateTime(), nullable=False, index=True)
    fulfilled_at: Mapped[Optional[datetime]] = mapped_column(AwareDateTime(), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    product: Mapped["Product"] = relationship()
