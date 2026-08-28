from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import AwareDateTime, Base

if TYPE_CHECKING:
    from app.models.alert import Alert
    from app.models.supplier import Supplier
    from app.models.transaction import Transaction


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), nullable=False, index=True)
    lead_time_days: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)
    current_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reorder_threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    safety_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    target_coverage_days: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    created_at: Mapped[datetime] = mapped_column(
        AwareDateTime(), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        AwareDateTime(),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    supplier: Mapped["Supplier"] = relationship(back_populates="products")
    transactions: Mapped[List["Transaction"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )
    alerts: Mapped[List["Alert"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )

    @property
    def supplier_name(self) -> Optional[str]:
        return self.supplier.name if self.supplier else None
