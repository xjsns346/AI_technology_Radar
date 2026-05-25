"""
Module contracts --- 模块间数据传输契约

Data flow (Phase 1 + Phase 2):
  Scheduler → RssFetcher → RssItem
  RssItem → RulesScreen → Phase1RoughScore
  Phase1RoughScore → ScreenedArticle → Scraper → ScrapedContent
  ScrapedContent → UnifiedArticle → Analyzer → Report
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


# ──────────────────────────────────────────────────
# Phase 1: RSS 发现
# ──────────────────────────────────────────────────
class RssItem(BaseModel):
    """RSS 采集原始条目"""
    title: str
    url: str
    source_name: str
    summary: str = ""
    authors: list[str] = Field(default_factory=list)
    published_at: datetime | None = None
    timestamp_source: str = "rss_pubDate"
    tags: list[str] = Field(default_factory=list)
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class RssCollectResult(BaseModel):
    source_name: str
    fetched: int
    new: int
    errors: list[str] = Field(default_factory=list)


# ──────────────────────────────────────────────────
# Phase 1: 规则初筛 + 粗评分
# ──────────────────────────────────────────────────
class Phase1RoughScore(BaseModel):
    """规则初筛通过后，LLM 粗评分结果"""
    article_id: UUID
    category: str = "other"
    keywords: list[str] = Field(default_factory=list)
    rough_score: int = 0        # 0-100
    rough_reason: str = ""


class Phase1ScreenResult(BaseModel):
    total: int
    passed: int
    screened: int               # score >= 70
    candidate: int              # 40 <= score < 70
    discarded: int              # score < 40


# ──────────────────────────────────────────────────
# Phase 2: 正文抓取
# ──────────────────────────────────────────────────
class ScrapedContent(BaseModel):
    """网页/API 抓取的正文内容"""
    article_id: UUID
    content: str
    content_type: str = ""      # paper_abstract | model_card | news_article | repo_readme | link_post
    page_tags: list[str] = Field(default_factory=list)
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


# ──────────────────────────────────────────────────
# Phase 2: 统一解析层输出
# ──────────────────────────────────────────────────
class UnifiedArticle(BaseModel):
    """所有来源归一后的文章对象"""
    article_id: UUID
    source_id: UUID
    source_name: str
    source_type: str

    title: str
    url: str
    authors: list[str] = Field(default_factory=list)

    published_at: datetime | None = None
    fetched_at: datetime | None = None
    timestamp_source: str = "unknown"

    summary: str = ""
    content: str = ""
    content_type: str = ""

    language: str = "en"

    rss_tags: list[str] = Field(default_factory=list)
    page_tags: list[str] = Field(default_factory=list)
    llm_tags: list[str] = Field(default_factory=list)
    final_tags: list[str] = Field(default_factory=list)

    title_zh: str = ""
    summary_zh: str = ""
    content_zh: str = ""

    rough_score: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)


# ──────────────────────────────────────────────────
# Phase 2: Analyzer 结果 (Phase 2 深度分析)
# ──────────────────────────────────────────────────
class CategoryResult(BaseModel):
    category: str
    sub_category: str | None = None
    confidence: float = 0.0
    keywords: list[str] = Field(default_factory=list)
    reasoning: str = ""


class ScoreResult(BaseModel):
    overall: float = 0.0
    technical_novelty: float = 0.0
    engineering_usability: float = 0.0
    lab_fitness: float = 0.0
    community_activity: float = 0.0
    risk_level: str = "medium"
    reasoning: str = ""


class AnalyzedArticle(BaseModel):
    article_id: UUID
    title: str
    url: str
    title_zh: str = ""
    summary: str = ""
    summary_zh: str = ""
    category: CategoryResult
    score: ScoreResult
    final_tags: list[str] = Field(default_factory=list)
    evaluation: dict[str, Any] | None = None

    published_at: datetime | None = None
    source_type: str


class AnalyzeResult(BaseModel):
    total_input: int
    analyzed: int
    skipped: int = 0
    articles: list[AnalyzedArticle] = Field(default_factory=list)


# ──────────────────────────────────────────────────
# Reporter output
# ──────────────────────────────────────────────────
class TopRecommendation(BaseModel):
    article_id: UUID
    title: str
    title_zh: str = ""
    url: str = ""
    score: float
    reason: str
    category: str = ""
    source: str = ""


class ReportContent(BaseModel):
    title: str
    week_start: str
    week_end: str
    summary: str
    highlights: list[TopRecommendation] = Field(default_factory=list)
    category_breakdown: dict[str, int] = Field(default_factory=dict)
    watch_list: list[TopRecommendation] = Field(default_factory=list)
    full_body_md: str = ""


# ──────────────────────────────────────────────────
# Legacy (向后兼容，Phase 1 过渡期间保留)
# ──────────────────────────────────────────────────
class RawArticle(BaseModel):
    """Legacy: 旧版采集器输出，逐步废弃"""
    source_id: UUID
    source_type: str = ""
    source_name: str = ""
    title: str
    url: str
    authors: list[str] = Field(default_factory=list)
    published_at: datetime | None = None
    timestamp_source: str = "unknown"
    raw_text: str = ""
    summary_raw: str = ""
    raw_metadata: dict[str, Any] = Field(default_factory=dict, alias="metadata")


class CollectResult(BaseModel):
    source_id: UUID
    status: str = "success"
    articles: list[RawArticle] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class CleanedArticle(BaseModel):
    """Legacy: 清洗后文章"""
    article_id: UUID
    source_id: UUID
    source_type: str
    title: str
    url: str
    authors: list[str] = Field(default_factory=list)
    published_at: datetime | None = None
    fetched_at: datetime | None = None
    timestamp_source: str = "unknown"
    content_hash: str = ""
    raw_text: str
    cleaned_text: str = ""
    language: str = "en"
    raw_metadata: dict[str, Any] = Field(default_factory=dict, alias="metadata")
    is_new: bool = True


class NormalizeResult(BaseModel):
    total: int
    duplicates: int
    new_articles: list[CleanedArticle] = Field(default_factory=list)
