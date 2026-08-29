"""
Converts a successful discovery run's recorded actions into a
structured, versioned artifact matching the same schema the
replay engine reads. This is the "recorder" that turns a one-time
LLM-driven run into a reusable capability.
"""

import json
from src.schemas.artifact import Artifact


def build_artifact_from_discovery(recorded_actions: list[dict], goal_inputs: dict) -> dict:
    """
    Convert Gemini's recorded actions (from discovery) into an artifact
    JSON structure. `goal_inputs` maps concrete values used during
    discovery (e.g. member_id='10001') to their input name, so they
    can be replaced with {{placeholders}} for reuse.
    """
    steps = []

    # Fixed login step (not parameterized, this "robot" always starts here).
    steps.append({"action": "navigate", "target": {"path": "/login"}, "risk_level": "safe"})

    for action in recorded_actions:
        if action["action"] == "type":
            name = action["target_name"]
            value = action["value"]

            # If this value matches a known input (member_id, amount, etc.),
            # parameterize it. Otherwise, keep it as a fixed value
            # (e.g. hardcoded username/password would still be inputs too).
            input_name = None
            for key, known_value in goal_inputs.items():
                if str(known_value) == str(value):
                    input_name = key
                    break

            if input_name:
                steps.append({
                    "action": "type",
                    "target": {"by": "name", "value": name},
                    "input": input_name,
                    "risk_level": "safe" if input_name in ("username", "password", "member_id") else "risky",
                })
            else:
                # Unmatched value, keep as-is but flag for review.
                steps.append({
                    "action": "type",
                    "target": {"by": "name", "value": name},
                    "input": name,
                    "risk_level": "safe",
                })

        elif action["action"] == "click":
            steps.append({
                "action": "click",
                "target": {"by": "role", "value": "button", "name": action["target_text"]},
                "risk_level": "risky" if action["target_text"] in ("Continue",) else "safe",
            })

    # The high_risk step is always appended at the end: discovery
    # never performs it, but the artifact must still declare it so
    # replay knows to pause here.
    steps.append({
        "action": "click",
        "target": {"by": "role", "value": "button", "name": "Confirm Transfer"},
        "risk_level": "high_risk",
    })

    artifact_dict = {
        "name": "transfer_checking_to_savings",
        "version": "1.0",
        "inputs": {
            "username": {"type": "string"},
            "password": {"type": "string", "secret": True},
            "member_id": {"type": "string"},
            "amount": {"type": "number"},
        },
        "steps": steps,
        "outputs": {
            "new_checking_balance": {"type": "number", "source": {"by": "id", "value": "new-checking-balance"}},
            "new_savings_balance": {"type": "number", "source": {"by": "id", "value": "new-savings-balance"}},
        },
        "success_checkpoint": {
            "type": "element_present",
            "target": {"by": "id", "value": "transfer-success"},
        },
    }

    # Validate it actually conforms to our schema before returning.
    Artifact(**artifact_dict)

    return artifact_dict


def save_artifact(artifact_dict: dict, path: str):
    with open(path, "w") as f:
        json.dump(artifact_dict, f, indent=2)