from __future__ import annotations
import json
from pathlib import Path
from typing import Any

class TraceLogger:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.write_text("", encoding="utf-8")

    def log(self, event: str, payload: dict[str, Any]):
        rec = {"event": event, **payload}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\\n")
