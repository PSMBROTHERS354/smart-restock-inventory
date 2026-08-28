from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.product import Product
from app.models.supplier import Supplier
from app.schemas.supplier import SupplierRead

router = APIRouter(prefix="/suppliers", tags=["suppliers"])


def _with_product_count(db: Session, supplier: Supplier) -> SupplierRead:
    count = db.query(func.count(Product.id)).filter(Product.supplier_id == supplier.id).scalar()
    data = {c.name: getattr(supplier, c.name) for c in supplier.__table__.columns}
    data["product_count"] = count or 0
    return SupplierRead.model_validate(data)


@router.get("", response_model=List[SupplierRead])
def list_suppliers(db: Session = Depends(get_db)) -> List[SupplierRead]:
    suppliers = db.query(Supplier).order_by(Supplier.name).all()
    return [_with_product_count(db, s) for s in suppliers]


@router.get("/{supplier_id}", response_model=SupplierRead)
def get_supplier(supplier_id: int, db: Session = Depends(get_db)) -> SupplierRead:
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if supplier is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")
    return _with_product_count(db, supplier)
