from __future__ import annotations
import asyncio
import pyautogui
import pyperclip

pyautogui.FAILSAFE = True

class ActionExecutor:
    def __init__(self, dry_run: bool = False, action_delay: float = 0.12):
        self.dry_run = dry_run
        self.action_delay = action_delay

    async def click(self, x: int, y: int) -> str:
        if not self.dry_run:
            pyautogui.click(x=x, y=y)
        await asyncio.sleep(self.action_delay)
        return f"Clicked ({x},{y})"

    async def type_text(self, text: str) -> str:
        if not self.dry_run:
            pyautogui.write(text, interval=0.01)
        await asyncio.sleep(self.action_delay)
        return f"Typed {text!r}"

    async def paste_text(self, text: str) -> str:
        if not self.dry_run:
            pyperclip.copy(text)
            pyautogui.hotkey("ctrl", "v")
        await asyncio.sleep(self.action_delay)
        return "Pasted text"

    async def press_key(self, key: str) -> str:
        if not self.dry_run:
            pyautogui.press(key)
        await asyncio.sleep(self.action_delay)
        return f"Pressed {key}"

    async def hotkey(self, keys: list[str]) -> str:
        if not self.dry_run:
            pyautogui.hotkey(*keys)
        await asyncio.sleep(self.action_delay)
        return f"Hotkey {'+'.join(keys)}"

    async def wait(self, seconds: float) -> str:
        await asyncio.sleep(seconds)
        return f"Waited {seconds}s"
