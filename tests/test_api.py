from pathlib import Path

from fastapi.testclient import TestClient

from src.db import build_db_from_csv
from src.main import app


def _make_client(tmp_path: Path) -> tuple[TestClient, Path]:
    """Build a temporary SQLite DB and return a FastAPI TestClient using it."""
    db_file = tmp_path / "test_api.db"
    build_db_from_csv("data/sample_fuel.csv", db_path=db_file)
    old_db = app.state.db_path
    app.state.db_path = db_file
    return TestClient(app), old_db


def test_health_and_home_page(tmp_path: Path):
    client, old_db = _make_client(tmp_path)
    try:
        health_res = client.get("/health")
        assert health_res.status_code == 200
        assert health_res.json() == {"status": "ok"}

        home_res = client.get("/")
        assert home_res.status_code == 200
        assert "NSW Fuel Finder" in home_res.text
    finally:
        app.state.db_path = old_db


def test_api_cheapest_and_fuel_alias(tmp_path: Path):
    client, old_db = _make_client(tmp_path)
    try:
        res = client.get(
            "/api/cheapest", params={"location": "Randwick", "fuel": "E10"}
        )
        assert res.status_code == 200
        data = res.json()
        assert data["nsw_avg_price"] == 182.61
        assert len(data["stations"]) == 2
        assert data["stations"][0]["station_name"] == "Metro Petroleum Randwick"
        assert data["stations"][0]["price"] == 178.9

        # 'u95' should normalize to 'P95' automatically
        alias_res = client.get(
            "/api/cheapest", params={"location": "Bondi Junction", "fuel": "u95"}
        )
        assert alias_res.status_code == 200
        alias_data = alias_res.json()
        assert alias_data["fuel_code"] == "P95"
        assert alias_data["stations"][0]["station_name"] == "BP Bondi Junction"
    finally:
        app.state.db_path = old_db


def test_api_insights_and_validation(tmp_path: Path):
    client, old_db = _make_client(tmp_path)
    try:
        res = client.get("/api/insights", params={"fuel": "E10"})
        assert res.status_code == 200
        data = res.json()
        assert data["nsw_avg_price"] == 182.61
        assert data["cheapest_brands"][0]["brand"] == "Metro Fuel"
        assert len(data["day_of_week_trends"]) == 4

        # 1-character location should be rejected with HTTP 422
        bad_res = client.get("/api/cheapest", params={"location": "a"})
        assert bad_res.status_code == 422
    finally:
        app.state.db_path = old_db