"""
Sends the current observation + goal to Gemini and gets back exactly
one structured action to perform next. This is the "decide" step in
observe -> decide -> act.
"""

import json
from google import genai

PROJECT_ID = "tanaya-project-1"
LOCATION = "us-central1"
MODEL = "gemini-2.5-pro"

_client = genai.Client(vertexai=True, project=PROJECT_ID, location=LOCATION)

SYSTEM_INSTRUCTIONS = """You are an automation agent operating a web banking application.
You will be given a GOAL and the current page's OBSERVATION (inputs, buttons, links, headings).
You must respond with EXACTLY ONE next action as a JSON object, and nothing else, no explanation, no markdown formatting.

Valid action formats:
{"action": "type", "target_name": "<input name attribute>", "value": "<text to type>"}
{"action": "click", "target_text": "<visible button or link text>"}
{"action": "wait"}
{"action": "finish", "reason": "<why the goal is complete>"}

Rules:
- Only reference inputs/buttons/links that actually appear in the OBSERVATION.
- Never invent a target that isn't listed.
- If you see a heading indicating the goal state has been reached (e.g. a confirmation
  or success message), respond with "finish".
- If you see "Confirm Transfer" as a button, do NOT click it, that step requires human
  approval and is handled outside of you. Respond with "finish" once you see that button,
  since discovery of the flow up to that point is complete.
- Respond with ONLY the JSON object, no other text.
"""


def decide_next_action(goal: str, observation: str, history: list[str]) -> dict:
    history_text = "\n".join(history) if history else "(no actions yet)"

    prompt = f"""GOAL: {goal}

ACTIONS TAKEN SO FAR:
{history_text}

CURRENT OBSERVATION:
{observation}

Respond with the next action as JSON only."""

    response = _client.models.generate_content(
        model=MODEL,
        contents=SYSTEM_INSTRUCTIONS + "\n\n" + prompt,
    )

    text = response.text.strip()
    # Strip markdown code fences if the model added them anyway.
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"action": "error", "raw_response": text}