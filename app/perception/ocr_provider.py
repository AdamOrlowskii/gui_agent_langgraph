from __future__ import annotations
import io
from PIL import Image
import pytesseract
from pytesseract import Output
from app.perception.models import StructuralPerception, UIElement

class OCRProvider:
    def __init__(self, tesseract_cmd: str | None = None):
        if tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    async def extract(self, image_bytes: bytes) -> StructuralPerception:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        data = pytesseract.image_to_data(img, output_type=Output.DICT)
        elements = []
        raw_text_parts = []
        idx = 1
        confs = []

        n = len(data["text"])
        for i in range(n):
            text = (data["text"][i] or "").strip()
            try:
                conf = float(data["conf"][i])
            except Exception:
                conf = -1
            if not text or conf < 35:
                continue
            x, y, w, h = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
            elements.append(UIElement(
                id=idx,
                type="ocr_text",
                text=text,
                bbox=(x, y, x + w, y + h),
                confidence=min(max(conf / 100.0, 0.0), 1.0),
                source="ocr"
            ))
            raw_text_parts.append(text)
            confs.append(conf / 100.0)
            idx += 1

        confidence = sum(confs) / len(confs) if confs else 0.0
        return StructuralPerception(
            elements=elements,
            source=["ocr"],
            confidence=confidence,
            raw_text=" ".join(raw_text_parts)
        )
