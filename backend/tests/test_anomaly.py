from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.transaction import Transaction, TransactionType
from app.services.anomaly import detect_usage_anomalies, get_daily_usage_series


def _seed_daily_sales(db_session: Session, product_id: int, quantities: Dict[int, float]) -> None:
    """Insert one SALE transaction per day, `days_ago` -> quantity, bypassing the
    API/service layer so each transaction can be pinned to an exact historical day."""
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


def test_detects_injected_spike(db_session: Session, product) -> None:
    # 29 days at a flat 10 units/day, plus one day 15 days ago spiked to 50.
    quantities = {days_ago: 10.0 for days_ago in range(30)}
    quantities[15] = 50.0
    _seed_daily_sales(db_session, product.id, quantities)

    anomalies = detect_usage_anomalies(db_session, product)

    assert len(anomalies) == 1
    spike = anomalies[0]
    assert spike.anomaly_type == "spike"
    assert spike.quantity == 50.0
    expected_day = datetime.now(timezone.utc).date() - timedelta(days=15)
    assert spike.day == expected_day
    assert spike.z_score is not None and spike.z_score > 2.0


def test_todays_inflated_count_is_excluded_but_historical_spike_still_caught(
    db_session: Session, product
) -> None:
    # 29 complete historical days at a flat 10/day, one genuinely anomalous
    # historical day (20 days ago) spiked to 50, and today still mid-day with
    # an inflated running total (simulation ticks keep adding to it) that would
    # itself look like a huge spike if it were compared against the baseline.
    quantities = {days_ago: 10.0 for days_ago in range(1, 30)}
    quantities[20] = 50.0
    quantities[0] = 500.0  # today: partial, still accumulating
    _seed_daily_sales(db_session, product.id, quantities)

    today = datetime.now(timezone.utc).date()
    series = get_daily_usage_series(db_session, product.id)
    assert today not in series

    anomalies = detect_usage_anomalies(db_session, product)

    assert today not in {a.day for a in anomalies}
    assert len(anomalies) == 1
    spike = anomalies[0]
    assert spike.anomaly_type == "spike"
    assert spike.day == today - timedelta(days=20)
    assert spike.quantity == 50.0


def test_exclude_today_false_includes_and_can_flag_today(db_session: Session, product) -> None:
    quantities = {days_ago: 10.0 for days_ago in range(1, 30)}
    quantities[0] = 500.0  # today
    _seed_daily_sales(db_session, product.id, quantities)

    today = datetime.now(timezone.utc).date()
    series = get_daily_usage_series(db_session, product.id, exclude_today=False)
    assert today in series
    assert series[today] == 500.0

    anomalies = detect_usage_anomalies(db_session, product, exclude_today=False)

    assert any(a.day == today and a.anomaly_type == "spike" for a in anomalies)


def test_detects_unexpected_drop_to_zero(db_session: Session, product) -> None:
    # 29 days at a flat 10 units/day, plus one day 10 days ago with zero sales.
    quantities = {days_ago: 10.0 for days_ago in range(30)}
    quantities[10] = 0.0
    _seed_daily_sales(db_session, product.id, quantities)

    anomalies = detect_usage_anomalies(db_session, product)

    assert len(anomalies) == 1
    drop = anomalies[0]
    assert drop.anomaly_type == "drop_to_zero"
    assert drop.quantity == 0.0
    expected_day = datetime.now(timezone.utc).date() - timedelta(days=10)
    assert drop.day == expected_day
    assert drop.z_score is not None and drop.z_score < -2.0


def test_no_false_positive_on_normal_variance(db_session: Session, product) -> None:
    # A tight, repeating cycle of 8-12 units/day: max |z| stays under 2 by design
    # (mean=10, population std=sqrt(2)~1.41, so 12 -> z~1.41, 8 -> z~-1.41).
    cycle = [8.0, 9.0, 10.0, 11.0, 12.0]
    quantities = {days_ago: cycle[days_ago % len(cycle)] for days_ago in range(30)}
    _seed_daily_sales(db_session, product.id, quantities)

    anomalies = detect_usage_anomalies(db_session, product)

    assert anomalies == []


def test_no_sales_history_returns_no_anomalies(db_session: Session, product) -> None:
    anomalies = detect_usage_anomalies(db_session, product)
    assert anomalies == []


def test_anomalies_endpoint_returns_detected_spike(client: TestClient, db_session: Session, product) -> None:
    quantities = {days_ago: 10.0 for days_ago in range(30)}
    quantities[5] = 60.0
    _seed_daily_sales(db_session, product.id, quantities)

    response = client.get(f"/products/{product.id}/anomalies")

    assert response.status_code == 200
    body = response.json()
    assert body["product_id"] == product.id
    assert body["count"] == 1
    assert body["anomalies"][0]["anomaly_type"] == "spike"
    assert body["anomalies"][0]["quantity"] == 60.0


def test_anomalies_endpoint_not_found(client: TestClient) -> None:
    response = client.get("/products/999999/anomalies")
    assert response.status_code == 404


def test_reorder_metrics_response_includes_anomalies_field(
    client: TestClient, db_session: Session, product
) -> None:
    quantities = {days_ago: 10.0 for days_ago in range(30)}
    quantities[7] = 55.0
    _seed_daily_sales(db_session, product.id, quantities)

    response = client.get(f"/products/{product.id}/reorder")

    assert response.status_code == 200
    body = response.json()
    assert "anomalies" in body
    assert len(body["anomalies"]) == 1
    assert body["anomalies"][0]["anomaly_type"] == "spike"


def test_reorder_metrics_anomalies_empty_when_no_history(client: TestClient, product) -> None:
    response = client.get(f"/products/{product.id}/reorder")

    assert response.status_code == 200
    body = response.json()
    assert body["anomalies"] == []
