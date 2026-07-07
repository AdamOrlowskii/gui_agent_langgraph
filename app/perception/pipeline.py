from __future__ import annotations

from dataclasses import dataclass, replace

from app.perception.screenshot import capture_and_prepare_screenshot
from app.perception.ocr_provider import OCRProvider
from app.perception.ui_tree_provider import UITreeProvider
from app.perception.models import StructuralPerception
from app.perception.merge import merge_structural
from app.perception.som import render_som_overlay
from app.utils.hash_utils import sha1_bytes
from app.utils.window_info import get_active_window_title


@dataclass
class PerceptionBundle:
    image_bytes: bytes
    image_hash: str
    screen_meta: object
    structural: StructuralPerception
    som_image_bytes: bytes | None
    strategy: str


class HybridPerceptionPipeline:
    def __init__(
        self,
        screenshot_max_side: int,
        jpeg_quality: int,
        threshold: float,
        tesseract_cmd: str | None = None,
    ):
        self.screenshot_max_side = screenshot_max_side
        self.jpeg_quality = jpeg_quality
        self.threshold = threshold
        self.ocr = OCRProvider(tesseract_cmd=tesseract_cmd)
        self.ui_tree = UITreeProvider()

    async def observe(self) -> PerceptionBundle:
        shot = capture_and_prepare_screenshot(
            self.screenshot_max_side,
            self.jpeg_quality,
        )

        # 1) screenshot zrobiony -> od razu próbujemy pobrać aktywne okno
        active_window = get_active_window_title()

        # 2) OCR i UI tree zbieramy osobno, żeby awaria jednego nie zabiła całej percepcji
        ocr_result = None
        tree_result = None

        try:
            ocr_result = await self.ocr.extract(shot.image_bytes)
        except Exception:
            ocr_result = None

        try:
            tree_result = await self.ui_tree.extract()
        except Exception:
            tree_result = None

        # 3) scalanie z fallbackami
        merged = self._build_structural_fallback(ocr_result, tree_result)

        # 4) dopisz aktywne okno do structural perception
        merged = self._inject_active_window(merged, active_window)

        # 5) wybór strategii
        strategy = (
            "structural"
            if merged.confidence >= self.threshold and len(merged.elements) > 0
            else "vision"
        )

        # 6) SoM overlay – jak padnie, to wracamy do gołego screena
        try:
            som = (
                render_som_overlay(shot.image_bytes, merged)
                if merged.elements
                else shot.image_bytes
            )
        except Exception:
            som = shot.image_bytes

        return PerceptionBundle(
            image_bytes=shot.image_bytes,
            image_hash=sha1_bytes(shot.image_bytes),
            screen_meta=shot.screen_meta,
            structural=merged,
            som_image_bytes=som,
            strategy=strategy,
        )

    def _build_structural_fallback(
        self,
        ocr_result,
        tree_result,
    ) -> StructuralPerception:
        """
        Buduje StructuralPerception nawet jeśli jedna z warstw padnie.
        Priorytet:
        - OCR + UI tree -> merge_structural
        - tylko OCR
        - tylko UI tree
        - nic -> pusty StructuralPerception
        """
        if ocr_result is not None and tree_result is not None:
            try:
                return merge_structural(ocr_result, tree_result)
            except Exception:
                pass

        if ocr_result is not None:
            fallback = self._coerce_to_structural(ocr_result)
            if fallback is not None:
                return fallback

        if tree_result is not None:
            fallback = self._coerce_to_structural(tree_result)
            if fallback is not None:
                return fallback

        return self._empty_structural()

    def _inject_active_window(
        self,
        structural: StructuralPerception,
        active_window: str | None,
    ) -> StructuralPerception:
        """
        Dopisuje active_window do StructuralPerception.
        Obsługuje:
        - dataclass
        - pydantic v2 (model_copy)
        - zwykły mutowalny obiekt
        """
        if structural is None:
            structural = self._empty_structural()

        # dataclass
        try:
            return replace(structural, active_window=active_window)
        except Exception:
            pass

        # pydantic v2
        try:
            if hasattr(structural, "model_copy"):
                return structural.model_copy(update={"active_window": active_window})
        except Exception:
            pass

        # zwykły obiekt mutowalny
        try:
            structural.active_window = active_window
            return structural
        except Exception:
            pass

        return structural

    def _coerce_to_structural(self, obj) -> StructuralPerception | None:
        """
        Próbuje zamienić wynik OCR/UI tree na StructuralPerception.
        Działa dla:
        - obiektu StructuralPerception
        - obiektu z polami elements/confidence/active_window
        - dicta z tymi polami
        """
        if obj is None:
            return None

        if isinstance(obj, StructuralPerception):
            return obj

        # dict-like
        if isinstance(obj, dict):
            try:
                return StructuralPerception(
                    elements=obj.get("elements", []) or [],
                    active_window=obj.get("active_window"),
                    confidence=float(obj.get("confidence", 0.0) or 0.0),
                )
            except Exception:
                return None

        # object-like
        try:
            elements = getattr(obj, "elements", [])
            confidence = float(getattr(obj, "confidence", 0.0) or 0.0)
            active_window = getattr(obj, "active_window", None)
            return StructuralPerception(
                elements=elements or [],
                active_window=active_window,
                confidence=confidence,
            )
        except Exception:
            return None

    def _empty_structural(self) -> StructuralPerception:
        return StructuralPerception(
            elements=[],
            active_window=None,
            confidence=0.0,
        )
