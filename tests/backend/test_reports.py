"""
Tests for the performance report API endpoints.
"""
import pytest


QUARTERLY_FIELDS = {
    "quarter", "total_orders", "total_revenue",
    "delivered_orders", "avg_order_value", "fulfillment_rate",
}
MONTHLY_FIELDS = {"month", "order_count", "revenue", "delivered_count"}


class TestQuarterlyReportEndpoints:
    """Test suite for /api/reports/quarterly."""

    def test_get_quarterly_reports(self, client):
        """Test getting all quarterly reports."""
        response = client.get("/api/reports/quarterly")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert [q["quarter"] for q in data] == ["Q1-2025", "Q2-2025", "Q3-2025", "Q4-2025"]
        for q in data:
            assert set(q) == QUARTERLY_FIELDS

    def test_quarterly_totals_match_orders(self, client):
        """Test that quarterly totals add up to the full order list."""
        orders = client.get("/api/orders").json()
        quarters = client.get("/api/reports/quarterly").json()

        assert sum(q["total_orders"] for q in quarters) == len(orders)
        expected_revenue = sum(o["total_value"] for o in orders)
        assert abs(sum(q["total_revenue"] for q in quarters) - expected_revenue) < 0.05

    def test_quarterly_calculations(self, client):
        """Test average order value and fulfillment rate per quarter."""
        for q in client.get("/api/reports/quarterly").json():
            assert abs(q["avg_order_value"] - q["total_revenue"] / q["total_orders"]) < 0.01
            expected_rate = q["delivered_orders"] / q["total_orders"] * 100
            assert abs(q["fulfillment_rate"] - expected_rate) < 0.05
            assert 0 <= q["fulfillment_rate"] <= 100

    def test_get_quarterly_reports_by_warehouse(self, client):
        """Test that the warehouse filter matches /api/orders."""
        orders = client.get("/api/orders?warehouse=Tokyo").json()
        quarters = client.get("/api/reports/quarterly?warehouse=Tokyo").json()

        assert sum(q["total_orders"] for q in quarters) == len(orders)
        assert sum(q["total_orders"] for q in quarters) < len(client.get("/api/orders").json())

    def test_get_quarterly_reports_by_quarter(self, client):
        """Test that a quarter filter returns only that quarter."""
        quarters = client.get("/api/reports/quarterly?month=Q2-2025").json()
        assert [q["quarter"] for q in quarters] == ["Q2-2025"]

    def test_get_quarterly_reports_multiple_filters(self, client):
        """Test combined filters against /api/orders with the same filters."""
        params = "warehouse=San Francisco&category=Sensors&status=Delivered"
        orders = client.get(f"/api/orders?{params}").json()
        quarters = client.get(f"/api/reports/quarterly?{params}").json()

        assert sum(q["total_orders"] for q in quarters) == len(orders)
        # Only delivered orders are included, so fulfillment must be 100%
        for q in quarters:
            assert q["fulfillment_rate"] == 100.0

    def test_quarterly_reports_all_filter_is_noop(self, client):
        """Test that 'all' filter values behave like no filter."""
        unfiltered = client.get("/api/reports/quarterly").json()
        all_values = client.get(
            "/api/reports/quarterly?warehouse=all&category=all&status=all&month=all"
        ).json()
        assert unfiltered == all_values

    def test_quarterly_reports_empty_result(self, client):
        """Test that filters matching nothing return an empty list."""
        response = client.get("/api/reports/quarterly?warehouse=Nowhere")
        assert response.status_code == 200
        assert response.json() == []


class TestMonthlyTrendEndpoints:
    """Test suite for /api/reports/monthly-trends."""

    def test_get_monthly_trends(self, client):
        """Test getting all monthly trends, sorted by month."""
        response = client.get("/api/reports/monthly-trends")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 12
        months = [m["month"] for m in data]
        assert months == sorted(months)
        for m in data:
            assert set(m) == MONTHLY_FIELDS
            assert len(m["month"]) == 7 and m["month"][4] == "-"

    def test_monthly_revenue_is_rounded(self, client):
        """Test that revenue has no float noise beyond 2 decimals."""
        for m in client.get("/api/reports/monthly-trends").json():
            assert round(m["revenue"], 2) == m["revenue"]

    def test_monthly_totals_match_quarterly(self, client):
        """Test that monthly and quarterly reports agree."""
        months = client.get("/api/reports/monthly-trends").json()
        quarters = client.get("/api/reports/quarterly").json()

        assert sum(m["order_count"] for m in months) == sum(q["total_orders"] for q in quarters)
        assert abs(sum(m["revenue"] for m in months) - sum(q["total_revenue"] for q in quarters)) < 0.05

    def test_get_monthly_trends_by_month(self, client):
        """Test that a month filter returns only that month."""
        data = client.get("/api/reports/monthly-trends?month=2025-03").json()
        assert [m["month"] for m in data] == ["2025-03"]

    def test_get_monthly_trends_by_category(self, client):
        """Test that the category filter matches /api/orders."""
        orders = client.get("/api/orders?category=Sensors").json()
        months = client.get("/api/reports/monthly-trends?category=Sensors").json()
        assert sum(m["order_count"] for m in months) == len(orders)

    def test_get_monthly_trends_by_status(self, client):
        """Test that the status filter is applied."""
        months = client.get("/api/reports/monthly-trends?status=Delivered").json()
        for m in months:
            assert m["delivered_count"] == m["order_count"]
