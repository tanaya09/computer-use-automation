"""
Manual test: run the deterministic replay engine against the live
fake bank app, using the saved artifact. No LLM involved.
Expect it to stop right before "Confirm Transfer" (high_risk step).
"""

import json
from playwright.sync_api import sync_playwright
from src.schemas.artifact import Artifact
from src.replay.engine import replay_artifact

BASE_URL = "http://127.0.0.1:8000"


def run():
    with open("artifacts/transfer_checking_to_savings_from_discovery.json") as f:
        data = json.load(f)
    artifact = Artifact(**data)

    inputs = {
        "username": "testuser",
        "password": "testpass123",
        "member_id": "99999",
        "amount": "50",
    }
    

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=400)
        page = browser.new_page()

        result = replay_artifact(page, artifact, inputs, BASE_URL)
        page.screenshot(path="evidence/errors/member_not_found.png")
        print("REPLAY RESULT:", result)

        input("Press Enter to close the browser...")
        browser.close()


if __name__ == "__main__":
    run()