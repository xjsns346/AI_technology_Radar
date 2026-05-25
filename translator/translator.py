"""Translator — LLM 英→简中翻译，保留技术术语"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from api.app.services.llm_client import LLMClient

TRANSLATOR_SYSTEM = """You are an AI technical literature translator. Translate English to Simplified Chinese (简体中文).

Rules:
1. Technical terms: keep the English original and append Chinese annotation in parentheses, e.g. "transformer（变换器）", "attention mechanism（注意力机制）"
2. Preserve Markdown formatting exactly as-is — do not alter headers, lists, links, or code blocks
3. Academic paper titles: keep the original flavor, do not force literal translation — prefer natural Chinese academic style
4. Be concise but faithful. Prefer accuracy over elegance.

Return JSON:
{
  "title_zh": "<translated title>",
  "summary_zh": "<translated summary>",
  "content_zh": "<translated content>"
}

If any field is empty or not provided, return an empty string for it."""


class Translator:
    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    async def translate(
        self,
        title: str = "",
        summary: str = "",
        content: str = "",
    ) -> dict:
        user_msg = (
            f"Title:\n{title[:500]}\n\n"
            f"Summary:\n{summary[:1000]}\n\n"
            f"Content:\n{content[:3000]}"
        )

        return await self.llm.chat_json(
            messages=[
                {"role": "system", "content": TRANSLATOR_SYSTEM},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.1,
            max_tokens=2048,
        )
