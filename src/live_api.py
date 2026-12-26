import os
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pandas as pd

from src.db import DEFAULT_DB_PATH, save_to_sqlite
from src.ingest import clean_fuel_data

TOKEN_URL = (
    "https://api.onegov.nsw.gov.au/oauth/client_credential/accesstoken"
)
PRICES_URL = "https://api.onegov.nsw.gov.au/FuelPriceCheck/v1/fuel/prices"
ADDRESS_RE = re.compile(r",\s*([^,]+?)\s+(?:NSW|ACT|TAS)\s+(\d{4})\b", re.IGNORECASE)


def load_env_file(env_path: str | Path = ".env") -> None:
    """Load key=value pairs from a local .env file into os.environ."""
    path = Path(env_path)
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def parse_suburb_postcode(address: str) -> tuple[str, str]:
    """Extract (suburb, postcode) from a NSW street address string."""
    match = ADDRESS_RE.search(address or "")
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return "Unknown", "0000"


def normalize_api_timestamp(raw_ts: str) -> str:
    """Convert AU dd/MM/yyyy HH:mm:ss timestamps to ISO so month/day never swap."""
    text = (raw_ts or "").strip()
    for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %I:%M:%S %p"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    return text


def get_access_token(
    api_key: str,
    api_secret: str,
    client: httpx.Client | None = None,
) -> str:
    """Exchange API Key + Secret for an OAuth 2.0 Bearer access token."""
    owns_client = client is None
    http = client or httpx.Client(timeout=30.0)
    try:
        resp = http.get(
            TOKEN_URL,
            params={"grant_type": "client_credentials"},
            auth=(api_key, api_secret),
        )
        resp.raise_for_status()
        return str(resp.json()["access_token"])
    finally:
        if owns_client:
            http.close()


def fetch_live_prices_payload(
    api_key: str,
    access_token: str,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Fetch all live NSW stations and current fuel prices from FuelCheck API."""
    owns_client = client is None
    http = client or httpx.Client(timeout=60.0)
    headers = {
        "Authorization": f"Bearer {access_token}",
        "apikey": api_key,
        "transactionid": str(uuid.uuid4()),
        "requesttimestamp": datetime.now(UTC).strftime(
            "%d/%m/%Y %I:%M:%S %p"
        ),
        "Content-Type": "application/json; charset=utf-8",
    }
    try:
        resp = http.get(PRICES_URL, headers=headers)
        resp.raise_for_status()
        return resp.json()
    finally:
        if owns_client:
            http.close()


def payload_to_dataframe(payload: dict[str, Any]) -> pd.DataFrame:
    """Join API 'stations' and 'prices' JSON arrays into our standard DataFrame."""
    stations_by_code: dict[str, dict[str, Any]] = {}
    for station in payload.get("stations", []):
        code = str(station.get("code") or station.get("stationcode") or "")
        if code:
            stations_by_code[code] = station

    rows: list[dict[str, Any]] = []
    for item in payload.get("prices", []):
        code = str(item.get("stationcode") or item.get("code") or "")
        station = stations_by_code.get(code)
        if not station:
            continue

        address = str(station.get("address", ""))
        suburb, postcode = parse_suburb_postcode(address)
        rows.append(
            {
                "ServiceStationName": station.get("name", ""),
                "Address": address,
                "Suburb": station.get("suburb") or suburb,
                "Postcode": station.get("postcode") or postcode,
                "Brand": station.get("brand", "Independent"),
                "FuelCode": item.get("fueltype", ""),
                "PriceUpdatedDate": normalize_api_timestamp(
                    str(item.get("lastupdated", ""))
                ),
                "Price": item.get("price"),
            }
        )

    return pd.DataFrame(rows)


def refresh_db_from_live_api(
    db_path: str | Path = DEFAULT_DB_PATH,
    client: httpx.Client | None = None,
) -> int:
    """Fetch live NSW FuelCheck prices, clean them, and save into SQLite."""
    load_env_file()
    api_key = os.getenv("NSW_FUEL_API_KEY", "").strip()
    api_secret = os.getenv("NSW_FUEL_API_SECRET", "").strip()
    if not api_key or not api_secret:
        raise RuntimeError(
            "Missing NSW_FUEL_API_KEY or NSW_FUEL_API_SECRET in .env"
        )

    token = get_access_token(api_key, api_secret, client=client)
    payload = fetch_live_prices_payload(api_key, token, client=client)
    raw_df = payload_to_dataframe(payload)
    cleaned_df = clean_fuel_data(raw_df)
    return save_to_sqlite(cleaned_df, db_path=db_path)


if __name__ == "__main__":
    count = refresh_db_from_live_api()
    print(f"Loaded {count:,} LIVE NSW fuel prices into {DEFAULT_DB_PATH}")