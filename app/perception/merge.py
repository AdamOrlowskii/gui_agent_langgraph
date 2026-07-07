from __future__ import annotations
from app.perception.models import StructuralPerception, UIElement

def merge_structural(ocr: StructuralPerception, tree: StructuralPerception) -> StructuralPerception:
    elements = []
    seen = set()

    def add(el: UIElement):
        key = (el.type, el.text.strip().lower(), el.bbox)
        if key in seen:
            return
        seen.add(key)
        elements.append(el)

    for el in tree.elements:
        add(el)
    for el in ocr.elements:
        add(el)

    conf = max(ocr.confidence, tree.confidence)
    raw = (tree.raw_text + " " + ocr.raw_text).strip()
    return StructuralPerception(
        elements=elements,
        source=list(dict.fromkeys(tree.source + ocr.source)),
        confidence=conf,
        active_window=tree.active_window or ocr.active_window,
        raw_text=raw
    )
