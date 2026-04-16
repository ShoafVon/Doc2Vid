"""Unified LLM API client supporting Qwen and Claude.

Both providers share a common interface. The LLM is used only for
script generation (text-only), so no GPU is needed.
"""

import json
from typing import Type

from pydantic import BaseModel

from app.config import settings


class LLMClient:
    def __init__(
        self,
        provider: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ):
        self.provider = provider or settings.llm_provider
        self.api_key = api_key or settings.llm_api_key
        self.base_url = base_url or settings.llm_base_url
        self.model = model or settings.llm_model

        if self.provider == "qwen":
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(
                api_key=self.api_key,
                base_url=self.base_url or "https://dashscope.aliyuncs.com/compatible-mode/v1",
            )
        elif self.provider == "claude":
            from anthropic import AsyncAnthropic

            self._client = AsyncAnthropic(api_key=self.api_key)
        else:
            raise ValueError(f"Unknown LLM provider: {self.provider}")

    async def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.3,
        max_tokens: int = 8000,
    ) -> str:
        if self.provider == "qwen":
            response = await self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content or ""
        elif self.provider == "claude":
            response = await self._client.messages.create(
                model=self.model,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return response.content[0].text if response.content else ""
        else:
            raise ValueError(f"Unknown provider: {self.provider}")

    async def chat_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_format: Type[BaseModel],
        temperature: float = 0.3,
        max_tokens: int = 8000,
    ) -> BaseModel:
        """Request structured JSON output and parse into a Pydantic model."""
        schema = response_format.model_json_schema()
        format_prompt = (
            f"\n\nYou must output ONLY valid JSON matching this schema. "
            f"Do not include any text before or after the JSON.\n"
            f"Schema: {json.dumps(schema, ensure_ascii=False)}"
        )
        raw = await self.chat(
            system_prompt,
            user_prompt + format_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        # Try to extract JSON from the response
        json_str = _extract_json(raw)
        return response_format.model_validate_json(json_str)


def _extract_json(text: str) -> str:
    """Extract JSON from LLM response, handling markdown code fences."""
    text = text.strip()
    # Handle ```json ... ``` blocks
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first line (```json or ```) and last line (```)
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines)
    return text
