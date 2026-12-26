from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, HTMLResponse

from src.db import DEFAULT_DB_PATH, build_db_from_csv
from src.queries import (
    get_cheapest_brands,
    get_cheapest_stations,
    get_day_of_week_trends,
    get_nsw_average_price,
)

FUEL_ALIASES = {"U95": "P95", "U98": "P98"}
STATIC_INDEX = Path("static/index.html")

app = FastAPI(
    title="NSW Fuel Tracker API",
    description="Find cheapest NSW fuel stations, 50L savings, and price trends.",
    version="0.1.0",
)
app.state.db_path = DEFAULT_DB_PATH


def normalize_fuel_code(fuel: str) -> str:
    """Normalize user fuel input (e.g. 'u98' -> 'P98', 'e10' -> 'E10')."""
    code = fuel.strip().upper()
    return FUEL_ALIASES.get(code, code)


def ensure_db_ready(db_path: Path) -> Path:
    """Auto-build the SQLite database if it doesn't exist yet."""
    if not db_path.exists():
        real_csv = Path("data/raw_fuel_history.csv")
        source = real_csv if real_csv.exists() else Path("data/sample_fuel.csv")
        build_db_from_csv(source, db_path=db_path)
    return db_path


@app.get("/health")
def health_check() -> dict[str, str]:
    """Simple liveness endpoint used by Cloud Run and monitoring tools."""
    return {"status": "ok"}


@app.get("/api/cheapest")
def api_cheapest(
    location: str = Query(
        ..., min_length=2, description="NSW suburb or 4-digit postcode"
    ),
    fuel: str = Query("E10", description="Fuel code (E10, U91, P95, P98, DL, PDL)"),
    limit: int = Query(10, ge=1, le=50),
) -> dict[str, Any]:
    """Return cheapest stations for a suburb/postcode and fuel type."""
    db_path = ensure_db_ready(Path(app.state.db_path))
    fuel_code = normalize_fuel_code(fuel)
    return get_cheapest_stations(location, fuel_code, limit=limit, db_path=db_path)


@app.get("/api/insights")
def api_insights(
    fuel: str = Query("E10", description="Fuel code (E10, U91, P95, P98, DL, PDL)"),
    limit: int = Query(8, ge=1, le=20),
) -> dict[str, Any]:
    """Return NSW average price, cheapest brands, and day-of-week trends."""
    db_path = ensure_db_ready(Path(app.state.db_path))
    fuel_code = normalize_fuel_code(fuel)
    return {
        "fuel_code": fuel_code,
        "nsw_avg_price": get_nsw_average_price(fuel_code, db_path=db_path),
        "cheapest_brands": get_cheapest_brands(fuel_code, limit=limit, db_path=db_path),
        "day_of_week_trends": get_day_of_week_trends(fuel_code, db_path=db_path),
    }


@app.get("/", response_model=None)
def serve_home() -> FileResponse | HTMLResponse:
    """Serve the interactive web UI (or a placeholder before index.html is created)."""
    if STATIC_INDEX.exists():
        return FileResponse(STATIC_INDEX)
    return HTMLResponse(
        "<h1>NSW Fuel Tracker API is running!</h1>"
        "<p>Visit <a href='/docs'>/docs</a> to test the API endpoints.</p>"
    )