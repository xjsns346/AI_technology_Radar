"""Scorer — LLM 多维度打分

输入：CleanedArticle + 分类结果 + 摘要
输出：ScoreResult (5 维度 0-10 评分)
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from api.app.schemas.contracts import CategoryResult, CleanedArticle, ScoreResult
    from api.app.services.llm_client import LLMClient

SCORER_SYSTEM = """You evaluate AI/tech resources for an enterprise AI Lab. Score on 0-10 scale for each dimension.

Dimensions:
- technical_novelty: How novel, innovative, or groundbreaking is this work? (10 = landmark breakthrough)
- engineering_usability: How ready/usable is this for engineering teams? Consider docs, implementation, deployment ease. (10 = drop-in ready)
- lab_fitness: How relevant is this to an enterprise AI Lab's interests? (10 = directly applicable to our work)
- community_activity: How active/popular is the surrounding community? Consider stars, forks, citations, discussion. (10 = viral/highly cited)
- risk_level: "low" | "medium" | "high" — consider maintenance burden, vendor lock-in, license issues, maturity.

IMPORTANT: If the content you receive is sparse, mark it clearly. Do NOT inflate scores on thin evidence. Be precise and conservative.

SCORING RULES BY SOURCE TYPE (included in the user prompt).

Return JSON:
{
  "technical_novelty": <float 0-10>,
  "engineering_usability": <float 0-10>,
  "lab_fitness": <float 0-10>,
  "community_activity": <float 0-10>,
  "risk_level": "<low | medium | high>",
  "overall": <float 0-10 weighted average>,
  "reasoning": "<2-3 sentences explaining the scores>"
}"""

SOURCE_SCORING_NOTES: dict[str, str] = {
    "arxiv": (
        "CONTEXT: You have a paper ABSTRACT only (not the full paper). "
        "Score based on: title, abstract, authors, field, ArXiv category. "
        "Do NOT assume full paper access — novelty may be limited by abstract quality alone."
    ),
    "huggingface": (
        "CONTEXT: HuggingFace model card or paper. "
        "If body text is empty or only a pipeline_tag, score from structured metadata: "
        "task type, downloads, likes, tags, model card completeness. "
        "Do NOT hallucinate text-level assessment when text is missing."
    ),
    "hackernews": (
        "CONTEXT: Hacker News link-title post. "
        "Score based on: title keyword relevance, HN score/comments count, linked domain authority. "
        "Lack of body text is EXPECTED — do NOT penalize for missing content."
    ),
    "github": (
        "CONTEXT: GitHub repository — you only have repo name + short description. "
        "Score conservatively. A short description does NOT indicate a strong/weak project. "
        "Only raise scores if metadata (stars, topics, language) supports it."
    ),
}


class Scorer:
    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    async def score(
        self,
        article: CleanedArticle,
        category: CategoryResult,
        summary: str,
    ) -> ScoreResult:
        from api.app.schemas.contracts import ScoreResult

        user_msg = self._build_prompt(article, category, summary)

        data = await self.llm.chat_json(
            messages=[
                {"role": "system", "content": SCORER_SYSTEM},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.2,
            max_tokens=512,
        )

        return ScoreResult(
            overall=float(data.get("overall", 0)),
            technical_novelty=float(data.get("technical_novelty", 0)),
            engineering_usability=float(data.get("engineering_usability", 0)),
            lab_fitness=float(data.get("lab_fitness", 0)),
            community_activity=float(data.get("community_activity", 0)),
            risk_level=data.get("risk_level", "medium"),
            reasoning=data.get("reasoning", ""),
        )

    def _build_prompt(
        self,
        article: CleanedArticle,
        category: CategoryResult,
        summary: str,
    ) -> str:
        text = article.cleaned_text or article.raw_text
        source_note = SOURCE_SCORING_NOTES.get(article.source_type, "")

        return f"""{source_note}

Title: {article.title}
Source: {article.source_type}
Category: {category.category} (confidence: {category.confidence:.2f})

Summary:
{summary[:1000]}

Original content (first 1500 chars):
{text[:1500]}"""


# ─────────────────────────────────────────────────────────
# Phase 1 Rough Scorer — 低成本粗评分 (0-100)
# ─────────────────────────────────────────────────────────
ROUGH_SCORER_SYSTEM = """You are a quick AI/tech triage scorer. Give a single rough relevance score 0-100 for an enterprise AI Lab.

Scoring guide:
- 90-100: Landmark breakthrough. Must-read. Directly relevant to AI Lab work.
- 70-89: Important paper, model, or tool. Worth deep analysis.
- 40-69: Interesting but not urgent. Keep in candidate pool.
- 0-39: Low relevance, niche, or noise. Discard.

Be fast and decisive. Return JSON:
{
  "category": "<model | paper | tool | trend | other>",
  "keywords": ["<k1>", "<k2>", ...],
  "rough_score": <int 0-100>,
  "rough_reason": "<1 sentence>"
}"""


class RoughScorer:
    def __init__(self, llm_client):
        self.llm = llm_client

    async def score(self, title: str, summary: str, source_name: str) -> dict:
        user_msg = (
            f"Title: {title}\n"
            f"Source: {source_name}\n"
            f"Summary: {summary[:800]}"
        )
        return await self.llm.chat_json(
            messages=[
                {"role": "system", "content": ROUGH_SCORER_SYSTEM},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.1,
            max_tokens=256,
        )
