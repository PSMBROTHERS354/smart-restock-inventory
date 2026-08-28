from __future__ import annotations

from fastapi.testclient import TestClient


def _payload(**overrides):
    payload = {
        "sku": "GADGET-001",
        "name": "Gadget",
        "category": "Gadgets",
        "unit_cost": 19.99,
        "lead_time_days": 4.0,
        "current_stock": 50,
        "reorder_threshold": 15,
        "safety_stock": 5,
        "target_coverage_days": 7,
    }
    payload.update(overrides)
    return payload


def test_create_product(client: TestClient, supplier) -> None:
    response = client.post("/products", json=_payload(supplier_id=supplier.id))

    assert response.status_code == 201
    body = response.json()
    assert body["sku"] == "GADGET-001"
    assert body["name"] == "Gadget"
    assert body["current_stock"] == 50
    assert body["id"] is not None


def test_get_product(client: TestClient, product) -> None:
    response = client.get(f"/products/{product.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == product.id
    assert body["sku"] == product.sku


def test_get_product_not_found(client: TestClient) -> None:
    response = client.get("/products/999999")

    assert response.status_code == 404


def test_update_product(client: TestClient, product) -> None:
    response = client.patch(
        f"/products/{product.id}",
        json={"reorder_threshold": 30, "current_stock": 75},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["reorder_threshold"] == 30
    assert body["current_stock"] == 75
    # untouched fields survive a partial update
    assert body["name"] == product.name
    assert body["sku"] == product.sku


def test_update_product_not_found(client: TestClient) -> None:
    response = client.patch("/products/999999", json={"current_stock": 10})

    assert response.status_code == 404


def test_list_products(client: TestClient, product) -> None:
    response = client.get("/products")

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert any(p["id"] == product.id for p in body)


def test_list_products_filters_by_category(client: TestClient, product, supplier) -> None:
    client.post(
        "/products",
        json=_payload(sku="OTHER-001", name="Other", category="Other Category", supplier_id=supplier.id),
    )

    response = client.get("/products", params={"category": product.category})

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["sku"] == product.sku


def test_create_product_duplicate_sku_conflicts(client: TestClient, product, supplier) -> None:
    response = client.post(
        "/products",
        json=_payload(sku=product.sku, name="Duplicate Widget", supplier_id=supplier.id),
    )

    assert response.status_code == 409
