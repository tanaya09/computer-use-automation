"""
Real discovery run: Gemini observes the fake bank app and decides
actions step by step, with NO pre-written script telling it what to click.
On success, converts the recorded actions into a saved artifact.
"""

from playwright.sync_api import sync_playwright
from src.agent.loop import run_discovery
from src.recorder.convert import build_artifact_from_discovery, save_artifact

BASE_URL = "http://127.0.0.1:8000"

GOAL = """Log in with username 'testuser' and password 'testpass123'.
Then search for member ID 10001.
Then click the button to transfer money for that member.
Transfer exactly $50 from checking to savings.
Stop as soon as you see a 'Confirm Transfer' button, do not click it."""

# These are the concrete values used in THIS discovery run, used to
# figure out which typed values should become {{placeholders}} in the
# saved artifact (see build_artifact_from_discovery).
GOAL_INPUTS = {
    "username": "testuser",
    "password": "testpass123",
    "member_id": "10001",
    "amount": "50",
}


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=800)
        page = browser.new_page()
        page.goto(f"{BASE_URL}/login")

        result = run_discovery(page, GOAL, max_steps=15)

        print("\n\n=== DISCOVERY RESULT ===")
        print("Status:", result.status)
        print("Detail:", result.detail)
        print("Recorded actions:")
        for a in result.recorded_actions:
            print(" ", a)

        page.screenshot(path="evidence/discovery/final_state.png")

        if result.status == "reached_high_risk_step":
            artifact_dict = build_artifact_from_discovery(result.recorded_actions, GOAL_INPUTS)
            save_artifact(artifact_dict, "artifacts/transfer_checking_to_savings_from_discovery.json")
            print("\nArtifact saved to artifacts/transfer_checking_to_savings_from_discovery.json")

        input("\nPress Enter to close the browser...")
        browser.close()


if __name__ == "__main__":
    run()