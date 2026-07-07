from __future__ import annotations

import base64
import json
import re
from typing import Any

import httpx
from app.llm.prompts.system_prompt import SYSTEM_PROMPT


def _extract_json_block(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end >= start:
        text = text[start : end + 1]
    return text.strip()


def _trim_extra_closing_braces(text: str) -> str:
    opens = text.count("{")
    closes = text.count("}")
    while closes > opens and text.endswith("}"):
        text = text[:-1].rstrip()
        closes -= 1
    return text


def _remove_trailing_commas(text: str) -> str:
    return re.sub(r",(\s*[}\]])", r"\1", text)


def _repair_json_text(text: str) -> str:
    text = _extract_json_block(text)
    text = _trim_extra_closing_braces(text)
    text = _remove_trailing_commas(text)
    return text


def _extract_json_block(text: str) -> str:
    text = text.strip()

    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end >= start:
        text = text[start : end + 1].strip()

    return text


def _trim_extra_closing_braces(text: str) -> str:
    """
    Jeśli model dodał za dużo '}' na końcu, obetnij je tak,
    żeby liczba { i } się zgadzała.
    """
    opens = text.count("{")
    closes = text.count("}")
    while closes > opens and text.endswith("}"):
        text = text[:-1].rstrip()
        closes -= 1
    return text


def _remove_trailing_commas(text: str) -> str:
    return re.sub(r",(\s*[}\]])", r"\1", text)


def _repair_json_text(text: str) -> str:
    text = _extract_json_block(text)
    text = _trim_extra_closing_braces(text)
    text = _remove_trailing_commas(text)
    return text


class OllamaClient:
    def __init__(self, model: str, base_url: str):
        self.model = model
        self.base_url = base_url.rstrip("/")

    async def plan_structural(
        self, goal: str, history: list[dict], structural_json: str
    ) -> dict[str, Any]:
        prompt = (
            f"Goal: {goal}\n"
            f"History:\n{json.dumps(history[-8:], ensure_ascii=False)}\n\n"
            f"STRUCTURAL VIEW:\n{structural_json}\n\n"
            f"Choose the single best next action."
        )
        return await self._chat(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ]
        )

    async def plan_vision(
        self,
        goal: str,
        history: list[dict],
        image_bytes: bytes,
        structural_hint: str = "",
    ) -> dict[str, Any]:
        img_b64 = base64.b64encode(image_bytes).decode("utf-8")
        prompt = (
            f"Goal: {goal}\n"
            f"History:\n{json.dumps(history[-8:], ensure_ascii=False)}\n"
            f"{structural_hint}\n"
            f"Choose the single best next action."
        )
        return await self._chat(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt, "images": [img_b64]},
            ]
        )

    async def repair_action(
        self, invalid_action: dict, error_text: str
    ) -> dict[str, Any]:
        prompt = (
            "The previous action JSON was invalid.\n"
            f"Invalid action:\n{json.dumps(invalid_action, ensure_ascii=False)}\n"
            f"Validation error:\n{error_text}\n"
            "Return corrected JSON only."
        )
        return await self._chat(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ]
        )

    async def _chat(self, messages):
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
        }

        async with httpx.AsyncClient(timeout=120) as client:
            r = await client.post(f"{self.base_url}/api/chat", json=payload)

        if r.status_code >= 400:
            raise RuntimeError(
                f"Ollama request failed: {r.status_code}\nResponse body:\n{r.text}"
            )

        data = r.json()
        content = data["message"]["content"]

        if isinstance(content, dict):
            return content

        if not isinstance(content, str):
            raise RuntimeError(
                f"Unexpected Ollama response content type: {type(content)}"
            )

        raw = content.strip()

        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass

        repaired = _repair_json_text(raw)

        try:
            return json.loads(repaired)
        except json.JSONDecodeError as e:
            raise RuntimeError(
                "Model did not return valid JSON.\n"
                f"Raw content:\n{raw}\n\n"
                f"After repair attempt:\n{repaired}"
            ) from e
