"""Reporter — 周报 & 决策简报生成

输入：一周内 AnalyzedArticle 列表（按 overall_score 排序, Top-N）
输出：Markdown 格式周报，存入 Report 表

模板引擎：Jinja2
"""

from __future__ import annotations

import logging
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from jinja2 import Environment, FileSystemLoader
from sqlalchemy import select

from api.app.schemas.contracts import ReportContent, TopRecommendation

if TYPE_CHECKING:
    from api.app.schemas.contracts import AnalyzedArticle
    from api.app.services.llm_client import LLMClient
    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"

REPORTER_SYSTEM = """You are an AI technology analyst writing a weekly intelligence report for an enterprise AI Lab.

Your report should include:
1. An executive summary (2-3 sentences) capturing the most important signal of the week
2. A detailed analysis section covering the top recommendations with context about why each matters

Use clear, professional Chinese where the source is Chinese; otherwise use English. Be concise but substantive."""

REPORT_HIGHLIGHT_COUNT = 5
REPORT_WATCH_COUNT = 10


class Reporter:
    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client
        self.env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)))

    async def generate_weekly(
        self,
        week_start: str,
        week_end: str,
        articles: list[AnalyzedArticle],
        db: AsyncSession | None = None,
    ) -> ReportContent:
        sorted_articles = sorted(articles, key=lambda a: a.score.overall, reverse=True)

        highlights = self._build_recommendations(
            sorted_articles[:REPORT_HIGHLIGHT_COUNT], "highlight"
        )
        watch_list = self._build_recommendations(
            sorted_articles[REPORT_HIGHLIGHT_COUNT:REPORT_WATCH_COUNT], "watch"
        )

        category_breakdown = Counter(
            a.category.category for a in articles if a.category.category != "other"
        )
        category_breakdown["other"] = sum(
            1 for a in articles if a.category.category == "other"
        )

        full_body_md = await self._generate_full_body(sorted_articles, highlights)
        summary = await self._generate_summary(highlights, len(articles))

        title = f"AI 技术情报周报 ({week_start} → {week_end})"

        template = self.env.get_template("weekly.md.j2")
        rendered_md = template.render(
            title=title,
            week_start=week_start,
            week_end=week_end,
            total_articles=len(articles),
            highlights=self._flatten_recs(highlights),
            category_breakdown=dict(category_breakdown),
            watch_list=self._flatten_recs(watch_list),
            full_body_md=full_body_md,
        )

        content = ReportContent(
            title=title,
            week_start=week_start,
            week_end=week_end,
            summary=summary,
            highlights=highlights,
            category_breakdown=dict(category_breakdown),
            watch_list=watch_list,
            full_body_md=rendered_md,
        )

        if db is not None:
            await self._persist(db, content)

        return content

    def _build_recommendations(
        self, articles: list[AnalyzedArticle], tag: str
    ) -> list[TopRecommendation]:
        recs: list[TopRecommendation] = []
        for a in articles:
            reason = a.score.reasoning or f"{a.category.category} — score {a.score.overall:.1f}"
            recs.append(TopRecommendation(
                article_id=a.article_id,
                title=a.title,
                title_zh=a.title_zh,
                url=a.url,
                score=a.score.overall,
                reason=reason,
                category=a.category.category,
                source=a.source_type,
            ))
        return recs

    @staticmethod
    def _flatten_recs(recs: list[TopRecommendation]) -> list[dict]:
        return [
            {
                "title": r.title,
                "title_zh": r.title_zh,
                "url": r.url,
                "score": r.score,
                "reason": r.reason,
                "category": r.category,
                "source": r.source,
            }
            for r in recs
        ]

    async def _generate_summary(
        self, highlights: list[TopRecommendation], total: int
    ) -> str:
        if not highlights:
            return f"本周采集 {total} 篇文章，无重点关注项。"
        top_titles = "\n".join(
            f"- {r.title} (score: {r.score:.1f})" for r in highlights[:3]
        )
        user_msg = f"Total articles this week: {total}\nTop picks:\n{top_titles}"
        resp = await self.llm.chat(
            messages=[
                {"role": "system", "content": REPORTER_SYSTEM},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.3,
            max_tokens=512,
        )
        return resp.strip()

    async def _generate_full_body(
        self,
        sorted_articles: list[AnalyzedArticle],
        highlights: list[TopRecommendation],
    ) -> str:
        items = []
        for a in sorted_articles[:REPORT_HIGHLIGHT_COUNT]:
            zh_line = f"\n> 🇨🇳 {a.title_zh}\n" if a.title_zh else ""
            zh_summary = f"- **中文摘要**: {a.summary_zh[:300]}\n" if a.summary_zh else ""
            items.append(
                f"### {a.title}{zh_line}\n"
                f"- **评分**: {a.score.overall:.1f}/10 | "
                f"**类别**: {a.category.category} | "
                f"**风险**: {a.score.risk_level}\n"
                f"- **摘要**: {a.summary[:300]}\n"
                f"{zh_summary}"
                f"- **链接**: {a.url}\n"
            )
        return "\n".join(items) if items else "本周无重点推荐文章。"

    async def _persist(self, db: AsyncSession, content: ReportContent) -> None:
        from api.app.models.db import Report

        week_start = datetime.fromisoformat(content.week_start).replace(tzinfo=timezone.utc)
        week_end = datetime.fromisoformat(content.week_end).replace(tzinfo=timezone.utc)

        existing = await db.execute(
            select(Report).where(
                Report.week_start == week_start,
                Report.week_end == week_end,
                Report.type == "weekly",
            ).limit(1)
        )
        record = existing.scalar_one_or_none()

        if record:
            record.content_md = content.full_body_md
            record.title = content.title
            record.top_recommendations = self._flatten_recs(content.highlights)
            record.article_count = sum(content.category_breakdown.values())
            record.status = "final"
        else:
            record = Report(
                week_start=week_start,
                week_end=week_end,
                type="weekly",
                title=content.title,
                content_md=content.full_body_md,
                top_recommendations=self._flatten_recs(content.highlights),
                article_count=sum(content.category_breakdown.values()),
                status="final",
            )
            db.add(record)

        await db.commit()
