from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.transaction import Transaction, TransactionType
from app.services.anomaly import AnomalyDay, explain_anomaly

# Patched where chat_completion is looked up inside app.services.anomaly, so
# no real Groq API calls are ever made.
PATCH_TARGET = "app.services.anomaly.chat_completion"


def _seed_daily_sales(db_session: Session, product_id: int, quantities: Dict[int, float]) -> None:
    today = datetime.now(timezone.utc).date()
    for days_ago, qty in quantities.items():
        day = today - timedelta(days=days_ago)
        created_at = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=12)
        db_session.add(
            Transaction(
                product_id=product_id,
                transaction_type=TransactionType.SALE,
                quantity=-qty,
                created_at=created_at,
            )
        )
    db_session.commit()


def _spike_anomaly(day_offset: int = 5) -> AnomalyDay:
    return AnomalyDay(
        day=datetime.now(timezone.utc).date() - timedelta(days=day_offset),
        quantity=50.0,
        expected_mean=10.0,
        std_dev=5.0,
        z_score=8.0,
        anomaly_type="spike",
    )


def _drop_anomaly(day_offset: int = 5) -> AnomalyDay:
    return AnomalyDay(
        day=datetime.now(timezone.utc).date() - timedelta(days=day_offset),
        quantity=0.0,
        expected_mean=10.0,
        std_dev=2.0,
        z_score=-5.0,
        anomaly_type="drop_to_zero",
    )


def test_explain_anomaly_returns_groq_text_and_caches(product) -> None:
    anomaly = _spike_anomaly()
    explanation_text = "Likely a bulk order. Recommended: confirm before treating as new baseline."

    with patch(PATCH_TARGET, return_value=explanation_text) as mock_llm:
        first = explain_anomaly(product, anomaly)
        second = explain_anomaly(product, anomaly)

    assert first == explanation_text
    assert second == explanation_text
    assert mock_llm.call_count == 1  # second call served from the in-process cache


def test_explain_anomaly_falls_back_on_groq_failure_for_spike(product) -> None:
    anomaly = _spike_anomaly(day_offset=6)

    with patch(PATCH_TARGET, side_effect=RuntimeError("groq unreachable")):
        explanation = explain_anomaly(product, anomaly)

    assert "bulk order" in explanation.lower()
    assert "recommended:" in explanation.lower()


def test_explain_anomaly_falls_back_on_groq_failure_for_drop(product) -> None:
    anomaly = _drop_anomaly(day_offset=7)

    with patch(PATCH_TARGET, side_effect=RuntimeError("groq unreachable")):
        explanation = explain_anomaly(product, anomaly)

    assert "stocking" in explanation.lower() or "listing" in explanation.lower()
    assert "recommended:" in explanation.lower()


def test_explain_anomaly_falls_back_on_empty_groq_response(product) -> None:
    anomaly = _spike_anomaly(day_offset=8)

    with patch(PATCH_TARGET, return_value="   "):
        explanation = explain_anomaly(product, anomaly)

    assert explanation
    assert "bulk order" in explanation.lower()


def test_all_anomalies_endpoint_returns_flagged_products_with_explanations(
    client: TestClient, db_session: Session, product
) -> None:
    quantities = {days_ago: 10.0 for days_ago in range(1, 30)}
    quantities[15] = 60.0
    _seed_daily_sales(db_session, product.id, quantities)

    explanation_text = "Likely a bulk order. Recommended: confirm before treating as new baseline."

    with patch(PATCH_TARGET, return_value=explanation_text) as mock_llm:
        response = client.get("/products/anomalies/all")

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 1
    entry = body["items"][0]
    assert entry["product_id"] == product.id
    assert entry["sku"] == product.sku
    assert entry["category"] == product.category
    assert entry["count"] == 1
    assert entry["anomalies"][0]["anomaly_type"] == "spike"
    assert entry["anomalies"][0]["explanation"] == explanation_text
    assert mock_llm.called


def test_all_anomalies_endpoint_excludes_products_with_no_anomalies(client: TestClient, product) -> None:
    # No sales history seeded at all -> detect_usage_anomalies returns [] and
    # the endpoint should never even attempt a Groq call for this product.
    with patch(PATCH_TARGET) as mock_llm:
        response = client.get("/products/anomalies/all")

    assert response.status_code == 200
    assert response.json() == {"items": [], "count": 0}
    mock_llm.assert_not_called()
