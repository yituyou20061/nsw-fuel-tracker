import sqlite3
from pathlib import Path
from typing import Any

from src.db import DEFAULT_DB_PATH

DAY_NAMES = [
    "Sunday",
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
]


def _run_query(
    sql: str,
    params: tuple[Any, ...] = (),
    db_path: str | Path = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """Run a read-only SQL query and return rows as a list of dictionaries."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.execute(sql, params)
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def get_nsw_average_price(
    fuel_code: str,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> float | None:
    """Return the average NSW price (in cents/L) for a given fuel type."""
    sql = """
        SELECT ROUND(AVG(price), 2) AS avg_price
        FROM fuel_prices
        WHERE fuel_code = ?
    """
    rows = _run_query(sql, (fuel_code.strip().upper(),), db_path=db_path)
    return rows[0]["avg_price"] if rows else None


def get_cheapest_stations(
    location: str,
    fuel_code: str,
    limit: int = 10,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Find cheapest stations by suburb or postcode and calculate 50L savings."""
    clean_loc = location.strip()
    clean_fuel = fuel_code.strip().upper()
    nsw_avg = get_nsw_average_price(clean_fuel, db_path=db_path)

    sql = """
        WITH latest_per_station AS (
            SELECT
                station_name,
                address,
                suburb,
                postcode,
                brand,
                fuel_code,
                price_updated_at,
                price,
                ROW_NUMBER() OVER (
                    PARTITION BY station_name, address, fuel_code
                    ORDER BY price_updated_at DESC
                ) AS rn
            FROM fuel_prices
            WHERE fuel_code = ?
              AND (LOWER(suburb) = LOWER(?) OR postcode = ?)
        )
        SELECT
            station_name,
            address,
            suburb,
            postcode,
            brand,
            fuel_code,
            price_updated_at,
            price
        FROM latest_per_station
        WHERE rn = 1
        ORDER BY price ASC
        LIMIT ?
    """
    stations = _run_query(
        sql,
        (clean_fuel, clean_loc, clean_loc, limit),
        db_path=db_path,
    )

    for station in stations:
        if nsw_avg is not None:
            # Difference in cents/L * 50 litres / 100 cents per dollar
            savings = round((nsw_avg - station["price"]) * 50 / 100, 2)
        else:
            savings = 0.0
        station["savings_50l_dollars"] = savings

    return {
        "location": clean_loc,
        "fuel_code": clean_fuel,
        "nsw_avg_price": nsw_avg,
        "stations": stations,
    }


def get_cheapest_brands(
    fuel_code: str,
    limit: int = 10,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """Rank fuel brands by average price (cheapest first)."""
    sql = """
        SELECT
            brand,
            ROUND(AVG(price), 2) AS avg_price,
            COUNT(*) AS price_updates
        FROM fuel_prices
        WHERE fuel_code = ?
        GROUP BY brand
        ORDER BY avg_price ASC
        LIMIT ?
    """
    return _run_query(sql, (fuel_code.strip().upper(), limit), db_path=db_path)


def get_day_of_week_trends(
    fuel_code: str,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """Calculate average fuel price for each day of the week."""
    sql = """
        SELECT
            CAST(strftime('%w', price_updated_at) AS INTEGER) AS day_num,
            ROUND(AVG(price), 2) AS avg_price,
            COUNT(*) AS price_updates
        FROM fuel_prices
        WHERE fuel_code = ?
        GROUP BY day_num
        ORDER BY day_num ASC
    """
    rows = _run_query(sql, (fuel_code.strip().upper(),), db_path=db_path)
    for row in rows:
        row["day_name"] = DAY_NAMES[row["day_num"]]
    return rows


if __name__ == "__main__":
    result = get_cheapest_stations("Randwick", "E10", limit=5)
    print(f"NSW avg E10: {result['nsw_avg_price']} c/L")
    for s in result["stations"]:
        print(
            f"  {s['station_name']}: {s['price']} c/L "
            f"(50L savings: ${s['savings_50l_dollars']:+.2f})"
        )

    print("\nTop 5 cheapest brands for E10:")
    for b in get_cheapest_brands("E10", limit=5):
        print(f"  {b['brand']}: {b['avg_price']} c/L ({b['price_updates']} updates)")

    print("\nE10 average by day of week:")
    for d in get_day_of_week_trends("E10"):
        print(f"  {d['day_name']}: {d['avg_price']} c/L")