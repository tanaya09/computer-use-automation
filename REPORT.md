# REPORT.md
![Architecture diagram](docs/architecture.svg)ko

## 1. Architecture

The system is a single Python process with four independent layers: a target application, a discovery agent, an artifact schema, and a deterministic replay engine.

- **Target application** (`app/`): a local FastAPI banking app (login, member search, transfer, confirmation) built specifically for this project. Running it locally, rather than against a public site, avoids any terms-of-service or rate-limit concerns while still exercising a realistic multi-step flow (search → detail → action → confirmation).
- **Discovery agent** (`src/agent/`): an observe → decide → act loop. `observe.py` converts the live page into a plain-text list of inputs, buttons, links, and headings (an accessibility-style view, not a screenshot). `decide.py` sends this observation plus the goal to Gemini (via Vertex AI) and gets back exactly one structured JSON action. `loop.py` executes that action with Playwright and repeats.
- **Artifact schema** (`src/schemas/artifact.py`): Pydantic models defining the reusable capability contract (see Section 2).
- **Recorder** (`src/recorder/convert.py`): converts a successful discovery run's recorded actions into a schema-valid artifact, parameterizing values that came from the goal's inputs (member ID, amount) rather than hardcoding them.
- **Replay engine** (`src/replay/engine.py`): reads a saved artifact and a set of inputs, and executes the steps with Playwright with no LLM involved. It stops automatically before any `high_risk` step and exposes a separate `resume_after_approval` function for the human-in-the-loop handoff.

I chose a single Python process over multiple services because the project's scope (one capability, one target surface) doesn't justify the operational overhead of network boundaries between components. The four layers are still cleanly separated by module and by data contract (the artifact JSON), so splitting them into services later would not require redesigning the core abstractions.

## 2. Artifact schema

The artifact is the reusable "recipe" that decouples the one-time discovery run from every future invocation. It is deliberately self-contained: a calling agent or human reviewer should be able to understand the capability's contract from this file alone, without cross-referencing anything else.

Each artifact has:
- `inputs`: typed parameters the caller supplies per invocation (e.g. `member_id`, `amount`). Login credentials are inputs too, not hardcoded, so the same artifact could serve different tenants with different credentials. `password` is marked `secret: true`, meaning it is used to log in but never written into any saved artifact, log, or evidence file.
- `steps`: an ordered list of actions. Each step declares its action type (`navigate`, `type`, `click`, `wait`), how its target element is identified, and a `risk_level`.
- `risk_level` per step (`safe`, `risky`, `high_risk`): this is the safety classification (see Section 6), kept inline in the same file rather than a separate policy file. For a single-capability implementation this keeps the contract self-contained; at scale I would extract shared risk rules into a separate policy referenced by artifacts, so the classification logic isn't duplicated across many artifacts.
- `outputs`: typed values the caller gets back (new checking and savings balances), with the page element each is read from.
- `success_checkpoint`: the condition that confirms the flow actually reached its intended end state, not just that the last click didn't crash.

Target elements are identified semantically (`by: name`, `by: role`, `by: text`, `by: id`) rather than by position or raw CSS selectors, discussed further in Section 3.

## 3. Determinism & error handling

Replay is deterministic because every decision is pre-recorded in the artifact; the replay engine never asks a model what to do next; it only asks "does the semantic target described in this step exist on the current page." Two design choices support this:

- **Semantic, not positional, targeting.** Elements are found by name attribute, ARIA role and accessible name, or visible text, never by index or CSS class. This is the same targeting strategy discovery used to find elements no test IDs, so a capability discovered by the agent and one written by hand are structurally interchangeable, and both are more resilient to layout changes than positional selectors.
- **Pre-flight input validation.** Before touching the browser at all, the engine rejects invalid inputs it can already reason about (e.g. a negative or zero transfer amount) as a `business_outcome`, rather than wasting a browser round-trip or relying on the target application to catch it.

The result contract distinguishes three outcome classes, which I treat as the single most important design decision in the replay engine:

- **Business outcomes** — legitimate answers the caller needs, not failures: `MEMBER_NOT_FOUND`, `INSUFFICIENT_FUNDS`, `INVALID_AMOUNT` (caught by the app) and `INVALID_AMOUNT_PREFLIGHT` (caught before the app is even reached).
- **Recoverable conditions** — currently limited to the pre-flight validation short-circuit; a production version would add explicit retry/backoff for transient load failures.
- **Hard failures** — an unexpected exception (e.g. a target element is genuinely missing), returned with the step, the expected target, and the underlying error so it is debuggable.

Each result also reports which step it stopped at, so a caller (or a human reviewing a failure) can see exactly where the artifact diverged from expectations.

## 4. Heterogeneity & multi-tenant

I implemented against one concrete, clean-DOM surface, but the abstractions were chosen to extend beyond it.

