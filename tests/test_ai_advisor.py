from pathlib import Path

from fastapi.testclient import TestClient

from src.ai_advisor import answer_fuel_question, get_fillup_verdict
from src.db import build_db_from_csv
from src.main import app


def test_ai_advisor_grounds_prompt_with_real_sql_data(tmp_path: Path):
    db_file = tmp_path / "ai_test.db"
    build_db_from_csv("data/sample_fuel.csv", db_path=db_file)
    captured_prompts: list[str] = []

    def fake_gemini(prompt: str) -> str:
        captured_prompts.append(prompt)
        return "Fill up at Metro Petroleum Randwick for 178.9 c/L."

    verdict_res = get_fillup_verdict(
        "Randwick", "E10", db_path=db_file, generate_fn=fake_gemini
    )
    assert "Metro Petroleum Randwick" in verdict_res["verdict"]
    assert verdict_res["stations_considered"] == 2
    # Confirm real SQL numbers were injected into Gemini's prompt
    assert "178.9" in captured_prompts[0]
    assert "182.61" in captured_prompts[0]

    ask_res = answer_fuel_question(
        "Which station is cheapest?",
        "Randwick",
        "E10",
        db_path=db_file,
        generate_fn=fake_gemini,
    )
    assert "Which station is cheapest?" in captured_prompts[1]
    assert ask_res["answer"] == "Fill up at Metro Petroleum Randwick for 178.9 c/L."


def test_api_advisor_and_ask_endpoints(tmp_path: Path):
    db_file = tmp_path / "ai_api_test.db"
    build_db_from_csv("data/sample_fuel.csv", db_path=db_file)

    old_db = app.state.db_path
    old_fn = app.state.ai_generate_fn
    app.state.db_path = db_file
    app.state.ai_generate_fn = lambda _prompt: "Mocked grounded Gemini reply."
    try:
        client = TestClient(app)

        adv = client.get(
            "/api/advisor", params={"location": "Randwick", "fuel": "E10"}
        )
        assert adv.status_code == 200
        assert adv.json()["verdict"] == "Mocked grounded Gemini reply."

        ask = client.post(
            "/api/ask",
            json={
                "question": "Is today cheap?",
                "location": "Randwick",
                "fuel": "E10",
            },
        )
        assert ask.status_code == 200
        assert ask.json()["answer"] == "Mocked grounded Gemini reply."
    finally:
        app.state.db_path = old_db
        app.state.ai_generate_fn = old_fn