from __future__ import annotations

import json
from unittest.mock import patch

from fastapi.testclient import TestClient

# All tests patch app.services.query_agent.chat_completion (the name as looked
# up inside the module under test) so no real Groq API calls are ever made.
PATCH_TARGET = "app.services.query_agent.chat_completion"


def _sell(client: TestClient, product_id: int, quantity: int) -> None:
    response = client.post(
        "/transactions",
        json={"product_id": product_id, "transaction_type": "sale", "quantity": quantity},
    )
    assert response.status_code == 201


def test_query_with_valid_structured_response_filters_and_summarizes(client: TestClient, supplier) -> None:
    urgent = client.post(
        "/products",
        json={
            "sku": "URGENT-001",
            "name": "Urgent Widget",
            "category": "Widgets",
            "unit_cost": 5.0,
            "supplier_id": supplier.id,
            "lead_time_days": 5.0,
            "current_stock": 320,
            "reorder_threshold": 20,
            "safety_stock": 10,
            "target_coverage_days": 10,
        },
    ).json()
    safe = client.post(
        "/products",
        json={
            "sku": "SAFE-001",
            "name": "Safe Widget",
            "category": "Widgets",
            "unit_cost": 5.0,
            "supplier_id": supplier.id,
            "lead_time_days": 5.0,
            "current_stock": 500,
            "reorder_threshold": 20,
            "safety_stock": 10,
            "target_coverage_days": 10,
        },
    ).json()

    # 300 units sold over the 30-day lookback -> avg_daily_usage=10,
    # stock ends at 20 -> days_until_stockout=2.0 (well within "this week").
    _sell(client, urgent["id"], 300)

    filter_json = json.dumps({"max_days_until_stockout": 7})
    summary_text = "Urgent Widget will run out in about 2 days at current usage."

    with patch(PATCH_TARGET, side_effect=[filter_json, summary_text]) as mock_llm:
        response = client.post("/query", json={"question": "which items will run out this week"})

    assert response.status_code == 200
    body = response.json()

    assert body["warning"] is None
    assert body["summary"] == summary_text
    assert body["filters"]["max_days_until_stockout"] == 7

    skus = {p["sku"] for p in body["products"]}
    assert "URGENT-001" in skus
    assert "SAFE-001" not in skus
    assert body["count"] == len(body["products"])
    assert mock_llm.call_count == 2


def test_query_with_malformed_json_falls_back_gracefully(client: TestClient, product) -> None:
    garbage = "Sure! Here's what I think you want: {category: 'Widgets', not valid json at all"
    summary_text = "Here are the items in your inventory."

    with patch(PATCH_TARGET, side_effect=[garbage, summary_text]) as mock_llm:
        response = client.post("/query", json={"question": "what needs reordering"})

    assert response.status_code == 200
    body = response.json()

    assert body["warning"] is not None
    assert body["summary"] == summary_text
    # Fell back to no filters at all rather than crashing.
    assert all(value is None for key, value in body["filters"].items() if key != "limit")
    assert mock_llm.call_count == 2


def test_query_with_empty_llm_response_falls_back_gracefully(client: TestClient, product) -> None:
    with patch(PATCH_TARGET, side_effect=["", "Nothing notable to report."]) as mock_llm:
        response = client.post("/query", json={"question": "anything unusual?"})

    assert response.status_code == 200
    body = response.json()

    assert body["warning"] is not None
    assert body["summary"] == "Nothing notable to report."
    assert mock_llm.call_count == 2


def test_query_when_filter_call_raises_still_returns_response(client: TestClient, product) -> None:
    with patch(
        PATCH_TARGET,
        side_effect=[RuntimeError("groq unreachable"), "Fallback summary from second call."],
    ) as mock_llm:
        response = client.post("/query", json={"question": "what's low on stock"})

    assert response.status_code == 200
    body = response.json()

    assert body["warning"] is not None
    assert "unavailable" in body["warning"].lower()
    assert body["summary"] == "Fallback summary from second call."
    assert mock_llm.call_count == 2


def test_query_when_summary_call_also_raises_uses_local_fallback(client: TestClient, product) -> None:
    filter_json = json.dumps({})

    with patch(
        PATCH_TARGET,
        side_effect=[filter_json, RuntimeError("groq unreachable")],
    ) as mock_llm:
        response = client.post("/query", json={"question": "list everything"})

    assert response.status_code == 200
    body = response.json()

    assert body["summary"]  # non-empty, locally generated fallback
    assert "matching your query" in body["summary"] or "No items matched" in body["summary"]
    assert mock_llm.call_count == 2


def test_query_matches_response_never_hits_real_groq(client: TestClient, product) -> None:
    # Sanity check: forgetting to patch should be loud, not a silent real call.
    with patch(PATCH_TARGET, side_effect=[json.dumps({}), "ok"]) as mock_llm:
        client.post("/query", json={"question": "healthy stock check"})
        assert mock_llm.called


def test_query_rejects_empty_question(client: TestClient) -> None:
    response = client.post("/query", json={"question": ""})
    assert response.status_code == 422
