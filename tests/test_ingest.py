import pandas as pd

from src.ingest import clean_fuel_data, load_and_clean_csv


def test_load_and_clean_sample_csv():
    df = load_and_clean_csv("data/sample_fuel.csv")

    # 16 raw rows minus 3 dirty rows (blank, 999.9, -50.0) = 13 valid rows
    assert len(df) == 13
    assert df["Price"].min() >= 50.0
    assert df["Price"].max() <= 400.0

    # Suburbs are standardized (no ALL CAPS or extra spaces left)
    suburbs = set(df["Suburb"])
    assert "Randwick" in suburbs
    assert "RANDWICK" not in suburbs
    assert " randwick " not in suburbs

    # Dates were parsed into real datetime values (not plain text)
    assert pd.api.types.is_datetime64_any_dtype(df["PriceUpdatedDate"])


def test_clean_fuel_data_handles_dirty_rows():
    raw_df = pd.DataFrame(
        [
            {
                "ServiceStationName": "Good Station",
                "Address": "1 Main St",
                "Suburb": "  bondi junction ",
                "Postcode": 2022.0,
                "Brand": "BP",
                "FuelCode": " e10 ",
                "PriceUpdatedDate": "11/1/26 2:29",
                "Price": "185.9",
            },
            {
                "ServiceStationName": "Negative Price",
                "Address": "2 Main St",
                "Suburb": "Randwick",
                "Postcode": 2031,
                "Brand": "BP",
                "FuelCode": "E10",
                "PriceUpdatedDate": "2026-12-14 08:15:00",
                "Price": -10.0,
            },
            {
                "ServiceStationName": "Bad Date",
                "Address": "3 Main St",
                "Suburb": "Randwick",
                "Postcode": 2031,
                "Brand": "BP",
                "FuelCode": "E10",
                "PriceUpdatedDate": "not-a-date",
                "Price": 180.0,
            },
        ]
    )

    cleaned = clean_fuel_data(raw_df)

    assert len(cleaned) == 1
    assert cleaned.loc[0, "Suburb"] == "Bondi Junction"
    assert cleaned.loc[0, "Postcode"] == "2022"
    assert cleaned.loc[0, "FuelCode"] == "E10"
    assert cleaned.loc[0, "Price"] == 185.9