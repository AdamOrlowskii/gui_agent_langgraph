from __future__ import annotations
from pydantic import BaseModel
from typing import Literal, Union

class ClickAction(BaseModel):
    tool: Literal["click"]
    x: int
    y: int
    reason: str = ""

class ClickElementAction(BaseModel):
    tool: Literal["click_element"]
    element_id: int
    reason: str = ""

class TypeTextAction(BaseModel):
    tool: Literal["type_text"]
    text: str
    reason: str = ""

class TypeIntoElementAction(BaseModel):
    tool: Literal["type_into_element"]
    element_id: int
    text: str
    reason: str = ""

class PressKeyAction(BaseModel):
    tool: Literal["press_key"]
    key: str
    reason: str = ""

class HotkeyAction(BaseModel):
    tool: Literal["hotkey"]
    keys: list[str]
    reason: str = ""

class WaitAction(BaseModel):
    tool: Literal["wait"]
    seconds: float = 1.0
    reason: str = ""

class FinishAction(BaseModel):
    tool: Literal["finish"]
    message: str = "done"

ActionUnion = Union[
    ClickAction,
    ClickElementAction,
    TypeTextAction,
    TypeIntoElementAction,
    PressKeyAction,
    HotkeyAction,
    WaitAction,
    FinishAction,
]
