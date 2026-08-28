from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.services.simulation import run_simulation_tick

router = APIRouter(prefix="/simulation", tags=["simulation"])


@router.post("/tick")
def trigger_simulation_tick() -> dict:
    run_simulation_tick()
    return {"status": "ok", "message": "Simulation tick executed"}


@router.get("/status")
def simulation_status(db: Session = Depends(get_db)) -> dict:
    from app.models.product import Product
    from app.models.transaction import Transaction

    return {
        "enabled": settings.simulation_enabled,
        "interval_seconds": settings.simulation_interval_seconds,
        "product_count": db.query(Product).count(),
        "transaction_count": db.query(Transaction).count(),
    }
