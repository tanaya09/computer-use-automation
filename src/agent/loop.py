"""
The observe -> decide -> act loop. This is where Gemini actually
drives the browser during discovery. Every successful action is
recorded so it can later be converted into an artifact (Phase 16).
"""

from playwright.sync_api import Page
from src.agent.observe import observe_page
from src.agent.decide import decide_next_action


class DiscoveryResult:
    def __init__(self, status: str, recorded_actions: list[dict], detail: str = ""):
        self.status = status  # "reached_high_risk_step" | "max_steps" | "error"
        self.recorded_actions = recorded_actions
        self.detail = detail


def run_discovery(page: Page, goal: str, max_steps: int = 15) -> DiscoveryResult:
    """
    Run the observe -> decide -> act loop until Gemini says "finish",
    or max_steps is hit.
    """
    history = []
    recorded_actions = []

    for step_num in range(1, max_steps + 1):
        observation = observe_page(page)
        print(f"[DEBUG] Current URL: {page.url}")
        decision = decide_next_action(goal, observation, history)

        print(f"\n--- Step {step_num} ---")
        print("OBSERVATION:\n", observation)
        print("DECISION:", decision)

        action_type = decision.get("action")

        if action_type == "finish":
            return DiscoveryResult(
                status="reached_high_risk_step",
                recorded_actions=recorded_actions,
                detail=decision.get("reason", "Gemini indicated the goal is complete."),
            )

        if action_type == "error":
            return DiscoveryResult(
                status="error",
                recorded_actions=recorded_actions,
                detail=f"Could not parse Gemini's response: {decision.get('raw_response')}",
            )

        try:
            if action_type == "type":
                name = decision["target_name"]
                value = decision["value"]
                page.locator(f"[name='{name}']").fill(value)
                recorded_actions.append({"action": "type", "target_name": name, "value": value})

            elif action_type == "click":
                text = decision["target_text"]
                page.get_by_role("button", name=text).click()
                recorded_actions.append({"action": "click", "target_text": text})

            elif action_type == "wait":
                page.wait_for_timeout(500)
                recorded_actions.append({"action": "wait"})

            else:
                return DiscoveryResult(
                    status="error",
                    recorded_actions=recorded_actions,
                    detail=f"Unknown action type: {action_type}",
                )

        except Exception as e:
            return DiscoveryResult(
                status="error",
                recorded_actions=recorded_actions,
                detail=f"Failed to execute action {decision}: {e}",
            )

        history.append(f"Step {step_num}: {decision}")

    return DiscoveryResult(
        status="max_steps",
        recorded_actions=recorded_actions,
        detail=f"Reached max_steps ({max_steps}) without finishing.",
    )