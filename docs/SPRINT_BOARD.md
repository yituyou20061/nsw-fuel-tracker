# NSW Fuel Tracker — Sprint Board (Agile Backlog)

Work through these tickets in order. Check off each box `[x]` only after verifying it works.

---

## TICKET-0: Project Foundation, `.venv`, & GitHub Baseline (Status: In Progress)
**As a** consultant starting a greenfield project,  
**I want** a clean folder structure, `.gitignore`, `requirements.txt`, active `.venv`, and GitHub repo,  
**So that** the codebase is organized, secrets/junk files never leak to GitHub, and every teammate gets the exact same setup.

**Acceptance Criteria:**
- [x] Folders created (`data/`, `docs/`, `src/`, `static/`, `tests/`) and `GEMINI.md` updated.
- [x] `docs/SPRINT_BOARD.md`, `.gitignore`, and `requirements.txt` created.
- [x] Sprint 1–2 packages installed into `.venv` via `pip install -r requirements.txt`.
- [ ] Local Git repo initialized (`git init`), committed cleanly, and pushed to a new GitHub repo (`nsw-fuel-tracker`).

---

## TICKET-1: Ingest & Clean Official NSW FuelCheck CSV with `pandas` (Status: To Do)
**As a** data engineer,  
**I want** a Python pipeline that reads real NSW FuelCheck CSV data and cleans dirty/invalid rows,  
**So that** downstream SQL queries and drivers never see broken prices or malformed suburbs.

**Acceptance Criteria:**
- [ ] Real NSW FuelCheck CSV data added (plus a small committed sample CSV for automated tests).
- [ ] `src/ingest.py` cleans missing/negative/outlier prices, standardizes suburb names/postcodes, and parses timestamps using `pandas`.
- [ ] Unit tests in `tests/test_ingest.py` verify both valid and dirty rows pass `pytest -v`.

---

## TICKET-2: Load into SQLite & Write SQL Analytics Queries (Status: To Do)
**As a** data analyst,  
**I want** cleaned fuel prices stored in a SQLite database with reusable SQL queries,  
**So that** we can quickly find cheapest stations, 50L tank savings vs. NSW average, and cheapest brands/days of the week.

**Acceptance Criteria:**
- [ ] `src/db.py` loads the cleaned `pandas` DataFrame into `data/fuel.db` (`SQLite`).
- [ ] `src/queries.py` runs SQL queries for: cheapest stations by suburb/postcode & fuel type, 50L tank savings, and brand/day-of-week trends.
- [ ] Unit tests in `tests/test_queries.py` pass `pytest -v` and `ruff check .` cleanly.

---

## TICKET-3: FastAPI Backend & Interactive Driver Web UI (Status: To Do)
**As an** everyday Sydney/NSW driver,  
**I want** a clean web page where I pick my suburb/postcode and fuel type (`E10`, `U91`, `U95`, `U98`, `DL`),  
**So that** I can immediately see the cheapest stations near me, how much I save on a 50L tank, and price trends.

**Acceptance Criteria:**
- [ ] Feature branch created (`feat/web-ui`) following Git workflow.
- [ ] `src/main.py` serves `/health`, `/api/cheapest`, `/api/insights`, and the web UI at `/`.
- [ ] `static/index.html` lets users filter by suburb/postcode and fuel type and renders station results + chart.
- [ ] Automated API tests pass, Pull Request passes GitHub Actions CI, and branch is merged to `main`.

---

## TICKET-4: Plug in Live Service NSW FuelCheck API (Status: To Do)
**As a** driver looking to fill up right now,  
**I want** the app to refresh real-time station prices from the official Service NSW FuelCheck API,  
**So that** I see today's live pump prices instead of only historical CSV snapshots.

**Acceptance Criteria:**
- [ ] Service NSW developer API key stored safely in `.env` (ignored by Git!).
- [ ] `src/live_api.py` fetches live FuelCheck prices with `httpx` and loads them into the exact same SQLite tables.
- [ ] Existing SQL queries and UI work seamlessly with live data.

---

## TICKET-5: Grounded Gemini AI Fill-Up Advisor & Q&A (Status: To Do)
**As a** driver who wants quick, clear guidance,  
**I want** an AI advisor that summarizes whether today is a good day to fill up and answers plain-English questions,  
**So that** I don't have to interpret raw tables myself—without the AI ever hallucinating fake prices.

**Acceptance Criteria:**
- [ ] Gemini API key stored safely in `.env` (never committed to Git).
- [ ] `src/ai_advisor.py` passes real SQL results to Gemini (`google-genai`) for a fill-up verdict and grounded Q&A (`/api/ask`).
- [ ] Web UI displays the AI fill-up recommendation and an "Ask about NSW fuel prices" input box.

---

## TICKET-6: Containerize & Auto-Deploy (CI/CD) to GCP Cloud Run (Status: To Do)
**As a** delivery engineer,  
**I want** GitHub Actions to run linting/tests on every PR and automatically deploy to GCP Cloud Run when merged to `main`,  
**So that** updates go live reliably without running manual `gcloud run deploy` commands.

**Acceptance Criteria:**
- [ ] `Dockerfile` and `.dockerignore` package the app for Cloud Run (port `8080`).
- [ ] `.github/workflows/ci-cd.yml` runs `ruff` + `pytest` on PRs and auto-deploys on merge to `main`.
- [ ] Live Cloud Run HTTPS URL serves the web UI and API (with GCP budget alert active).