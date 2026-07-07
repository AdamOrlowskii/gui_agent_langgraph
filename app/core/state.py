from __future__ import annotations
from typing import TypedDict, Any

class AgentState(TypedDict, total=False):
    goal: str
    step: int
    max_steps: int
    mode: str
    history: list[dict[str, Any]]
    done: bool
    final_message: str
    observation: dict[str, Any]
    llm_output: dict[str, Any]
    stagnation_count: int
    last_screen_hash: str | None
