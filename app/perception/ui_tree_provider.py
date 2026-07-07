from __future__ import annotations
from typing import List
from app.perception.models import StructuralPerception, UIElement

class UITreeProvider:
    def __init__(self):
        try:
            from pywinauto import Desktop
            self.Desktop = Desktop
        except Exception:
            self.Desktop = None

    async def extract(self) -> StructuralPerception:
        if self.Desktop is None:
            return StructuralPerception(elements=[], source=["ui_tree"], confidence=0.0, active_window=None)

        try:
            desktop = self.Desktop(backend="uia")
            win = desktop.get_active()
            rect = win.rectangle()
            active_window = getattr(win.element_info, "name", None) or "Unknown"
            elements: List[UIElement] = []
            idx = 1000

            try:
                descendants = win.descendants()
            except Exception:
                descendants = []

            for ctrl in descendants[:300]:
                try:
                    info = ctrl.element_info
                    name = (getattr(info, "name", "") or "").strip()
                    ctype = getattr(info, "control_type", "Control")
                    r = ctrl.rectangle()
                    x1, y1, x2, y2 = int(r.left), int(r.top), int(r.right), int(r.bottom)
                    if x2 <= x1 or y2 <= y1:
                        continue
                    if (x2 - x1) < 6 or (y2 - y1) < 6:
                        continue
                    elements.append(UIElement(
                        id=idx,
                        type=str(ctype),
                        text=name,
                        bbox=(x1, y1, x2, y2),
                        confidence=0.92,
                        source="ui_tree"
                    ))
                    idx += 1
                except Exception:
                    continue

            conf = 0.85 if elements else 0.0
            return StructuralPerception(
                elements=elements,
                source=["ui_tree"],
                confidence=conf,
                active_window=active_window,
                raw_text=""
            )
        except Exception:
            return StructuralPerception(elements=[], source=["ui_tree"], confidence=0.0, active_window=None)
