"""
Pydantic models defining the structure of a capability artifact.

An artifact is the reusable "recipe" produced by a successful discovery
run. It is typed, versioned, and self-contained: it includes not just
the steps, but the inputs it needs, the outputs it returns, its success
checkpoint, and a risk_level per step for the safety model.
"""

from typing import Literal, Optional
from pydantic import BaseModel


class InputSpec(BaseModel):
    type: Literal["string", "number"]
    secret: bool = False  # if True, never persisted to logs/evidence


class Target(BaseModel):
    by: Optional[Literal["name", "role", "text", "id"]] = None
    value: Optional[str] = None
    name: Optional[str] = None  # used with by="role", e.g. button's accessible name
    path: Optional[str] = None  # used with action="navigate"


class Step(BaseModel):
    action: Literal["navigate", "type", "click", "wait", "read"]
    target: Target
    input: Optional[str] = None  # name of the input this step consumes, if any
    risk_level: Literal["safe", "risky", "high_risk"]


class OutputSpec(BaseModel):
    type: Literal["string", "number"]
    source: Target


class Checkpoint(BaseModel):
    type: Literal["element_present", "text_present"]
    target: Optional[Target] = None
    value: Optional[str] = None


class Artifact(BaseModel):
    name: str
    version: str
    inputs: dict[str, InputSpec]
    steps: list[Step]
    outputs: dict[str, OutputSpec]
    success_checkpoint: Checkpoint
