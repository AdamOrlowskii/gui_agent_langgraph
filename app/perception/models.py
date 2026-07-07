from __future__ import annotations
from pydantic import BaseModel, Field

class UIElement(BaseModel):
    id: int
    type: str
    text: str = ""
    bbox: tuple[int, int, int, int]
    confidence: float = 0.5
    source: str = ""

class StructuralPerception(BaseModel):
    elements: list[UIElement] = Field(default_factory=list)
    source: list[str] = Field(default_factory=list)
    confidence: float = 0.0
    active_window: str | None = None
    raw_text: str = ""
