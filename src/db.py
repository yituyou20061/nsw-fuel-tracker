import sqlite3
from pathlib import Path

import pandas as pd

from src.ingest import load_and_clean_csv

DEFAULT_DB_PATH = Path("data/fuel.db")

COLUMN_MAP = {
    "ServiceStationName": "station_name",
    "Address": "address",
    "Suburb": "suburb",
    "Postcode": "postcode",
    "Brand": "brand",
    "FuelCode": "fuel_code",
    "PriceUpdatedDate": "price_updated_at",
    "Price": "price",
}


def save_to_sqlite(
    df: pd.DataFrame,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> int:
    """Load a cleaned fuel DataFrame into SQLite and return row count saved."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    to_save = df.rename(columns=COLUMN_MAP).copy()
    to_save["price_updated_at"] = pd.to_datetime(
        to_save["price_updated_at"]
    ).dt.strftime("%Y-%m-%d %H:%M:%S")

    conn = sqlite3.connect(db_path)
    try:
        to_save.to_sql("fuel_prices", conn, if_exists="replace", index=False)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_suburb_fuel "
            "ON fuel_prices (suburb, fuel_code)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_postcode_fuel "
            "ON fuel_prices (postcode, fuel_code)"
        )
        conn.commit()
    finally:
        conn.close()

    return len(to_save)


def build_db_from_csv(
    csv_path: str | Path,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> int:
    """Run the full pipeline: read CSV -> clean -> load into SQLite."""
    cleaned_df = load_and_clean_csv(csv_path)
    return save_to_sqlite(cleaned_df, db_path=db_path)


if __name__ == "__main__":
    real_csv = Path("data/raw_fuel_history.csv")
    source = real_csv if real_csv.exists() else Path("data/sample_fuel.csv")
    rows = build_db_from_csv(source)
    print(f"Loaded {rows:,} rows from {source} into {DEFAULT_DB_PATH}") 