**Surface abstraction.** The seam between "how we perceive/act on a surface" and "the recorded flow" is the `Target` object: `{by, value, name, path}`. For this project `by` is `name`, `role`, `text`, or `id`, resolved through Playwright's DOM/ARIA locators. For a legacy web app with no test IDs and non-semantic markup, the same `Target` shape would resolve through Playwright's accessibility-tree snapshot instead of DOM attributes, still exposing role and name, since even framesets and nested tables expose an accessibility tree. For a desktop app, `by` would extend to OS-level accessibility APIs (e.g. macOS Accessibility, Windows UIA), again keyed by role and name. The artifact's `steps` never need to change across these surfaces, only the resolver behind `_locate()` does, so the schema does not paint the project into a browser-only corner.

**Multi-tenant reuse.** Because credentials, member ID, and amount are all inputs rather than baked-in values, the same artifact already generalizes across users of one tenant, proven in testing by replaying the same artifact against different members. Extending this across tenants running the same vendor product would mean: (1) canonicalizing concrete routes into parameterized patterns (`/transfer/10001` → `/transfer/:member_id`), and (2) allowing a per-tenant override layer, e.g. a tenant-specific `target` override, when a tenant's branding changes an element's visible label but not its role. Drift across tenants/versions would be detected by running each artifact's checkpoint assertion on a schedule and flagging any tenant where the checkpoint fails, rather than only discovering drift when a live invocation fails.

## 5. Escalation & handoff

"Stuck" is detected structurally, not heuristically: any step whose `risk_level` is `high_risk` is a designed stopping point, not an error condition. `replay_artifact` returns `paused_for_approval` before executing that step, carrying the pending step and enough context (which artifact, which step, why it stopped) for a human to act on.

The human then reviews the state and calls `resume_after_approval` with an approve/reject decision. Critically, this function operates on the *same* Playwright `page` object that was paused, not a new session, so the human's decision is executed in the exact browser context the automation was already in. Approving clicks the pending high-risk element and reads back the declared outputs; rejecting clicks Cancel and returns a `business_outcome` of `TRANSFER_CANCELLED_BY_HUMAN`. Both paths were tested directly (see `/evidence/replay/`).

The same boundary is enforced during discovery: Gemini is explicitly instructed to stop and report "finish" the moment it observes the high-risk confirmation control, rather than deciding on its own whether to click it. This means the high-risk action is never fully automated end-to-end, in either the LLM-driven discovery path or the deterministic replay path; a human is structurally required either way.

The current operator interface is a bare terminal prompt (approve/cancel), deliberately minimal per the assignment's scope note. A real operator console would additionally show the live session visually and let the human take manual control of intermediate steps, not just the final gate; the pause/resume seam already supports this, since the browser session is not torn down while paused.

## 6. Safety

Guardrails operate at two levels:

- **Pre-flight input validation**: malformed inputs (negative/zero amounts) are rejected before any browser interaction, since they are not a legitimate business scenario.
- **Per-step risk classification**: every step is `safe` (executes automatically), `risky` (executes but represents a staged, still-reversible state, e.g. entering an amount or reaching a preview screen), or `high_risk` (the sole state-changing, irreversible action, gated behind human approval).

The classification is based on reversibility, not arbitrary judgment: everything up through "Continue" only computes and displays a preview; nothing in the target application's state actually changes until "Confirm Transfer" executes. That is the one step that mutates account balances, so it is the only one that requires a human decision.

Secrets are never persisted: `password` is marked `secret` in the artifact schema, is used only in-memory during a run, and is not written into artifacts, logs, or evidence files.

**Limits.** The allowlist here is implicit (only the fake bank's own routes and known button/input names are ever targeted); a production version would need an explicit, configurable allowlist of permitted domains and action types, since a real deployment spans hundreds of tenant apps rather than one known target. Risk classification is also currently manual, set at artifact-authoring or discovery time, rather than derived from a general rule (e.g. "any step that follows a database write is high_risk"); a more mature version would infer risk level from action semantics rather than requiring it to be declared per step.

## 7. Cuts

- **Multi-tenant and legacy/desktop support are design-only**, not implemented, per the assignment's own scope guidance (Section 3.7 asks for a credible design, not an implementation).
- **The operator console is a terminal prompt**, not a visual interface; the control-transfer mechanism itself is real (same session, real approve/cancel), but the human-facing surface is intentionally minimal.
- **No retry/backoff for transient failures** (slow loads, timeouts) beyond Playwright's default timeouts; a production version would add explicit wait-and-retry classified as "recoverable," separate from hard failures.
- **Risk classification is manual**, not inferred, discussed in Section 6.
- **The discovery agent picks its own transfer amount if the goal doesn't specify one** (found during testing); the goal is now written to always specify amounts, but a production system would need to explicitly reject or request an amount from the caller rather than let the model improvise a business-critical value.

With more time, I would build the confidence/approval stretch goal (scoring how reliably an artifact replays, gating unattended use on an approval state) next, since it directly extends the risk-classification and multi-tenant drift-detection ideas already in the design.
