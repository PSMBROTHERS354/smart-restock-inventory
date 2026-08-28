from __future__ import annotations

from fastapi.testclient import TestClient


def test_receipt_increases_current_stock(client: TestClient, product) -> None:
    starting_stock = client.get(f"/products/{product.id}").json()["current_stock"]

    response = client.post(
        "/transactions",
        json={
            "product_id": product.id,
            "transaction_type": "receipt",
            "quantity": 40,
        },
    )

    assert response.status_code == 201
    updated = client.get(f"/products/{product.id}").json()
    assert updated["current_stock"] == starting_stock + 40


def test_sale_decreases_current_stock(client: TestClient, product) -> None:
    starting_stock = client.get(f"/products/{product.id}").json()["current_stock"]

    response = client.post(
        "/transactions",
        json={
            "product_id": product.id,
            "transaction_type": "sale",
            "quantity": 30,
        },
    )

    assert response.status_code == 201
    updated = client.get(f"/products/{product.id}").json()
    assert updated["current_stock"] == starting_stock - 30


def test_sale_with_negative_quantity_still_decreases_stock(client: TestClient, product) -> None:
    # The service normalizes sign via abs() for sales, so a caller sending a
    # negative quantity (matching the schema's documented convention) behaves
    # identically to sending a positive one.
    starting_stock = client.get(f"/products/{product.id}").json()["current_stock"]

    response = client.post(
        "/transactions",
        json={
            "product_id": product.id,
            "transaction_type": "sale",
            "quantity": -30,
        },
    )

    assert response.status_code == 201
    updated = client.get(f"/products/{product.id}").json()
    assert updated["current_stock"] == starting_stock - 30


def test_adjustment_applies_signed_delta_directly(client: TestClient, product) -> None:
    starting_stock = client.get(f"/products/{product.id}").json()["current_stock"]

    response = client.post(
        "/transactions",
        json={
            "product_id": product.id,
            "transaction_type": "adjustment",
            "quantity": -7,
            "notes": "Damaged units written off",
        },
    )

    assert response.status_code == 201
    updated = client.get(f"/products/{product.id}").json()
    assert updated["current_stock"] == starting_stock - 7


def test_stock_never_goes_negative(client: TestClient, product) -> None:
    starting_stock = client.get(f"/products/{product.id}").json()["current_stock"]

    response = client.post(
        "/transactions",
        json={
            "product_id": product.id,
            "transaction_type": "sale",
            "quantity": starting_stock + 500,
        },
    )

    assert response.status_code == 201
    updated = client.get(f"/products/{product.id}").json()
    assert updated["current_stock"] == 0


def test_transaction_invalid_product_id_returns_404(client: TestClient) -> None:
    response = client.post(
        "/transactions",
        json={
            "product_id": 999999,
            "transaction_type": "sale",
            "quantity": 5,
        },
    )

    assert response.status_code == 404


def test_get_transaction_not_found(client: TestClient) -> None:
    response = client.get("/transactions/999999")

    assert response.status_code == 404


def test_list_transactions_filters_by_product(client: TestClient, product) -> None:
    client.post(
        "/transactions",
        json={"product_id": product.id, "transaction_type": "receipt", "quantity": 10},
    )

    response = client.get("/transactions", params={"product_id": product.id})

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["product_id"] == product.id
