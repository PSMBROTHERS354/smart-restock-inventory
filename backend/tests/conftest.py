from __future__ import annotations

from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    # Deliberately not used as a context manager: entering it as one runs the
    # app's lifespan, which starts the APScheduler simulation job against the
    # *real* inventory.db (see app/services/simulation.py, app/main.py). Tests
    # only need request/response handling, not startup/shutdown events.
    def _override_get_db() -> Generator[Session, None, None]:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def supplier(db_session: Session) -> "Supplier":  # noqa: F821
    from app.models.supplier import Supplier

    supplier = Supplier(name="Acme Supply Co", contact_email="orders@acme.test", average_lead_time_days=5.0)
    db_session.add(supplier)
    db_session.commit()
    db_session.refresh(supplier)
    return supplier


@pytest.fixture()
def product(db_session: Session, supplier: "Supplier") -> "Product":  # noqa: F821
    from app.models.product import Product

    product = Product(
        sku="WIDGET-001",
        name="Widget",
        category="Widgets",
        unit_cost=9.99,
        supplier_id=supplier.id,
        lead_time_days=5.0,
        current_stock=100,
        reorder_threshold=20,
        safety_stock=10,
        target_coverage_days=10,
    )
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)
    return product
