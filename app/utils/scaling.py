from dataclasses import dataclass

@dataclass
class ScreenMeta:
    original_width: int
    original_height: int
    model_width: int
    model_height: int

def map_model_to_screen(x: int, y: int, meta: ScreenMeta) -> tuple[int, int]:
    sx = int(x * meta.original_width / meta.model_width)
    sy = int(y * meta.original_height / meta.model_height)
    sx = max(0, min(meta.original_width - 1, sx))
    sy = max(0, min(meta.original_height - 1, sy))
    return sx, sy
