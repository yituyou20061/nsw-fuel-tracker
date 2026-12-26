from pathlib import Path

from src.db import build_db_from_csv
from src.queries import (
    get_cheapest_brands,
    get_cheapest_stations,
    get_day_of_week_trends,
    get_nsw_average_price,
)


def _create_test_db(tmp_path: Path) -> Path:
    """Helper to build a temporary SQLite DB from the sample CSV."""
    db_file = tmp_path / "test_fuel.db"
    rows = build_db_from_csv("data/sample_fuel.csv", db_path=db_file)
    assert rows == 13
    return db_file


def test_cheapest_stations_uses_latest_price_and_calculates_savings(tmp_path: Path):
    db_file = _create_test_db(tmp_path)

    result = get_cheapest_stations("randwick", "E10", db_path=db_file)

    assert result["nsw_avg_price"] == 182.61
    # Randwick has 2 distinct E10 stations (Metro Randwick appears twice in CSV,
    # so only its latest Dec 18 price of 178.9 should be returned)
    stations = result["stations"]
    assert len(stations) == 2
    assert stations[0]["station_name"] == "Metro Petroleum Randwick"
    assert stations[0]["price"] == 178.9
    assert stations[0]["savings_50l_dollars"] > 0
    assert stations[1]["station_name"] == "BP Randwick"
    assert stations[1]["savings_50l_dollars"] < 0


def test_cheapest_stations_works_with_postcode(tmp_path: Path):
    db_file = _create_test_db(tmp_path)

    result = get_cheapest_stations("2031", "E10", db_path=db_file)

    assert len(result["stations"]) == 2
    assert result["stations"][0]["postcode"] == "2031"


def test_cheapest_brands_and_day_of_week_trends(tmp_path: Path):
    db_file = _create_test_db(tmp_path)

    assert get_nsw_average_price("E10", db_path=db_file) == 182.61

    brands = get_cheapest_brands("E10", db_path=db_file)
    assert brands[0]["brand"] == "Metro Fuel"
    assert brands[0]["avg_price"] < brands[-1]["avg_price"]

    trends = get_day_of_week_trends("E10", db_path=db_file)
    day_names = {row["day_name"] for row in trends}
    assert "Monday" in day_names
    assert len(trends) == 4