"""
Tests for restocking order API endpoints.
"""
import itertools
from datetime import datetime, timedelta

import pytest

import main


@pytest.fixture(autouse=True)
def clear_restocking_orders():
    """Restocking orders and their number sequence are module-level; reset them around each test."""
    main.restocking_orders.clear()
    main._restocking_sequence = itertools.count(1)
    yield
    main.restocking_orders.clear()
    main._restocking_sequence = itertools.count(1)


@pytest.fixture
def forecasts(client):
    """Demand forecasts keyed by SKU."""
    return {f["item_sku"]: f for f in client.get("/api/demand").json()}


class TestRestockingEndpoints:
    """Test suite for restocking-related endpoints."""

    def test_demand_forecasts_include_cost_and_lead_time(self, client):
        """Test that forecasts carry the fields restocking needs."""
        response = client.get("/api/demand")
        assert response.status_code == 200

        for forecast in response.json():
            assert isinstance(forecast["unit_cost"], (int, float))
            assert forecast["unit_cost"] > 0
            assert isinstance(forecast["lead_time_days"], int)
            assert forecast["lead_time_days"] > 0

    def test_get_restocking_orders_empty(self, client):
        """Test that no restocking orders exist before any are submitted."""
        response = client.get("/api/restocking-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_restocking_order(self, client, forecasts):
        """Test submitting a valid restocking order."""
        payload = {
            "budget": 10000,
            "items": [
                {"sku": "WDG-001", "quantity": 150},
                {"sku": "MTR-304", "quantity": 5},
            ],
        }
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        assert order["status"] == "Submitted"
        assert order["order_number"].startswith("RST-")
        assert order["budget"] == 10000
        assert len(order["items"]) == 2

        for item in order["items"]:
            expected_cost = forecasts[item["sku"]]["unit_cost"]
            assert item["unit_cost"] == expected_cost
            assert item["name"] == forecasts[item["sku"]]["item_name"]
            assert abs(item["line_total"] - item["quantity"] * expected_cost) < 0.01

        calculated_total = sum(item["line_total"] for item in order["items"])
        assert abs(order["total_value"] - calculated_total) < 0.01

    def test_restocking_order_lead_time_is_max_of_items(self, client, forecasts):
        """Test that order lead time is the slowest item's lead time."""
        skus = ["WDG-001", "MTR-304", "GSK-203"]
        payload = {"budget": 100000, "items": [{"sku": s, "quantity": 1} for s in skus]}
        order = client.post("/api/restocking-orders", json=payload).json()

        expected = max(forecasts[s]["lead_time_days"] for s in skus)
        assert order["lead_time_days"] == expected

        submitted = datetime.fromisoformat(order["submitted_date"])
        delivery = datetime.fromisoformat(order["expected_delivery"])
        assert delivery - submitted == timedelta(days=expected)

    def test_restocking_order_exactly_at_budget(self, client, forecasts):
        """Test that an order totalling exactly the budget is accepted."""
        cost = forecasts["FLT-405"]["unit_cost"]
        payload = {"budget": round(cost * 3, 2), "items": [{"sku": "FLT-405", "quantity": 3}]}
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 201

    def test_restocking_order_over_budget(self, client):
        """Test that an order exceeding the budget is rejected."""
        payload = {"budget": 100, "items": [{"sku": "MTR-304", "quantity": 1}]}
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400
        assert "exceeds budget" in response.json()["detail"]

    def test_restocking_order_unknown_sku(self, client):
        """Test that an unknown SKU is rejected."""
        payload = {"budget": 1000, "items": [{"sku": "NOPE-999", "quantity": 1}]}
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400
        assert "NOPE-999" in response.json()["detail"]

    def test_restocking_order_empty_items(self, client):
        """Test that an order with no items is rejected."""
        response = client.post("/api/restocking-orders", json={"budget": 1000, "items": []})
        assert response.status_code == 400

    @pytest.mark.parametrize("quantity", [0, -5])
    def test_restocking_order_non_positive_quantity(self, client, quantity):
        """Test that zero or negative quantities are rejected."""
        payload = {"budget": 1000, "items": [{"sku": "WDG-001", "quantity": quantity}]}
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400

    def test_restocking_order_duplicate_sku(self, client):
        """Test that the same SKU listed twice is rejected."""
        payload = {
            "budget": 10000,
            "items": [{"sku": "WDG-001", "quantity": 1}, {"sku": "WDG-001", "quantity": 2}],
        }
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400
        assert "Duplicate SKU WDG-001" in response.json()["detail"]

    def test_rejected_order_is_not_stored(self, client):
        """Test that a failed submission leaves no order behind."""
        client.post("/api/restocking-orders", json={"budget": 1, "items": [{"sku": "MTR-304", "quantity": 1}]})
        assert client.get("/api/restocking-orders").json() == []

    def test_get_restocking_orders_newest_first(self, client):
        """Test that submitted orders are listed newest first."""
        for qty in (1, 2):
            client.post("/api/restocking-orders", json={"budget": 1000, "items": [{"sku": "WDG-001", "quantity": qty}]})

        response = client.get("/api/restocking-orders")
        assert response.status_code == 200

        data = response.json()
        assert len(data) == 2
        assert data[0]["order_number"].endswith("0002")
        assert data[1]["order_number"].endswith("0001")
