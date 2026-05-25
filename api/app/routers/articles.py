"""Article routes — 文章 CRUD / 查询 / 搜索"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from api.app.core.database import get_session
from api.app.models.db import Article, Classification, Score, Source

router = APIRouter(prefix="/articles", tags=["articles"])


class ArticleListItem(BaseModel):
    id: UUID
    title: str
    title_zh: str = ""
    url: str
    source_name: str
    source_type: str
    status: str
    language: str
    published_at: Optional[datetime] = None
    fetched_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ArticleListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[ArticleListItem]


class ArticleDetailResponse(BaseModel):
    id: UUID
    title: str
    title_zh: str = ""
    url: str
    authors: list
    source_name: str
    source_type: str
    status: str
    language: str
    published_at: Optional[datetime] = None
    fetched_at: Optional[datetime] = None
    content_hash: str
    raw_text: str
    cleaned_text: str
    title_zh: str = ""
    summary_zh: str = ""
    content_zh: str = ""
    raw_metadata: dict
    classification: Optional[dict] = None
    score: Optional[dict] = None

    class Config:
        from_attributes = True


@router.get("", response_model=ArticleListResponse)
async def list_articles(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None, description="raw | cleaned | classified | scored | evaluated"),
    source_id: Optional[UUID] = None,
    category: Optional[str] = Query(None, description="model | paper | tool | trend"),
    search: Optional[str] = Query(None, description="Search in title"),
    db: AsyncSession = Depends(get_session),
):
    query = select(Article).options(
        *(Article.__mapper__.relationships.keys()) if False else ()
    )

    if status:
        query = query.where(Article.status == status)
    if source_id:
        query = query.where(Article.source_id == source_id)
    if search:
        query = query.where(Article.title.ilike(f"%{search}%"))
    if category:
        query = query.where(
            Article.id.in_(
                select(Classification.article_id).where(Classification.category == category)
            )
        )

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    query = query.order_by(desc(Article.fetched_at)).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    articles = result.scalars().all()

    items = []
    for a in articles:
        source_name = ""
        source_type = ""
        if a.source:
            source_name = a.source.name or ""
            source_type = a.source.type or ""
        items.append(ArticleListItem(
            id=a.id,
            title=a.title,
            title_zh=a.title_zh or "",
            url=a.url,
            source_name=source_name,
            source_type=source_type,
            status=a.status,
            language=a.language,
            published_at=a.published_at,
            fetched_at=a.fetched_at,
        ))

    return ArticleListResponse(total=total, page=page, page_size=page_size, items=items)


@router.get("/{article_id}", response_model=ArticleDetailResponse)
async def get_article(article_id: UUID, db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(Article).where(Article.id == article_id))
    article = result.scalar_one_or_none()
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")

    cls_result = await db.execute(
        select(Classification).where(Classification.article_id == article_id)
    )
    cls_model = cls_result.scalar_one_or_none()
    classification = None
    if cls_model:
        classification = {
            "category": cls_model.category,
            "sub_category": cls_model.sub_category,
            "confidence": cls_model.confidence,
            "keywords": cls_model.keywords,
            "reasoning": cls_model.reasoning,
        }

    score_result = await db.execute(
        select(Score).where(Score.article_id == article_id)
    )
    score_model = score_result.scalar_one_or_none()
    score = None
    if score_model:
        score = {
            "overall": score_model.overall_score,
            "technical_novelty": score_model.technical_novelty,
            "engineering_usability": score_model.engineering_usability,
            "lab_fitness": score_model.lab_fitness,
            "community_activity": score_model.community_activity,
            "risk_level": score_model.risk_level,
            "reasoning": score_model.reasoning,
        }

    source_name = article.source.name if article.source else ""
    source_type = article.source.type if article.source else ""

    return ArticleDetailResponse(
        id=article.id,
        title=article.title,
        title_zh=article.title_zh or "",
        url=article.url,
        authors=article.authors or [],
        source_name=source_name,
        source_type=source_type,
        status=article.status,
        language=article.language,
        published_at=article.published_at,
        fetched_at=article.fetched_at,
        content_hash=article.content_hash,
        raw_text=article.raw_text,
        cleaned_text=article.cleaned_text,
        summary_zh=article.summary_zh or "",
        content_zh=article.content_zh or "",
        raw_metadata=article.raw_metadata,
        classification=classification,
        score=score,
    )
