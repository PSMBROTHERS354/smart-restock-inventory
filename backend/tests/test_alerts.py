from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.transaction import Transaction, TransactionType


def test_sale_below_threshold_triggers_warning_alert(client: TestClient, product) -> None:
    # product fixture: current_stock=100, reorder_threshold=20, safety_stock=10,
    # lead_time_days=5. Selling 85 leaves stock at 15 (<= threshold), and the
    # resulting demand rate (~2.8/day) puts days-until-stockout well above 2,
    # so this should land as WARNING, not CRITICAL.
    response = client.post(
        "/transactions",
        json={"product_id": product.id, "transaction_type": "sale", "quantity": 85},
    )
    assert response.status_code == 201
    assert client.get(f"/products/{product.id}").json()["current_stock"] == 15

    alerts = client.get("/alerts").json()
    matching = [a for a in alerts if a["product_id"] == product.id]

    assert len(matching) == 1
    alert = matching[0]
    assert alert["alert_type"] == "low_stock"
    assert alert["severity"] == "warning"
    assert alert["status"] == "active"
    assert alert["explanation"]
    assert "15" in alert["explanation"]


def test_sale_to_zero_triggers_critical_stockout_alert(client: TestClient, product) -> None:
    response = client.post(
        "/transactions",
        json={"product_id": product.id, "transaction_type": "sale", "quantity": 100},
    )
    assert response.status_code == 201
    assert client.get(f"/products/{product.id}").json()["current_stock"] == 0

    alerts = client.get("/alerts").json()
    matching = [a for a in alerts if a["product_id"] == product.id]

    assert len(matching) == 1
    alert = matching[0]
    assert alert["alert_type"] == "stockout"
    assert alert["severity"] == "critical"
    assert alert["explanation"]


def test_healthy_stock_does_not_trigger_alert(client: TestClient, product) -> None:
    response = client.post(
        "/transactions",
        json={"product_id": product.id, "transaction_type": "sale", "quantity": 5},
    )
    assert response.status_code == 201

    alerts = client.get("/alerts").json()
    matching = [a for a in alerts if a["product_id"] == product.id]

    assert matching == []


def test_receipt_resolves_active_alert_once_stock_recovers(client: TestClient, product) -> None:
    # Sell to zero to trigger a CRITICAL stockout alert.
    response = client.post(
        "/transactions",
        json={"product_id": product.id, "transaction_type": "sale", "quantity": 100},
    )
    assert response.status_code == 201

    active = [a for a in client.get("/alerts").json() if a["product_id"] == product.id]
    assert len(active) == 1
    assert active[0]["status"] == "active"

    # A receipt that clears the static threshold flips the matching ACTIVE
    # alert to RESOLVED (app/services/alerts.py::_resolve_stale_alerts).
    response = client.post(
        "/transactions",
        json={"product_id": product.id, "transaction_type": "receipt", "quantity": 200},
    )
    assert response.status_code == 201

    still_active = [a for a in client.get("/alerts").json() if a["product_id"] == product.id]
    assert still_active == []

    resolved = [
        a for a in client.get("/alerts", params={"status": "resolved"}).json() if a["product_id"] == product.id
    ]
    assert len(resolved) == 1
    assert resolved[0]["resolved_at"] is not None


