import logging
import os
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from src.ai_advisor import answer_fuel_question, get_fillup_verdict
from src.db import DEFAULT_DB_PATH, build_db_from_csv
from src.live_api import refresh_db_from_live_api
from src.queries import (
    get_cheapest_brands,
    get_cheapest_stations,
    get_day_of_week_trends,
    get_nsw_average_price,
)

logger = logging.getLogger(__name__)
FUEL_ALIASES = {"U95": "P95", "U98": "P98"}
STATIC_INDEX = Path("static/index.html")

app = FastAPI(
    title="NSW Fuel Tracker API",
    description="Find cheapest NSW fuel stations, 50L savings, and price trends.",
    version="0.2.0",
)
app.state.db_path = DEFAULT_DB_PATH
app.state.ai_generate_fn = None


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=300)
    location: str = Field("Randwick", min_length=2)
    fuel: str = Field("E10")


def normalize_fuel_code(fuel: str) -> str:
    """Normalize user fuel input (e.g. 'u98' -> 'P98', 'e10' -> 'E10')."""
    code = fuel.strip().upper()
    return FUEL_ALIASES.get(code, code)


def ensure_db_ready(db_path: Path) -> Path:
    """Auto-build SQLite DB from live API (if configured) or CSV fallback."""
    if not db_path.exists():
        if os.getenv("NSW_FUEL_API_KEY") and os.getenv("NSW_FUEL_API_SECRET"):
            try:
                refresh_db_from_live_api(db_path=db_path)
                return db_path
            except (httpx.HTTPError, RuntimeError, KeyError, ValueError) as exc:
                logger.warning("Live API load failed, using CSV fallback: %s", exc)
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


@app.get("/api/advisor")
def api_advisor(
    location: str = Query(
        ..., min_length=2, description="NSW suburb or 4-digit postcode"
    ),
    fuel: str = Query("E10", description="Fuel code (E10, U91, P95, P98, DL, PDL)"),
) -> dict[str, Any]:
    """Return a grounded Gemini AI fill-up recommendation."""
    db_path = ensure_db_ready(Path(app.state.db_path))
    fuel_code = normalize_fuel_code(fuel)
    try:
        return get_fillup_verdict(
            location,
            fuel_code,
            db_path=db_path,
            generate_fn=app.state.ai_generate_fn,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"AI advisor unavailable: {exc}"
        ) from exc


@app.post("/api/ask")
def api_ask(payload: AskRequest) -> dict[str, Any]:
    """Answer a plain-English driver question grounded in real SQLite data."""
    db_path = ensure_db_ready(Path(app.state.db_path))
    fuel_code = normalize_fuel_code(payload.fuel)
    try:
        return answer_fuel_question(
            payload.question,
            payload.location,
            fuel_code,
            db_path=db_path,
            generate_fn=app.state.ai_generate_fn,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"AI advisor unavailable: {exc}"
        ) from exc


@app.get("/", response_model=None)
def serve_home() -> FileResponse | HTMLResponse:
    """Serve the interactive web UI (or a placeholder before index.html is created)."""
    if STATIC_INDEX.exists():
        return FileResponse(STATIC_INDEX)
    return HTMLResponse(
        "<h1>NSW Fuel Tracker API is running!</h1>"
        "<p>Visit <a href='/docs'>/docs</a> to test the API endpoints.</p>"
    )