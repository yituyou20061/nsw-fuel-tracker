from pathlib import Path

import pandas as pd

MIN_PRICE_CENTS = 50.0
MAX_PRICE_CENTS = 400.0


def clean_fuel_data(df: pd.DataFrame) -> pd.DataFrame:
    """Clean raw NSW FuelCheck rows and standardize columns."""
    cleaned = df.copy()

    # 1. Convert Price to numbers and drop missing or unrealistic prices
    cleaned["Price"] = pd.to_numeric(cleaned["Price"], errors="coerce")
    cleaned = cleaned.dropna(subset=["Price"])
    cleaned = cleaned[
        (cleaned["Price"] >= MIN_PRICE_CENTS)
        & (cleaned["Price"] <= MAX_PRICE_CENTS)
    ]

    # 2. Standardize text columns (trim spaces & normalize casing)
    cleaned["Suburb"] = cleaned["Suburb"].astype(str).str.strip().str.title()
    cleaned["FuelCode"] = cleaned["FuelCode"].astype(str).str.strip().str.upper()

    # 3. Store Postcode as a clean 4-digit string (not a math number)
    cleaned["Postcode"] = (
        cleaned["Postcode"]
        .astype(str)
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
        .str.zfill(4)
    )

    # 4. Parse timestamps into real datetime objects and drop invalid dates
    cleaned["PriceUpdatedDate"] = pd.to_datetime(
        cleaned["PriceUpdatedDate"], format="mixed", errors="coerce"
    )
    cleaned = cleaned.dropna(subset=["PriceUpdatedDate"])

    # 5. Reset row numbers cleanly (0, 1, 2, ...) after dropping bad rows
    return cleaned.reset_index(drop=True)


def load_and_clean_csv(filepath: str | Path) -> pd.DataFrame:
    """Read a FuelCheck CSV file from disk and return the cleaned DataFrame."""
    raw_df = pd.read_csv(filepath)
    return clean_fuel_data(raw_df)


if __name__ == "__main__":
    sample_clean = load_and_clean_csv("data/sample_fuel.csv")
    print(f"Sample CSV cleaned: {len(sample_clean)} valid rows")
    print(
        sample_clean[["ServiceStationName", "Suburb", "Postcode", "FuelCode", "Price"]]
    )