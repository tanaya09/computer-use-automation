"""
Deterministic replay engine.

Reads a saved artifact and a set of input parameters, then executes
the recorded steps against a live Playwright browser session.
No LLM is involved anywhere in this file, this is the production
execution path an AI agent would trigger.

Execution stops automatically before any step marked "high_risk",
returning a PAUSED result instead of executing it. Human-in-the-loop
approval (Phase 14) resumes on the SAME session via resume_after_approval.
"""

from playwright.sync_api import Page
from src.schemas.artifact import Artifact, Step


class ReplayResult:
    def __init__(self, status: str, outputs: dict | None = None, detail: str = "", pending_step: Step | None = None):
        self.status = status  # "success" | "paused_for_approval" | "business_outcome" | "failure"
        self.outputs = outputs or {}
        self.detail = detail
        self.pending_step = pending_step

    def __repr__(self):
        return f"ReplayResult(status={self.status!r}, outputs={self.outputs}, detail={self.detail!r})"


def _locate(page: Page, target):
    """Translate our semantic target spec into an actual Playwright locator."""
    if target.by == "name":
        return page.locator(f"[name='{target.value}']")
    if target.by == "role":
        return page.get_by_role(target.value, name=target.name)
    if target.by == "text":
        return page.get_by_text(target.value)
    if target.by == "id":
        return page.locator(f"#{target.value}")
    raise ValueError(f"Unsupported target: {target}")


def replay_artifact(page: Page, artifact: Artifact, inputs: dict, base_url: str) -> ReplayResult:
    """
    Execute an artifact's steps in order, substituting `inputs` where
    a step references one, and stopping before any high_risk step.
    """
    # --- Pre-flight input validation (before touching the browser at all) ---
    # Malformed input (e.g. a negative amount) is not a legitimate business
    # scenario, it's an invalid request, so we reject it immediately rather
    # than wasting a browser round-trip or relying on the target app to catch it.
    if "amount" in inputs:
        try:
            amount_val = float(inputs["amount"])
        except (ValueError, TypeError):
            return ReplayResult(status="failure", detail="Amount is not a valid number.")
        if amount_val <= 0:
            return ReplayResult(status="business_outcome", detail="INVALID_AMOUNT_PREFLIGHT")

    for step in artifact.steps:
        if step.risk_level == "high_risk":
            return ReplayResult(
                status="paused_for_approval",
                detail=f"Reached high-risk step '{step.action}' on {step.target}. Human approval required.",
                pending_step=step,
            )

        try:
            if step.action == "navigate":
                page.goto(base_url + step.target.path)

            elif step.action == "type":
                value = inputs.get(step.input)
                if value is None:
                    return ReplayResult(status="failure", detail=f"Missing required input: {step.input}")
                _locate(page, step.target).fill(str(value))

            elif step.action == "click":
                _locate(page, step.target).click()

            elif step.action == "wait":
                page.wait_for_timeout(500)

        except Exception as e:
            return ReplayResult(status="failure", detail=f"Step failed: {step.action} on {step.target} -> {e}")

        # After certain steps, the app may show a business outcome (not a crash).
        if page.locator("text=Member Not Found").count() > 0:
            return ReplayResult(status="business_outcome", detail="MEMBER_NOT_FOUND")
        if page.locator("text=Insufficient Funds").count() > 0:
            return ReplayResult(status="business_outcome", detail="INSUFFICIENT_FUNDS")
        if page.locator("text=Invalid amount").count() > 0:
            return ReplayResult(status="business_outcome", detail="INVALID_AMOUNT")

    return ReplayResult(status="failure", detail="Reached end of steps without hitting checkpoint or high_risk step.")


def resume_after_approval(page: Page, artifact: Artifact, pending_step: Step, approved: bool) -> ReplayResult:
    """
    Resume a paused replay after a human has reviewed the high_risk step.

    This operates on the SAME live Playwright page/session that was
    paused, satisfying the requirement that the human takes control
    of the live session rather than starting a fresh one.
    """
    if not approved:
        page.get_by_role("button", name="Cancel").click()
        return ReplayResult(status="business_outcome", detail="TRANSFER_CANCELLED_BY_HUMAN")

    try:
        _locate(page, pending_step.target).click()
    except Exception as e:
        return ReplayResult(status="failure", detail=f"Approved step failed: {e}")

    checkpoint = artifact.success_checkpoint
    if checkpoint.type == "element_present":
        if page.locator(f"#{checkpoint.target.value}").count() == 0:
            return ReplayResult(status="failure", detail="Checkpoint not reached after approval.")

    outputs = {}
    for name, spec in artifact.outputs.items():
        text = page.locator(f"#{spec.source.value}").inner_text()
        outputs[name] = text

    return ReplayResult(status="success", outputs=outputs, detail="Transfer approved and completed.")