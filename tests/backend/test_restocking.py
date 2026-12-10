"""
Tests for the restocking recommendations and restock order endpoints.
"""
from datetime import datetime, timedelta

import pytest

import main


@pytest.fixture(autouse=True)
def clear_restock_orders():
    """Restock orders are stored in a module-level list; isolate each test."""
    main.restock_orders.clear()
    yield
    main.restock_orders.clear()


class TestRestockRecommendations:
    def test_zero_budget_returns_no_items(self, client):
        response = client.get("/api/restocking/recommendations?budget=0")
        assert response.status_code == 200
        data = response.json()
        assert data["items"] == []
        assert data["total_cost"] == 0
        assert data["remaining"] == 0
        assert data["max_budget"] > 0

    def test_large_budget_covers_every_increase(self, client):
        response = client.get("/api/restocking/recommendations?budget=1000000")
        data = response.json()
        assert data["total_cost"] == pytest.approx(data["max_budget"])
        assert all(not item["partial"] for item in data["items"])
        assert all(item["quantity"] == item["demand_increase"] for item in data["items"])
        # Decreasing-demand items are never recommended
        assert "MTR-304" not in {item["sku"] for item in data["items"]}

    def test_items_sorted_by_largest_demand_increase(self, client):
        data = client.get("/api/restocking/recommendations?budget=1000000").json()
        increases = [item["demand_increase"] for item in data["items"]]
        assert increases == sorted(increases, reverse=True)

    def test_partial_line_respects_budget(self, client):
        data = client.get("/api/restocking/recommendations?budget=1000").json()
        assert data["total_cost"] <= 1000
        assert data["remaining"] == pytest.approx(1000 - data["total_cost"])
        first = data["items"][0]
        assert first["sku"] == "WDG-001"
        assert first["partial"] is True
        assert first["quantity"] == 23  # floor(1000 / 42.50)
        for item in data["items"]:
            assert item["line_total"] == pytest.approx(item["quantity"] * item["unit_cost"])

    def test_negative_budget_is_rejected(self, client):
        response = client.get("/api/restocking/recommendations?budget=-5")
        assert response.status_code == 422

    def test_demand_includes_cost_fields(self, client):
        data = client.get("/api/demand").json()
        for forecast in data:
            assert forecast["unit_cost"] > 0
            assert forecast["supplier_name"]
            assert forecast["lead_time_days"] > 0


class TestRestockOrders:
    def test_starts_empty(self, client):
        response = client.get("/api/restock-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_order_and_list_it(self, client):
        response = client.post("/api/restock-orders", json={"budget": 2500})
        assert response.status_code == 201
        order = response.json()
        assert order["order_number"].startswith("RST-")
        assert order["status"] == "Submitted"
        assert order["total_cost"] <= 2500
        assert order["lead_time_days"] == max(i["lead_time_days"] for i in order["items"])

        created = datetime.fromisoformat(order["created_date"])
        expected = datetime.fromisoformat(order["expected_delivery"])
        assert expected - created == timedelta(days=order["lead_time_days"])

        listed = client.get("/api/restock-orders").json()
        assert [o["id"] for o in listed] == [order["id"]]

    def test_orders_listed_newest_first(self, client):
        first = client.post("/api/restock-orders", json={"budget": 500}).json()
        second = client.post("/api/restock-orders", json={"budget": 800}).json()
        listed = client.get("/api/restock-orders").json()
        assert [o["id"] for o in listed] == [second["id"], first["id"]]

    def test_budget_too_small_returns_400(self, client):
        response = client.post("/api/restock-orders", json={"budget": 1})
        assert response.status_code == 400

    def test_negative_budget_returns_422(self, client):
        response = client.post("/api/restock-orders", json={"budget": -10})
        assert response.status_code == 422
