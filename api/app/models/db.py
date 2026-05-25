from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# ──────────────────────────────────────────────
# Source — 信息来源配置
# ──────────────────────────────────────────────
class Source(Base):
    __tablename__ = "sources"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)          # rss | api | web
    config: Mapped[dict] = mapped_column(JSONB, default=dict)
    enabled: Mapped[bool] = mapped_column(default=True)
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    articles: Mapped[list[Article]] = relationship(back_populates="source")
    tasks: Mapped[list[ScheduledTask]] = relationship(back_populates="source")


# ──────────────────────────────────────────────
# Article — 采集到的原始/清洗后文章
# ──────────────────────────────────────────────
class Article(Base):
    __tablename__ = "articles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sources.id"), nullable=False)

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    authors: Mapped[list] = mapped_column(JSONB, default=list)

    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    raw_text: Mapped[str] = mapped_column(Text, default="")
    cleaned_text: Mapped[str] = mapped_column(Text, default="")

    language: Mapped[str] = mapped_column(String(10), default="en")
    timestamp_source: Mapped[str] = mapped_column(
        String(30), default="unknown",
        comment="rss_pubDate | api_created_at | html_meta_time | unknown"
    )
    raw_metadata: Mapped[dict] = mapped_column("metadata", JSONB, default=dict)

    # pipeline status
    status: Mapped[str] = mapped_column(
        String(30), default="rss",
        comment="rss | screened | candidate | discarded | fetched | scored | evaluated | archived"
    )
    is_duplicate_of: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    # ── Phase 1 ──
    rough_score: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="0-100 粗评分")

    # ── Phase 2 ──
    summary: Mapped[str] = mapped_column(Text, default="", comment="RSS/列表摘要")
    content: Mapped[str] = mapped_column(Text, default="", comment="抓取后的正文")
    content_type: Mapped[str] = mapped_column(
        String(30), default="",
        comment="paper_abstract | model_card | news_article | repo_readme | link_post"
    )
    rss_tags: Mapped[list] = mapped_column(JSONB, default=list, comment="RSS <category> 原始标签")
    page_tags: Mapped[list] = mapped_column(JSONB, default=list, comment="页面 meta 标签")
    llm_tags: Mapped[list] = mapped_column(JSONB, default=list, comment="LLM 分类输出标签")
    final_tags: Mapped[list] = mapped_column(JSONB, default=list, comment="合并归一后的最终标签")

    # ── 翻译 ──
    title_zh: Mapped[str] = mapped_column(Text, default="", comment="中文标题")
    summary_zh: Mapped[str] = mapped_column(Text, default="", comment="中文摘要")
    content_zh: Mapped[str] = mapped_column(Text, default="", comment="中文正文")

    source: Mapped[Source] = relationship(back_populates="articles", lazy="selectin")
    classification: Mapped[Classification | None] = relationship(back_populates="article", uselist=False)
    score: Mapped[Score | None] = relationship(back_populates="article", uselist=False)


# ──────────────────────────────────────────────
# Classification — 分类结果
# ──────────────────────────────────────────────
class Classification(Base):
    __tablename__ = "classifications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    article_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("articles.id"), unique=True, nullable=False)

    category: Mapped[str] = mapped_column(
        String(50), nullable=False,
        comment="model | paper | tool | trend | other"
    )
    sub_category: Mapped[str | None] = mapped_column(String(100))
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    keywords: Mapped[list] = mapped_column(JSONB, default=list)
    reasoning: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    article: Mapped[Article] = relationship(back_populates="classification")


# ──────────────────────────────────────────────
# Score — 多维度打分
# ──────────────────────────────────────────────
class Score(Base):
    __tablename__ = "scores"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    article_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("articles.id"), unique=True, nullable=False)

    technical_novelty: Mapped[float] = mapped_column(Float, default=0.0)     # 0-10
    engineering_usability: Mapped[float] = mapped_column(Float, default=0.0)
    lab_fitness: Mapped[float] = mapped_column(Float, default=0.0)
    community_activity: Mapped[float] = mapped_column(Float, default=0.0)
    risk_level: Mapped[str] = mapped_column(String(20), default="medium")    # low | medium | high
    overall_score: Mapped[float] = mapped_column(Float, default=0.0)
    reasoning: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    article: Mapped[Article] = relationship(back_populates="score")


# ──────────────────────────────────────────────
# Report — 周报 / 决策简报
# ──────────────────────────────────────────────
class Report(Base):
    __tablename__ = "reports"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    week_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    week_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    type: Mapped[str] = mapped_column(String(20), default="weekly")          # weekly | ad_hoc
    title: Mapped[str] = mapped_column(String(300), default="")
    content_md: Mapped[str] = mapped_column(Text, default="")
    top_recommendations: Mapped[list] = mapped_column(JSONB, default=list)
    article_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="draft")        # draft | final

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ──────────────────────────────────────────────
# ScheduledTask — 调度任务执行记录
# ──────────────────────────────────────────────
class ScheduledTask(Base):
    __tablename__ = "scheduled_tasks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sources.id"), nullable=False)

    status: Mapped[str] = mapped_column(
        String(20), default="running",
        comment="running | success | partial_failure | failure"
    )
    items_fetched: Mapped[int] = mapped_column(Integer, default=0)
    items_new: Mapped[int] = mapped_column(Integer, default=0)
    error_log: Mapped[str | None] = mapped_column(Text)

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    source: Mapped[Source] = relationship(back_populates="tasks")