def test_alert_resolves_via_static_threshold_even_when_dynamic_point_is_inflated(
    client: TestClient, db_session: Session, product
) -> None:
    # Regression test: an abnormally high avg_daily_usage (e.g. from
    # simulation activity concentrated on one product) can inflate the
    # dynamic reorder point past any realistic restock size. Resolution
    # must not require clearing that inflated point - only the static
    # threshold - or the alert gets stuck open forever.
    #
    # Seeded as a sustained flat 100/day over 30 days rather than one lump
    # sum: compute_avg_daily_usage winsorizes any single day above
    # mean + 2*std, so a one-off lump wouldn't reliably produce an inflated
    # average any more - this mirrors the real failure mode instead (a
    # product touched consistently too often, not spiked once). The
    # sustained 100/day itself then gets capped by
    # MAX_DYNAMIC_POINT_THRESHOLD_MULTIPLE to 14/day (this fixture's
    # threshold=20, safety=10, lead=5 -> (4*20-10)/5), which is still well
    # above what a modest receipt clears - the point of this test.
    today = datetime.now(timezone.utc).date()
    for days_ago in range(1, 30):
        db_session.add(
            Transaction(
                product_id=product.id,
                transaction_type=TransactionType.SALE,
                quantity=-100,
                created_at=datetime.combine(today - timedelta(days=days_ago), datetime.min.time(), tzinfo=timezone.utc)
                + timedelta(hours=12),
            )
        )
    db_session.commit()

    response = client.post(
        "/transactions",
        json={"product_id": product.id, "transaction_type": "sale", "quantity": 100},
    )
    assert response.status_code == 201
    assert client.get(f"/products/{product.id}").json()["current_stock"] == 0

    metrics = client.get(f"/products/{product.id}/reorder").json()
    assert metrics["avg_daily_usage"] == 14.0  # 100/day sustained, capped to (4*20-10)/5
    assert metrics["dynamic_reorder_point"] == 80.0  # capped: 14*5 + 10 == 4*threshold

    active = [a for a in client.get("/alerts").json() if a["product_id"] == product.id]
    assert len(active) == 1
    assert active[0]["alert_type"] == "stockout"

    # Clears the static threshold (20) but stays below the (still-inflated,
    # even after capping) dynamic point (80) - the stockout alert should
    # still resolve, even though the item is still genuinely "low" relative
    # to that point.
    response = client.post(
        "/transactions",
        json={"product_id": product.id, "transaction_type": "receipt", "quantity": 25},
    )
    assert response.status_code == 201
    assert client.get(f"/products/{product.id}").json()["current_stock"] == 25

    resolved = [
        a for a in client.get("/alerts", params={"status": "resolved"}).json() if a["product_id"] == product.id
    ]
    assert len(resolved) == 1
    assert resolved[0]["alert_type"] == "stockout"

    # Exactly one fresh, accurate alert - not stuck at "zero inventory", and
    # not a duplicate stacked alongside the resolved one.
    still_active = [a for a in client.get("/alerts").json() if a["product_id"] == product.id]
    assert len(still_active) == 1
    assert still_active[0]["alert_type"] == "low_stock"
    assert "25" in still_active[0]["message"]


def test_alert_refreshes_in_place_instead_of_duplicating(client: TestClient, product) -> None:
    client.post(
        "/transactions",
        json={"product_id": product.id, "transaction_type": "sale", "quantity": 100},
    )
    first = [a for a in client.get("/alerts").json() if a["product_id"] == product.id]
    assert len(first) == 1
    assert first[0]["alert_type"] == "stockout"
    first_id = first[0]["id"]

    # Receipt back up to a low-but-not-zero level (still below threshold=20).
    client.post(
        "/transactions",
        json={"product_id": product.id, "transaction_type": "receipt", "quantity": 12},
    )
    second = [a for a in client.get("/alerts").json() if a["product_id"] == product.id]
    assert len(second) == 1
    assert second[0]["id"] == first_id  # same row refreshed, not a new one
    assert second[0]["alert_type"] == "low_stock"
    assert "12" in second[0]["message"]


def test_repeated_breach_within_cooldown_does_not_duplicate_alert(client: TestClient, product) -> None:
    # First breach fires an alert; a second breach shortly after (within the
    # default alert_cooldown_hours) should not create a duplicate active alert.
    client.post(
        "/transactions",
        json={"product_id": product.id, "transaction_type": "sale", "quantity": 85},
    )
    client.post(
        "/transactions",
        json={"product_id": product.id, "transaction_type": "sale", "quantity": 5},
    )

    alerts = client.get("/alerts").json()
    matching = [a for a in alerts if a["product_id"] == product.id]

    assert len(matching) == 1
