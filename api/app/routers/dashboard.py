"""Dashboard routes — 概览统计 + Top 推荐"""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from api.app.core.database import get_session
from api.app.models.db import Article, Classification, Score

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


class DashboardStatsResponse(BaseModel):
    week_start: str
    week_end: str
    total_collected: int
    total_scored: int
    top_recommendations: list[dict]
    category_breakdown: dict[str, int]


@router.get("/stats", response_model=DashboardStatsResponse)
async def get_stats(db: AsyncSession = Depends(get_session)):
    now = datetime.now(timezone.utc)
    week_end = now
    week_start = week_end - timedelta(days=7)

    collected_q = (
        select(func.count())
        .select_from(Article)
        .where(Article.fetched_at >= week_start, Article.fetched_at < week_end)
    )
    total_collected = (await db.execute(collected_q)).scalar() or 0

    scored_q = (
        select(func.count())
        .select_from(Article)
        .where(
            Article.status.in_(["scored", "evaluated"]),
            Article.fetched_at >= week_start,
            Article.fetched_at < week_end,
        )
    )
    total_scored = (await db.execute(scored_q)).scalar() or 0

    # category breakdown
    cat_q = (
        select(Classification.category, func.count())
        .join(Article, Classification.article_id == Article.id)
        .where(Article.fetched_at >= week_start, Article.fetched_at < week_end)
        .group_by(Classification.category)
    )
    cat_result = await db.execute(cat_q)
    category_breakdown = {row[0]: row[1] for row in cat_result}

    # top recommendations
    top_q = (
        select(Article, Score)
        .join(Score, Article.id == Score.article_id)
        .where(Article.fetched_at >= week_start, Article.fetched_at < week_end)
        .order_by(Score.overall_score.desc())
        .limit(5)
    )
    top_result = await db.execute(top_q)
    top_rows = top_result.all()

    top_recommendations = []
    for article, score in top_rows:
        top_recommendations.append({
            "article_id": str(article.id),
            "title": article.title,
            "url": article.url,
            "overall_score": score.overall_score,
            "risk_level": score.risk_level,
            "reasoning": score.reasoning[:200] if score.reasoning else "",
        })

    return DashboardStatsResponse(
        week_start=week_start.strftime("%Y-%m-%d"),
        week_end=week_end.strftime("%Y-%m-%d"),
        total_collected=total_collected,
        total_scored=total_scored,
        top_recommendations=top_recommendations,
        category_breakdown=category_breakdown,
    )
