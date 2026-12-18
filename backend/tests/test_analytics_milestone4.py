"""Milestone 4.1 analytics aggregation and filter regression tests."""
from fastapi.testclient import TestClient
from bugdiag.main import app


def test_analytics_endpoint_contract_and_submitted_bug_filters():
    with TestClient(app) as client:
        payload = {
            "title": "Analytics regression NullPointerException in checkout",
            "description": "Checkout service repeatedly fails when the customer profile is missing.",
            "stack_trace": "java.lang.NullPointerException at com.example.checkout.CheckoutService.submit(CheckoutService.java:42)",
            "programming_language": "Java",
            "framework": "Spring",
            "severity": "high",
            "priority": "p1",
        }
        created = client.post("/api/v1/submissions", json=payload)
        assert created.status_code == 201
        response = client.get("/api/v1/analytics", params={"source": "submitted", "severity": "high"})
        assert response.status_code == 200
        body = response.json()
        assert body["schema_version"] == "1.0"
        assert body["summary"]["total_submissions"] >= 1
        assert body["distributions"]["severity"]
        assert "components" in body["distributions"]
        assert "exception_types" in body["distributions"]
        assert "root_causes" in body["distributions"]
        assert "monthly_frequency" in body["trends"]
        assert isinstance(body["semantic_clusters"], list)
        assert body["filters"]["severity"] == "high"
        language_response = client.get("/api/v1/analytics", params={"source": "submitted", "language": "Java"})
        assert language_response.status_code == 200
        assert language_response.json()["summary"]["total_submissions"] >= 1
        assert language_response.json()["filters"]["language"] == "Java"


def test_analytics_rejects_invalid_date_range():
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/analytics",
            params={"start_date": "2026-12-20", "end_date": "2026-12-01"},
        )
        assert response.status_code == 422


def test_analytics_includes_seeded_historical_records_without_fabricating_metadata():
    with TestClient(app) as client:
        response = client.get("/api/v1/analytics", params={"source": "historical", "include_clusters": "false"})
        assert response.status_code == 200
        body = response.json()
        assert body["summary"]["total_submissions"] == 0
        assert body["summary"]["historical_records_in_scope"] >= 1
        assert body["distributions"]["severity"] == []
        assert body["data_notes"]
