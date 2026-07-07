from __future__ import annotations

import re
from typing import Any


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _history_action_tools(history: list[dict[str, Any]]) -> list[str]:
    tools: list[str] = []
    for item in history:
        action = item.get("action", {}) or {}
        tool = action.get("tool")
        if isinstance(tool, str):
            tools.append(tool)
    return tools


def _history_actions(history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in history:
        action = item.get("action", {}) or {}
        if isinstance(action, dict):
            out.append(action)
    return out


def _has_pressed_win(history: list[dict[str, Any]]) -> bool:
    for action in _history_actions(history):
        if (
            action.get("tool") == "press_key"
            and str(action.get("key", "")).lower() == "win"
        ):
            return True
    return False


def _has_pressed_enter_after_appname(
    history: list[dict[str, Any]],
    app_name: str,
) -> bool:
    """
    Sprawdza, czy po wpisaniu nazwy aplikacji pojawił się enter.
    Nie potrzebujemy tu perfekcyjnej semantyki; wystarczy deterministyczna heurystyka.
    """
    app_name = _normalize(app_name)
    actions = _history_actions(history)

    for idx, action in enumerate(actions):
        if action.get("tool") == "type_text":
            txt = _normalize(str(action.get("text", "")))
            if txt == app_name:
                for next_action in actions[idx + 1 :]:
                    if (
                        next_action.get("tool") == "press_key"
                        and str(next_action.get("key", "")).lower() == "enter"
                    ):
                        return True
    return False


def _has_typed_exact(history: list[dict[str, Any]], text: str) -> bool:
    wanted = _normalize(text)
    for action in _history_actions(history):
        if action.get("tool") == "type_text":
            got = _normalize(str(action.get("text", "")))
            if got == wanted:
                return True
    return False


def _active_window_matches(active_window: str, app_name: str) -> bool:
    aw = _normalize(active_window)
    app = _normalize(app_name)
    if not aw:
        return False

    aliases = {
        "notepad": ["notepad", "notatnik"],
        "calculator": ["calculator", "kalkulator"],
        "paint": ["paint"],
        "visual studio code": ["visual studio code", "vs code", "code"],
    }

    candidates = aliases.get(app, [app])
    return any(c in aw for c in candidates)


def _extract_quoted_or_after_type(goal: str, app_name: str) -> str | None:
    """
    Próbuje wyciągnąć payload tekstowy do wpisania po uruchomieniu aplikacji.
    Obsługuje m.in.:
    - open notepad and type hello world
    - open notepad and write hello world
    - open notepad and enter hello world
    - open notepad, type "hello world"
    - otwórz notatnik i wpisz hello world
    - uruchom notepad i wpisz "hello world"
    """
    g = goal.strip()

    patterns = [
        r"""(?:type|write|enter)\s+["']([^"']+)["']""",
        r"""(?:wpisz|napisz|wprowadź)\s+["']([^"']+)["']""",
        r"""(?:type|write|enter)\s+(.+)$""",
        r"""(?:wpisz|napisz|wprowadź)\s+(.+)$""",
    ]

    for pattern in patterns:
        m = re.search(pattern, g, flags=re.IGNORECASE)
        if m:
            text = m.group(1).strip()
            text = re.sub(
                rf"^(?:in|into)\s+{re.escape(app_name)}\s+",
                "",
                text,
                flags=re.IGNORECASE,
            )
            text = text.strip(" .,:;")
            if text:
                return text

    return None


def _extract_app(goal: str) -> tuple[str | None, str | None]:
    """
    Zwraca:
      (app_name, payload_text)
    app_name w formie kanonicznej:
      - notepad
      - calculator
      - paint
      - visual studio code
    """
    g = _normalize(goal)

    app_aliases = {
        "notepad": ["notepad", "notatnik"],
        "calculator": ["calculator", "calc", "kalkulator"],
        "paint": ["paint", "mspaint"],
        "visual studio code": ["visual studio code", "vs code", "vscode", "code"],
    }

    matched_app: str | None = None
    for canonical, aliases in app_aliases.items():
        if any(alias in g for alias in aliases):
            matched_app = canonical
            break

    if not matched_app:
        return None, None

    payload = _extract_quoted_or_after_type(goal, matched_app)
    return matched_app, payload


def _open_app_sequence(
    app_name: str,
    payload_text: str | None,
    history: list[dict[str, Any]],
    active_window: str,
) -> dict[str, Any]:
    """
    Deterministyczny flow:
    1. Win
    2. type_text(app_name)
    3. Enter
    4. czekaj aż pojawi się aktywne okno aplikacji
    5. jeśli jest payload -> wpisz payload
    6. finish
    """
    if not _has_pressed_win(history):
        return {
            "thought": f"Open Start to launch {app_name}.",
            "action": {
                "tool": "press_key",
                "key": "win",
            },
        }

    if not _has_typed_exact(history, app_name):
        return {
            "thought": f"Type the application name {app_name} into Start search.",
            "action": {
                "tool": "type_text",
                "text": app_name,
            },
        }

    if not _has_pressed_enter_after_appname(history, app_name):
        return {
            "thought": f"Confirm launching {app_name}.",
            "action": {
                "tool": "press_key",
                "key": "enter",
            },
        }

    if not _active_window_matches(active_window, app_name):
        return {
            "thought": f"Wait for {app_name} window to become active.",
            "action": {
                "tool": "wait",
                "seconds": 1.0,
            },
        }

    if payload_text:
        if not _has_typed_exact(history, payload_text):
            return {
                "thought": f"Type the requested text into {app_name}.",
                "action": {
                    "tool": "type_text",
                    "text": payload_text,
                },
            }

    if payload_text:
        msg = f"Opened {app_name} and typed the requested text."
    else:
        msg = f"Opened {app_name}."

    return {
        "thought": f"The requested application task for {app_name} is complete.",
        "action": {
            "tool": "finish",
            "message": msg,
        },
    }


def maybe_plan_builtin(
    goal: str,
    history: list[dict[str, Any]],
    active_window: str = "",
) -> dict[str, Any] | None:
    """
    Zwraca gotowy plan-akcję dla prostych, deterministycznych tasków GUI,
    albo None jeśli task nie pasuje do builtina.

    Aktualnie obsługuje:
    - Notepad / Notatnik
    - Calculator / Kalkulator
    - Paint
    - Visual Studio Code / VS Code

    Przykłady:
    - "open notepad and type hello world"
    - "otwórz notatnik i wpisz hello world"
    - "open calculator"
    - "open paint"
    - "open vscode"
    """
    app_name, payload = _extract_app(goal)
    if not app_name:
        return None

    return _open_app_sequence(
        app_name=app_name,
        payload_text=payload,
        history=history,
        active_window=active_window,
    )
