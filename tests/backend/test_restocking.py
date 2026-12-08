"""
Tests for restocking API endpoints (recommendations and restock orders).
"""
import pytest

import main


@pytest.fixture(autouse=True)
def clear_restock_orders():
    """Restock orders are stored in a module-level list; reset it around each test."""
    main.restock_orders.clear()
    yield
    main.restock_orders.clear()


def get_recommendations(client, budget=None):
    url = "/api/restocking/recommendations"
    if budget is not None:
        url += f"?budget={budget}"
    response = client.get(url)
    assert response.status_code == 200
    return response.json()


class TestRestockRecommendationEndpoints:
    """Test suite for GET /api/restocking/recommendations."""

    def test_get_recommendations_default_budget(self, client):
        """Without a budget, the full list is returned and costs max_budget."""
        data = get_recommendations(client)

        for field in ["budget", "items", "total_cost", "remaining_budget", "max_budget"]:
            assert field in data
        assert len(data["items"]) == len(main.demand_forecasts)
        assert abs(data["budget"] - data["max_budget"]) < 0.01
        assert abs(data["total_cost"] - data["max_budget"]) < 0.01
        assert abs(data["remaining_budget"]) < 0.01

    def test_recommendation_item_structure(self, client):
        """Each recommended item has the expected fields and types."""
        data = get_recommendations(client)

        for item in data["items"]:
            assert isinstance(item["sku"], str)
            assert isinstance(item["name"], str)
            assert isinstance(item["quantity"], int)
            assert isinstance(item["unit_cost"], (int, float))
            assert isinstance(item["lead_time_days"], int)
            assert isinstance(item["priority_rank"], int)
            assert item["quantity"] > 0
            assert abs(item["line_total"] - item["quantity"] * item["unit_cost"]) < 0.01

    def test_recommendations_ranked_by_trend(self, client):
        """Increasing-demand items come before stable, stable before decreasing."""
        data = get_recommendations(client)
        order = {"increasing": 0, "stable": 1, "decreasing": 2}

        trend_ranks = [order[item["trend"]] for item in data["items"]]
        assert trend_ranks == sorted(trend_ranks)
        priority_ranks = [item["priority_rank"] for item in data["items"]]
        assert priority_ranks == sorted(priority_ranks)

    def test_recommendations_quantity_covers_gap_or_buffer(self, client):
        """Quantity is the forecast growth, but never below the 10% safety buffer."""
        data = get_recommendations(client)
        forecasts = {f["item_sku"]: f for f in main.demand_forecasts}

        for item in data["items"]:
            f = forecasts[item["sku"]]
            gap = f["forecasted_demand"] - f["current_demand"]
            assert item["quantity"] >= gap
            assert item["quantity"] >= f["forecasted_demand"] * main.RESTOCK_SAFETY_RATIO

    @pytest.mark.parametrize("budget", [500, 1000, 3000, 5000])
    def test_recommendations_stay_within_budget(self, client, budget):
        """The recommended total never exceeds the budget."""
        data = get_recommendations(client, budget)

        assert data["total_cost"] <= budget + 0.01
        assert abs(data["remaining_budget"] - (budget - data["total_cost"])) < 0.01
        assert abs(sum(i["line_total"] for i in data["items"]) - data["total_cost"]) < 0.01

    def test_recommendations_partial_fill(self, client):
        """A budget smaller than the top item's cost buys a partial quantity of it."""
        full = get_recommendations(client)
        top = full["items"][0]
        budget = top["line_total"] / 2

        data = get_recommendations(client, budget)
        first = data["items"][0]
        assert first["sku"] == top["sku"]
        assert 0 < first["quantity"] < top["quantity"]

    def test_recommendations_zero_budget(self, client):
        """A zero budget recommends nothing."""
        data = get_recommendations(client, 0)

        assert data["items"] == []
        assert data["total_cost"] == 0

    @pytest.mark.parametrize("budget", ["-1", "inf", "nan"])
    def test_recommendations_invalid_budget(self, client, budget):
        """Negative and non-finite budgets are rejected by validation, not a 500."""
        response = client.get(f"/api/restocking/recommendations?budget={budget}")
        assert response.status_code == 422

    def test_recommendations_ranks_are_contiguous(self, client):
        """Ranks run 1..N over the returned items, even when some are skipped."""
        for budget in [500, 2000, 5000]:
            data = get_recommendations(client, budget)
            assert [i["priority_rank"] for i in data["items"]] == list(range(1, len(data["items"]) + 1))

    def test_recommendations_tie_break_by_gap(self, client):
        """Within one trend, the item with the larger demand gap ranks first."""
        data = get_recommendations(client)
        forecasts = {f["item_sku"]: f for f in main.demand_forecasts}

        def gap(item):
            f = forecasts[item["sku"]]
            return f["forecasted_demand"] - f["current_demand"]

        for prev, cur in zip(data["items"], data["items"][1:]):
            if prev["trend"] == cur["trend"]:
                assert gap(prev) >= gap(cur)

    def test_recommendations_leftover_flows_to_cheaper_items(self, client):
        """After a partial fill, leftover money still buys lower-priority, cheaper items."""
        forecasts = [
            {"item_sku": "A", "item_name": "Pricey", "current_demand": 0, "forecasted_demand": 10,
             "trend": "increasing", "unit_cost": 100.0, "lead_time_days": 5},
            {"item_sku": "B", "item_name": "Cheap", "current_demand": 0, "forecasted_demand": 10,
             "trend": "stable", "unit_cost": 10.0, "lead_time_days": 5},
        ]
        # 350 buys 3 of A (300), and the 50 left over buys 5 of B.
        data = main.build_restock_recommendations(forecasts, 350)

        assert [(i["sku"], i["quantity"]) for i in data["items"]] == [("A", 3), ("B", 5)]
        assert data["remaining_budget"] == 0


