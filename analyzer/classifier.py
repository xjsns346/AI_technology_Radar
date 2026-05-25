"""Classifier — LLM 分类 + 关键词提取

输入：CleanedArticle 的标题/摘要
输出：CategoryResult (model | paper | tool | trend | other)
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from api.app.schemas.contracts import CategoryResult, CleanedArticle
    from api.app.services.llm_client import LLMClient

CLASSIFIER_SYSTEM = """You are an AI technology classifier. Analyze the given content and classify it into exactly one category.

Categories:
- model: A new machine learning model, LLM, or AI model (e.g., GPT, Llama, Mistral, diffusion model)
- paper: An academic paper or research publication (ArXiv, conference paper)
- tool: An open-source tool, library, framework, or developer utility
- trend: A technical trend, roadmap, methodology shift, or architectural pattern
- other: None of the above

Return JSON:
{
  "category": "<one of: model, paper, tool, trend, other>",
  "sub_category": "<optional sub-category or null>",
  "confidence": <float 0.0-1.0>,
  "keywords": ["<keyword1>", "<keyword2>", ...],
  "reasoning": "<brief reason for classification>"
}"""


class Classifier:
    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    async def classify(self, article: CleanedArticle) -> CategoryResult:
        from api.app.schemas.contracts import CategoryResult

        user_msg = self._build_prompt(article)

        data = await self.llm.chat_json(
            messages=[
                {"role": "system", "content": CLASSIFIER_SYSTEM},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.1,
            max_tokens=512,
        )

        return CategoryResult(
            category=data.get("category", "other"),
            sub_category=data.get("sub_category"),
            confidence=float(data.get("confidence", 0)),
            keywords=data.get("keywords", []),
            reasoning=data.get("reasoning", ""),
        )

    def _build_prompt(self, article: CleanedArticle) -> str:
        text = article.cleaned_text or article.raw_text
        return f"""Title: {article.title}
Source: {article.source_type}
Text length: {len(text)} chars

Content:
{text[:2000]}"""
