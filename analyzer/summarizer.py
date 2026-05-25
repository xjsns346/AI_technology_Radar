"""Summarizer — LLM 结构化摘要

输入：CleanedArticle
输出：摘要文本 + 结构化字段
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from api.app.schemas.contracts import CleanedArticle
    from api.app.services.llm_client import LLMClient

SUMMARIZER_SYSTEM = """You are an AI technology digest writer. Summarize the given content in a structured way.

Return JSON:
{
  "topic": "<one-line topic description>",
  "methods": "<key methods or approaches used>",
  "results": "<key results or capabilities>",
  "highlights": "<most notable/impressive aspects>",
  "risks_or_limitations": "<noted risks, limitations, or concerns>",
  "summary": "<2-3 sentence executive summary>"
}"""


class Summarizer:
    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    async def summarize(self, article: CleanedArticle) -> str:
        user_msg = self._build_prompt(article)

        data = await self.llm.chat_json(
            messages=[
                {"role": "system", "content": SUMMARIZER_SYSTEM},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.2,
            max_tokens=1024,
        )

        return self._format_summary(article.title, data)

    def _build_prompt(self, article: CleanedArticle) -> str:
        text = article.cleaned_text or article.raw_text
        return f"""Title: {article.title}
Source: {article.source_type}

Content:
{text[:3000]}"""

    @staticmethod
    def _format_summary(title: str, data: dict) -> str:
        parts = [
            f"## {title}",
            f"**Topic**: {data.get('topic', 'N/A')}",
            f"**Methods**: {data.get('methods', 'N/A')}",
            f"**Results**: {data.get('results', 'N/A')}",
            f"**Highlights**: {data.get('highlights', 'N/A')}",
            f"**Risks/Limitations**: {data.get('risks_or_limitations', 'N/A')}",
            "",
            data.get("summary", ""),
        ]
        return "\n\n".join(parts)
