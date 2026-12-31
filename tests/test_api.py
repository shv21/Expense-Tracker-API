import os
import csv
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

import app.config as config
from app.main import app
from app.utils import read_all_records


@pytest.fixture(autouse=True)
def isolate_test_csv(tmp_path, monkeypatch):
    """
    Ensure every test runs against a clean, isolated temporary CSV file.
    Prevents tests from modifying real project data.
    """
    test_csv = tmp_path / "test_expenses.csv"
    with test_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(config.CSV_COLUMNS)

    monkeypatch.setattr(config, "CSV_FILE", test_csv)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    return test_csv


@pytest.fixture
def client():
    return TestClient(app)


def test_create_expense(client):
    payload = {
        "title": "Office Lunch",
        "amount": 250.0,
        "category": "Food",
        "date": "2026-09-25",
        "notes": "Lunch with teammates",
    }
    response = client.post("/expenses", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["title"] == "Office Lunch"
    assert data["amount"] == 250.0
    assert data["category"] == "Food"
    assert data["date"] == "2026-09-25"
    assert data["notes"] == "Lunch with teammates"


def test_retrieve_all_expenses(client):
    # Add two records
    client.post("/expenses", json={"title": "Coffee", "amount": 80.0, "category": "Food", "date": "2026-09-20"})
    client.post("/expenses", json={"title": "Metro Pass", "amount": 500.0, "category": "Transport", "date": "2026-09-21"})

    response = client.get("/expenses")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2
    assert data["page"] == 1


def test_retrieve_single_expense(client):
    post_res = client.post("/expenses", json={"title": "Groceries", "amount": 1200.0, "category": "Groceries", "date": "2026-09-22"})
    exp_id = post_res.json()["id"]

    get_res = client.get(f"/expenses/{exp_id}")
    assert get_res.status_code == 200
    assert get_res.json()["title"] == "Groceries"
    assert get_res.json()["amount"] == 1200.0


def test_update_expense(client):
    post_res = client.post("/expenses", json={"title": "Old Title", "amount": 100.0, "category": "Utilities", "date": "2026-09-10"})
    exp_id = post_res.json()["id"]

    update_res = client.put(f"/expenses/{exp_id}", json={"title": "New Title", "amount": 150.0})
    assert update_res.status_code == 200
    data = update_res.json()
    assert data["title"] == "New Title"
    assert data["amount"] == 150.0
    assert data["category"] == "Utilities"  # Preserved


def test_delete_expense(client):
    post_res = client.post("/expenses", json={"title": "Book", "amount": 450.0, "category": "Education", "date": "2026-09-15"})
    exp_id = post_res.json()["id"]

    delete_res = client.delete(f"/expenses/{exp_id}")
    assert delete_res.status_code == 200
    assert delete_res.json()["success"] is True

    # Ensure it no longer exists
    get_res = client.get(f"/expenses/{exp_id}")
    assert get_res.status_code == 404


def test_missing_expense_returns_404(client):
    res_get = client.get("/expenses/999999")
    assert res_get.status_code == 404

    res_put = client.put("/expenses/999999", json={"title": "New"})
    assert res_put.status_code == 404

    res_del = client.delete("/expenses/999999")
    assert res_del.status_code == 404


def test_invalid_amount_is_rejected(client):
    # Non-positive amount
    res1 = client.post("/expenses", json={"title": "Negative", "amount": -50.0, "category": "Food", "date": "2026-09-01"})
    assert res1.status_code == 422

    res2 = client.post("/expenses", json={"title": "Zero", "amount": 0, "category": "Food", "date": "2026-09-01"})
    assert res2.status_code == 422


def test_missing_required_fields_are_rejected(client):
    # Missing title
    res1 = client.post("/expenses", json={"amount": 100.0, "category": "Food", "date": "2026-09-01"})
    assert res1.status_code == 422

    # Blank/empty title
    res2 = client.post("/expenses", json={"title": "   ", "amount": 100.0, "category": "Food", "date": "2026-09-01"})
    assert res2.status_code == 422

    # Missing category
    res3 = client.post("/expenses", json={"title": "Snack", "amount": 50.0, "date": "2026-09-01"})
    assert res3.status_code == 422


def test_statistics_with_no_records(client):
    res = client.get("/reports/statistics")
    assert res.status_code == 200
    data = res.json()
    assert data["total_spending"] == 0.0
    assert data["expense_count"] == 0
    assert data["average_expense"] == 0.0
    assert data["highest_expense"] is None
    assert data["average_daily_spending"] == 0.0


def test_monthly_reports(client):
    client.post("/expenses", json={"title": "Rent Sep", "amount": 15000.0, "category": "Housing", "date": "2026-09-01"})
    client.post("/expenses", json={"title": "Food Sep", "amount": 3000.0, "category": "Food", "date": "2026-09-15"})
    client.post("/expenses", json={"title": "Rent Oct", "amount": 15000.0, "category": "Housing", "date": "2026-10-01"})

    res = client.get("/reports/monthly")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 2
    # Sep 2026
    sep = [m for m in data if m["month"] == "2026-09"][0]
    assert sep["total_amount"] == 18000.0
    assert sep["count"] == 2
    assert sep["average_amount"] == 9000.0


def test_category_reports(client):
    client.post("/expenses", json={"title": "Item 1", "amount": 300.0, "category": "Food", "date": "2026-09-01"})
    client.post("/expenses", json={"title": "Item 2", "amount": 700.0, "category": "Food", "date": "2026-09-02"})
    client.post("/expenses", json={"title": "Item 3", "amount": 1000.0, "category": "Transport", "date": "2026-09-03"})

    res = client.get("/reports/category")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 2
    # Both Food and Transport are 1000 each (50% each)
    categories = {item["category"]: item for item in data}
    assert categories["Food"]["total_amount"] == 1000.0
    assert categories["Food"]["percentage"] == 50.0
    assert categories["Food"]["count"] == 2
    assert categories["Transport"]["total_amount"] == 1000.0
    assert categories["Transport"]["percentage"] == 50.0


def test_csv_persistence(client, isolate_test_csv):
    """Verify that records are persisted to CSV and readable after multiple calls."""
    client.post("/expenses", json={"title": "Persistent 1", "amount": 500.0, "category": "Misc", "date": "2026-09-01"})
    client.post("/expenses", json={"title": "Persistent 2", "amount": 750.0, "category": "Misc", "date": "2026-09-02"})

    # Read directly from CSV file
    records = read_all_records(isolate_test_csv)
    assert len(records) == 2
    assert records[0]["title"] == "Persistent 1"
    assert records[1]["title"] == "Persistent 2"


def test_csv_export_endpoint(client):
    client.post("/expenses", json={"title": "Export Test", "amount": 250.0, "category": "Test", "date": "2026-09-01"})
    res = client.get("/reports/export")
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    assert "Export Test" in res.text
    assert "id,title,amount,category,date,notes" in res.text
