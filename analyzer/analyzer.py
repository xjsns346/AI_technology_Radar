"""Analyzer — 分类 / 摘要 / 打分

核心流程：
  1. Classifier:  判断类别（model | paper | tool | trend）
  2. Summarizer:  结构化摘要（主题/方法/效果/亮点/风险）
  3. Scorer:      多维度打分（0-10）
  4. Evaluator:   工程价值深度评测（MVP 暂缓）
"""

from __future__ import annotations

import asyncio
import logging

from api.app.schemas.contracts import AnalyzedArticle, AnalyzeResult, CleanedArticle
from api.app.services.llm_client import LLMClient
from analyzer.classifier import Classifier
from analyzer.summarizer import Summarizer
from analyzer.scorer import Scorer

logger = logging.getLogger(__name__)


class Analyzer:
    def __init__(self, llm_client: LLMClient):
        self.classifier = Classifier(llm_client)
        self.summarizer = Summarizer(llm_client)
        self.scorer = Scorer(llm_client)

    async def analyze(self, article: CleanedArticle) -> AnalyzedArticle:
        category = await self.classifier.classify(article)
        summary = await self.summarizer.summarize(article)
        score = await self.scorer.score(article, category, summary)

        return AnalyzedArticle(
            article_id=article.article_id,
            title=article.title,
            url=article.url,
            summary=summary,
            category=category,
            score=score,
            evaluation=None,
            published_at=article.published_at,
            source_type=article.source_type,
        )

    async def analyze_batch(
        self,
        articles: list[CleanedArticle],
        concurrency: int = 3,
        skip_on_error: bool = True,
    ) -> AnalyzeResult:
        """批量分析，支持并发控制和错误隔离"""
        sem = asyncio.Semaphore(concurrency)

        async def process_one(art: CleanedArticle) -> AnalyzedArticle | None:
            async with sem:
                try:
                    return await self.analyze(art)
                except Exception:
                    if skip_on_error:
                        logger.warning(
                            "Analyze failed for %s (%s), skipping",
                            art.title[:60],
                            art.article_id,
                        )
                        return None
                    raise

        tasks = [process_one(a) for a in articles]
        results = await asyncio.gather(*tasks)

        analyzed = [r for r in results if r is not None]
        return AnalyzeResult(
            total_input=len(articles),
            analyzed=len(analyzed),
            skipped=len(articles) - len(analyzed),
            articles=analyzed,
        )
