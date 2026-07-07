from __future__ import annotations
import io
from PIL import Image, ImageDraw
from app.perception.models import StructuralPerception

def render_som_overlay(image_bytes: bytes, structural: StructuralPerception) -> bytes:
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    draw = ImageDraw.Draw(img)
    for el in structural.elements[:250]:
        x1,y1,x2,y2 = el.bbox
        draw.rectangle((x1,y1,x2,y2), outline="red", width=2)
        draw.text((x1+2,y1+2), str(el.id), fill="red")
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=85)
    return out.getvalue()
