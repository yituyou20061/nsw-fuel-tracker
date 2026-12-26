from pathlib import Path

import httpx

from src.live_api import (
    normalize_api_timestamp,
    parse_suburb_postcode,
    refresh_db_from_live_api,
)
from src.queries import get_cheapest_stations


def test_parse_suburb_postcode_and_timestamp():
    assert parse_suburb_postcode("120 Belmore Rd, RANDWICK NSW 2031") == (
        "RANDWICK",
        "2031",
    )
    assert parse_suburb_postcode("No suburb here") == ("Unknown", "0000")
    assert normalize_api_timestamp("06/12/2026 14:30:00") == "2026-12-06 14:30:00"


def test_refresh_db_from_live_api_with_mock_http(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("NSW_FUEL_API_KEY", "fake-key")
    monkeypatch.setenv("NSW_FUEL_API_SECRET", "fake-secret")

    def fake_nsw_server(request: httpx.Request) -> httpx.Response:
        if "accesstoken" in str(request.url):
            return httpx.Response(200, json={"access_token": "mock-bearer-token"})
        assert request.headers["Authorization"] == "Bearer mock-bearer-token"
        assert request.headers["apikey"] == "fake-key"
        return httpx.Response(
            200,
            json={
                "stations": [
                    {
                        "code": "101",
                        "brand": "Ampol",
                        "name": "Ampol Randwick Live",
                        "address": "100 Belmore Rd, RANDWICK NSW 2031",
                    }
                ],
                "prices": [
                    {
                        "stationcode": "101",
                        "fueltype": "E10",
                        "price": 179.9,
                        "lastupdated": "26/12/2026 15:00:00",
                    },
                    {
                        "stationcode": "101",
                        "fueltype": "E10",
                        "price": 999.9,  # Dirty outlier should be dropped!
                        "lastupdated": "26/12/2026 14:00:00",
                    },
                ],
            },
        )

    transport = httpx.MockTransport(fake_nsw_server)
    db_file = tmp_path / "live_test.db"

    with httpx.Client(transport=transport) as mock_client:
        rows = refresh_db_from_live_api(db_path=db_file, client=mock_client)

    assert rows == 1
    result = get_cheapest_stations("Randwick", "E10", db_path=db_file)
    assert result["stations"][0]["station_name"] == "Ampol Randwick Live"
    assert result["stations"][0]["price"] == 179.9