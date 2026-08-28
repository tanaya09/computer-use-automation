"""
Manual test: full pause -> human decision -> resume flow.

This proves the human handoff mechanism (Phase 14): the automation
pauses before the high_risk step, a human reviews it, and either
approves (resuming on the SAME session to complete the transfer)
or cancels (resuming on the SAME session to abandon it).

No LLM involved yet, this is still testing deterministic replay + handoff.
"""

import json
from playwright.sync_api import sync_playwright
from src.schemas.artifact import Artifact
from src.replay.engine import replay_artifact, resume_after_approval

BASE_URL = "http://127.0.0.1:8000"


def run():
    with open("artifacts/transfer_checking_to_savings.json") as f:
        data = json.load(f)
    artifact = Artifact(**data)

    inputs = {
        "username": "testuser",
        "password": "testpass123",
        "member_id": "10003",  # David Brown this time, for variety
        "amount": "50",
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=400)
        page = browser.new_page()

        # Step 1: run until it pauses before the high-risk step.
        result = replay_artifact(page, artifact, inputs, BASE_URL)
        print("STEP 1 RESULT:", result)

        if result.status != "paused_for_approval":
            print("Did not pause as expected, stopping.")
            browser.close()
            return

        page.screenshot(path="evidence/replay/handoff_paused_state.png")

        # Step 2: simulate a human reviewing and deciding.
        decision = input("Approve this transfer? (y/n): ").strip().lower()
        print(f"DEBUG: you typed {decision!r}")
        approved = decision == "y"

        # Step 3: resume on the SAME page/session.
        final_result = resume_after_approval(page, artifact, result.pending_step, approved)
        print("FINAL RESULT:", final_result)

        page.screenshot(path="evidence/replay/handoff_final_state.png")

        input("Press Enter to close the browser...")
        browser.close()


if __name__ == "__main__":
    run()