from __future__ import annotations
import io
from dataclasses import dataclass
from PIL import Image, ImageGrab
from app.utils.scaling import ScreenMeta


@dataclass
class ScreenshotResult:
    image_bytes: bytes
    screen_meta: ScreenMeta


def _resize_preserving_aspect(img: Image.Image, max_side: int) -> Image.Image:
    w, h = img.size
    longest = max(w, h)
    if longest <= max_side:
        return img
    scale = max_side / float(longest)
    return img.resize(
        (max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS
    )


def _grab_with_pillow() -> Image.Image:
    return ImageGrab.grab()


def _grab_with_mss() -> Image.Image:
    import mss

    with mss.mss() as sct:
        monitor = sct.monitors[1]  # primary monitor
        raw = sct.grab(monitor)
        return Image.frombytes("RGB", raw.size, raw.rgb)


def capture_and_prepare_screenshot(
    max_side: int = 1000, jpeg_quality: int = 75
) -> ScreenshotResult:
    last_error = None

    for method in (_grab_with_pillow, _grab_with_mss):
        try:
            img = method()
            ow, oh = img.size
            resized = _resize_preserving_aspect(img, max_side)
            mw, mh = resized.size

            buf = io.BytesIO()
            resized.convert("RGB").save(
                buf, format="JPEG", quality=jpeg_quality, optimize=True
            )

            return ScreenshotResult(
                image_bytes=buf.getvalue(), screen_meta=ScreenMeta(ow, oh, mw, mh)
            )
        except Exception as e:
            last_error = e

    raise RuntimeError(f"Failed to capture screenshot with all backends: {last_error}")