class TestRestockOrderEndpoints:
    """Test suite for POST and GET /api/restock-orders."""

    def test_get_restock_orders_empty(self, client):
        """No orders exist before any are submitted."""
        response = client.get("/api/restock-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_restock_order(self, client):
        """Submitting recommended items creates an order priced by the server."""
        rec = get_recommendations(client, 3000)
        payload = {
            "budget": 3000,
            "items": [{"sku": i["sku"], "quantity": i["quantity"]} for i in rec["items"]],
        }

        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        assert order["status"] == "Submitted"
        assert order["order_number"].startswith("RST-")
        assert abs(order["total_cost"] - rec["total_cost"]) < 0.01
        assert order["lead_time_days"] == max(i["lead_time_days"] for i in rec["items"])
        assert "T" in order["submitted_date"]
        assert "T" in order["expected_delivery"]

    def test_restock_order_expected_delivery_calculation(self, client):
        """Expected delivery is the submitted date plus the order lead time."""
        from datetime import datetime, timedelta

        response = client.post("/api/restock-orders", json={
            "budget": 10000, "items": [{"sku": "WDG-001", "quantity": 10}],
        })
        order = response.json()

        submitted = datetime.fromisoformat(order["submitted_date"])
        expected = datetime.fromisoformat(order["expected_delivery"])
        assert expected - submitted == timedelta(days=order["lead_time_days"])

    def test_restock_order_ignores_client_prices(self, client):
        """Line totals come from forecast unit costs, whatever the client sends."""
        response = client.post("/api/restock-orders", json={
            "budget": 10000,
            "items": [{"sku": "WDG-001", "quantity": 10, "unit_cost": 0.01}],
        })
        assert response.status_code == 201

        forecast = next(f for f in main.demand_forecasts if f["item_sku"] == "WDG-001")
        item = response.json()["items"][0]
        assert item["unit_cost"] == forecast["unit_cost"]
        assert abs(item["line_total"] - 10 * forecast["unit_cost"]) < 0.01

    @pytest.mark.parametrize("budget", ["NaN", "Infinity", "-1"])
    def test_create_restock_order_invalid_budget(self, client, budget):
        """Non-finite or negative budgets are rejected before anything is stored."""
        body = '{"budget": %s, "items": [{"sku": "WDG-001", "quantity": 1}]}' % budget
        response = client.post("/api/restock-orders", content=body,
                               headers={"Content-Type": "application/json"})
        assert response.status_code == 422
        assert main.restock_orders == []

    def test_created_order_appears_in_list(self, client):
        """Submitted orders are listed, newest first."""
        for qty in (1, 2):
            client.post("/api/restock-orders", json={
                "budget": 10000, "items": [{"sku": "WDG-001", "quantity": qty}],
            })

        response = client.get("/api/restock-orders")
        data = response.json()
        assert len(data) == 2
        assert data[0]["items"][0]["quantity"] == 2
        assert data[1]["items"][0]["quantity"] == 1

    @pytest.mark.parametrize("payload, message", [
        ({"budget": 1000, "items": []}, "at least one item"),
        ({"budget": 1000, "items": [{"sku": "NOPE-999", "quantity": 1}]}, "unknown sku"),
        ({"budget": 1000, "items": [{"sku": "WDG-001", "quantity": 0}]}, "positive"),
        ({"budget": 1000, "items": [{"sku": "WDG-001", "quantity": -5}]}, "positive"),
        ({"budget": 10, "items": [{"sku": "WDG-001", "quantity": 100}]}, "exceeds budget"),
        ({"budget": 1000, "items": [{"sku": "WDG-001", "quantity": 1},
                                    {"sku": "WDG-001", "quantity": 2}]}, "only once"),
    ])
    def test_create_restock_order_invalid(self, client, payload, message):
        """Invalid orders are rejected with 400 and nothing is stored."""
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 400
        assert message in response.json()["detail"].lower()
        assert client.get("/api/restock-orders").json() == []
