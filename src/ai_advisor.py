import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from google import genai

from src.db import DEFAULT_DB_PATH
from src.live_api import load_env_file
from src.queries import (
    get_cheapest_brands,
    get_cheapest_stations,
    get_day_of_week_trends,
)

FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
]
SYSTEM_RULES = (
    "You are a concise, helpful NSW Fuel Finder advisor for Australian drivers. "
    "Use ONLY the exact fuel data provided in the JSON context below. "
    "Never invent stations, suburbs, or prices. If the answer is not in the data, "
    "say so clearly. Input prices in DATA are in cents per litre (c/L), so divide "
    "by 100 and display all pump prices in dollars per litre (e.g. $1.939/L). "
    "50L savings are already in AUD. Keep answers short (2-4 sentences)."
)

def _call_gemini(prompt: str) -> str:
    """Send a grounded prompt to Gemini with automatic fallback on 503/429."""
    load_env_file()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY in .env or environment.")

    preferred = os.getenv("GEMINI_MODEL", "").strip()
    models = [preferred, *FALLBACK_MODELS] if preferred else FALLBACK_MODELS

    client = genai.Client(api_key=api_key)
    last_error: Exception | None = None
    for model in models:
        try:
            response = client.models.generate_content(model=model, contents=prompt)
            return (response.text or "").strip()
        except Exception as exc:
            last_error = exc
            if "503" in str(exc) or "429" in str(exc) or "UNAVAILABLE" in str(exc):
                continue
            raise
    raise RuntimeError(f"All Gemini models busy: {last_error}") from last_error


def build_grounded_context(
    location: str,
    fuel_code: str,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Gather real SQLite analytics to ground Gemini's response in facts."""
    cheapest = get_cheapest_stations(location, fuel_code, limit=5, db_path=db_path)
    brands = get_cheapest_brands(fuel_code, limit=5, db_path=db_path)
    trends = get_day_of_week_trends(fuel_code, db_path=db_path)
    return {
        "location": cheapest["location"],
        "fuel_code": cheapest["fuel_code"],
        "nsw_avg_price_cents": cheapest["nsw_avg_price"],
        "top_cheapest_local_stations": cheapest["stations"],
        "cheapest_nsw_brands": brands,
        "day_of_week_averages": trends,
    }


def get_fillup_verdict(
    location: str,
    fuel_code: str,
    db_path: str | Path = DEFAULT_DB_PATH,
    generate_fn: Callable[[str], str] | None = None,
) -> dict[str, Any]:
    """Generate a grounded fill-up recommendation for a suburb/postcode & fuel."""
    context = build_grounded_context(location, fuel_code, db_path=db_path)
    prompt = (
        f"{SYSTEM_RULES}\n\n"
        f"DATA:\n{json.dumps(context, indent=2)}\n\n"
        "TASK: Give a quick fill-up verdict for a driver in this area: "
        "state the cheapest station & price, how much they save on a 50L tank "
        "compared to the NSW average, and whether filling up now looks like a "
        "good deal."
    )
    runner = generate_fn or _call_gemini
    verdict = runner(prompt)
    return {
        "location": context["location"],
        "fuel_code": context["fuel_code"],
        "verdict": verdict,
        "stations_considered": len(context["top_cheapest_local_stations"]),
    }


def answer_fuel_question(
    question: str,
    location: str,
    fuel_code: str,
    db_path: str | Path = DEFAULT_DB_PATH,
    generate_fn: Callable[[str], str] | None = None,
) -> dict[str, Any]:
    """Answer a plain-English user question strictly from SQLite fuel data."""
    context = build_grounded_context(location, fuel_code, db_path=db_path)
    prompt = (
        f"{SYSTEM_RULES}\n\n"
        f"DATA:\n{json.dumps(context, indent=2)}\n\n"
        f"DRIVER QUESTION: {question.strip()}\n"
        "ANSWER:"
    )
    runner = generate_fn or _call_gemini
    answer = runner(prompt)
    return {
        "question": question.strip(),
        "location": context["location"],
        "fuel_code": context["fuel_code"],
        "answer": answer,
    }


if __name__ == "__main__":
    res = get_fillup_verdict("Randwick", "E10")
    print(f"Verdict ({res['location']} - {res['fuel_code']}):")
    print(res["verdict"])