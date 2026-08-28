from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.transaction import Transaction, TransactionType


def _make_product(client: TestClient, supplier_id: int, **overrides) -> dict:
    payload = {
        "sku": "REORDER-001",
        "name": "Reorder Widget",
        "category": "Widgets",
        "unit_cost": 5.0,
        "supplier_id": supplier_id,
        "lead_time_days": 5.0,
        "current_stock": 320,
        "reorder_threshold": 20,
        "safety_stock": 10,
        "target_coverage_days": 10,
    }
    payload.update(overrides)
    response = client.post("/products", json=payload)
    assert response.status_code == 201
    return response.json()


def test_reorder_recommendation_matches_known_usage_and_lead_time(
    client: TestClient, db_session: Session, supplier
) -> None:
    prod = _make_product(client, supplier.id)

    # Spread 300 units evenly across the 30-day lookback (10/day flat), then
    # set stock to 20 directly. A flat spread gives a known, exact
    # avg_daily_usage immune to compute_avg_daily_usage's winsorizing (zero
    # variance across days means nothing gets clipped) - a single lump sale
    # would itself be exactly the kind of one-day spike winsorizing is
    # designed to dampen, so it no longer reliably produces the average its
    # total implies.
    today = datetime.now(timezone.utc).date()
    for days_ago in range(30):
        db_session.add(
            Transaction(
                product_id=prod["id"],
                transaction_type=TransactionType.SALE,
                quantity=-10,
                created_at=datetime.combine(today - timedelta(days=days_ago), datetime.min.time(), tzinfo=timezone.utc)
                + timedelta(hours=12),
            )
        )
    product = db_session.query(Product).filter(Product.id == prod["id"]).first()
    product.current_stock = 20
    db_session.commit()

    assert client.get(f"/products/{prod['id']}").json()["current_stock"] == 20

    response = client.get(f"/products/{prod['id']}/reorder")
    assert response.status_code == 200
    metrics = response.json()

    # avg_daily_usage = 300 / 30 lookback days = 10.0
    assert metrics["avg_daily_usage"] == 10.0
    # dynamic_reorder_point = avg_daily_usage * lead_time_days + safety_stock = 10*5 + 10
    assert metrics["dynamic_reorder_point"] == 60.0
    # current_stock (20) <= dynamic_reorder_point (60) -> reorder needed
    assert metrics["needs_reorder"] is True
    # suggested_qty = avg_daily_usage * target_coverage_days - current_stock = 10*10 - 20
    assert metrics["suggested_reorder_qty"] == 80
    # days_until_stockout = current_stock / avg_daily_usage = 20 / 10
    assert metrics["days_until_stockout"] == 2.0
    assert metrics["reasoning"]
    assert metrics["category"] == "Widgets"
    assert metrics["supplier_name"] == supplier.name


def test_reorder_recommendation_with_no_sales_history(client: TestClient, supplier) -> None:
    prod = _make_product(client, supplier.id, sku="NOSALES-001", current_stock=100)

    response = client.get(f"/products/{prod['id']}/reorder")
    assert response.status_code == 200
    metrics = response.json()

    assert metrics["avg_daily_usage"] == 0.0
    # With no demand signal, only the static threshold can trigger a reorder.
    assert metrics["needs_reorder"] is False
    assert metrics["days_until_stockout"] is None
    assert "Insufficient sales history" in metrics["reasoning"]


def test_reorder_recommendations_list_only_needed_by_default(client: TestClient, supplier) -> None:
    healthy = _make_product(
        client, supplier.id, sku="HEALTHY-001", name="Healthy Item", current_stock=500, reorder_threshold=10
    )
    needy = _make_product(
        client, supplier.id, sku="NEEDY-001", name="Needy Item", current_stock=5, reorder_threshold=20
    )

    response = client.get("/products/reorder-recommendations")
    assert response.status_code == 200
    body = response.json()

    skus = {item["sku"] for item in body["items"]}
    assert needy["sku"] in skus
    assert healthy["sku"] not in skus
    assert body["count"] == len(body["items"])


def test_reorder_recommendations_include_all_when_not_filtered(client: TestClient, supplier) -> None:
    _make_product(client, supplier.id, sku="HEALTHY-002", current_stock=500, reorder_threshold=10)
    _make_product(client, supplier.id, sku="NEEDY-002", current_stock=5, reorder_threshold=20)

    response = client.get("/products/reorder-recommendations", params={"only_needed": False})
    assert response.status_code == 200
    body = response.json()

    skus = {item["sku"] for item in body["items"]}
    assert {"HEALTHY-002", "NEEDY-002"}.issubset(skus)


def test_reorder_metrics_not_found(client: TestClient) -> None:
    response = client.get("/products/999999/reorder")
    assert response.status_code == 404
