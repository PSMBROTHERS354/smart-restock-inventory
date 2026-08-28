from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.transaction import Transaction, TransactionType
from app.schemas.transaction import TransactionCreate
from app.services.alerts import evaluate_product_alerts


def stock_delta(transaction_type: TransactionType, quantity: int) -> int:
    if transaction_type == TransactionType.RECEIPT:
        return abs(quantity)
    if transaction_type == TransactionType.SALE:
        return -abs(quantity)
    return quantity


def apply_stock_change(product: Product, delta: int) -> None:
    product.current_stock = max(0, product.current_stock + delta)


def create_transaction(db: Session, payload: TransactionCreate) -> Transaction:
    product = db.query(Product).filter(Product.id == payload.product_id).first()
    if product is None:
        raise ValueError(f"Product {payload.product_id} not found")

    delta = stock_delta(payload.transaction_type, payload.quantity)
    txn = Transaction(**payload.model_dump())
    db.add(txn)
    apply_stock_change(product, delta)
    db.flush()

    evaluate_product_alerts(db, product)
    db.commit()
    db.refresh(txn)
    return txn
