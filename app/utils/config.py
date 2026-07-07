from pydantic import BaseModel

class Settings(BaseModel):
    ollama_base_url: str = "http://localhost:11434"
    model: str = "qwen2.5vl:3b"
    mode: str = "auto"
    screenshot_max_side: int = 1000
    jpeg_quality: int = 75
    max_steps: int = 20
    action_delay: float = 0.12
    dry_run: bool = False
    structural_confidence_threshold: float = 0.60
    stagnation_limit: int = 3
    trace_path: str = "agent_trace.jsonl"
    tesseract_cmd: str | None = None
    retry_invalid_action_once: bool = True
