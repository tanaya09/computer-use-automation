# Computer-Use Automation System

An LLM-driven browser automation system with deterministic replay, built for the interface.ai take-home assignment. An LLM (Gemini, via Google Cloud Vertex AI) discovers how to complete a banking task in a live web app; the successful run is recorded as a typed, reusable artifact; that artifact then replays deterministically, with no model in the loop, pausing for human approval before any irreversible action.

See `REPORT.md` for the full design write-up.

## What this does

1. Give it a goal in plain English (e.g. "log in, search for a member, transfer $50 from checking to savings").
2. Gemini observes the live app and decides what to click/type, step by step, until it reaches the point where money would actually move.
3. That successful run is converted into a saved JSON artifact: a typed, versioned "recipe" with inputs, steps, outputs, and a risk level per step.
4. The artifact can then be replayed with different inputs (a different member, a different amount) with zero LLM calls, deterministically, using Playwright.
5. Replay automatically pauses before any irreversible step and waits for a human to approve or cancel, on the same live browser session.

## Setup

### Prerequisites
- Python 3.10+
- A Google Cloud project with the Vertex AI API enabled and billing configured (this project was built and tested against a small student credit; costs are minimal, a full discovery run costs well under $0.50)
- The `gcloud` CLI installed and authenticated (`gcloud auth application-default login`)

### Install

```bash
git clone https://github.com/tanaya09/computer-use-automation.git
cd computer-use-automation

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
python -m playwright install chromium
```

### Configure

Open `src/agent/decide.py` and set your own Google Cloud project ID:

```python
PROJECT_ID = "your-project-id"
LOCATION = "us-central1"
```

No API keys are stored in this repo. Authentication is handled entirely through `gcloud auth application-default login`, which stores credentials outside the project directory.

## Running it (without live services)

The deterministic replay engine and the fake bank app require no external services or API calls, only the discovery step needs Gemini/Vertex AI. To explore the system without incurring any API cost:

```bash
# Terminal 1: start the local fake bank
python -m uvicorn app.main:app --reload --port 8000

# Terminal 2: run deterministic replay against a pre-recorded artifact
python -m tests.test_replay
```

This replays the hand-authored artifact at `artifacts/transfer_checking_to_savings.json` with no LLM calls.

## Demo path (full end-to-end, including live Gemini discovery)

```bash
# Terminal 1: start the local fake bank
python -m uvicorn app.main:app --reload --port 8000

# Terminal 2, step 1: run a real LLM-driven discovery
python -m tests.test_discovery
```

This opens a visible browser, has Gemini log in, search for member `10001`, and initiate a $50 transfer, stopping automatically at the "Confirm Transfer" screen. On success, it saves a new artifact to `artifacts/transfer_checking_to_savings_from_discovery.json`.

```bash
# Terminal 2, step 2: replay that discovered artifact, with a DIFFERENT member,
# and no LLM involved
python -m tests.test_replay
```

(Edit the `member_id` in `tests/test_replay.py` to `10002` and the artifact path to `transfer_checking_to_savings_from_discovery.json` to replay the Gemini-discovered artifact rather than the hand-authored one.)

```bash
# Terminal 2, step 3: exercise the human handoff (approve/cancel on the same session)
python -m tests.test_handoff
```

## Test data

The fake bank has four members with deterministic balances (`app/data.py`): `10001`, `10002`, `10003`, `10004`. Member ID `99999` is intentionally absent, to exercise the `MEMBER_NOT_FOUND` business-outcome path. Login is `testuser` / `testpass123`.

## Evidence

`/evidence/discovery/` — logs and a screenshot from a real Gemini-driven discovery run
`/evidence/replay/` — logs and screenshots from deterministic replay, including the human-approval and human-cancel paths
`/evidence/errors/` — a replay that hits `MEMBER_NOT_FOUND`, demonstrating the business-outcome vs. failure distinction

## Project structure

app/ fake local banking application (FastAPI)
src/
agent/ observe -> decide -> act discovery loop (Gemini)
schemas/ Pydantic artifact schema
recorder/ converts a discovery run into a saved artifact
replay/ deterministic replay engine (no LLM)
artifacts/ saved capability artifacts (JSON)
evidence/ discovery, replay, and error run logs/screenshots
tests/ manual test scripts used to exercise each piece
docs/ architecture diagram
REPORT.md design write-up
