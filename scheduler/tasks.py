"""Scheduler tasks — 两阶段筛选流水线

Phase 1: RSS 发现 → 规则初筛 → LLM 粗评分 → 分流
Phase 2: 正文抓取 → 深度 LLM 分类+摘要+打分 → 周报

Celery beat 定时触发:
  collect_rss (60 min)
  screen_phase1 (15 min)
  fetch_phase2 (30 min)
  analyze_phase2 (10 min)
  generate_weekly (24 h)
"""

from __future__ import annotations

import asyncio
import logging
import re
import yaml
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

from celery import shared_task
from celery.utils.log import get_task_logger
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from api.app.core.config import get_settings
from api.app.core.database import async_session_factory
from api.app.models.db import Article, Classification, ScheduledTask, Score, Source
from api.app.schemas.contracts import (
    Phase1RoughScore, Phase1ScreenResult,
    AnalyzedArticle, CategoryResult, ScoreResult,
    UnifiedArticle, ScrapedContent,
)
from api.app.services.llm_client import LLMClient
from collector.rss import get_rss_fetcher
from collector.scraper import get_scraper
from analyzer.phase1_rules import load_rules, rules_check
from analyzer.scorer import RoughScorer
from analyzer.classifier import Classifier
from analyzer.summarizer import Summarizer
from analyzer.scorer import Scorer
from reporter.reporter import Reporter

logger = get_task_logger(__name__)
settings = get_settings()
RULES = load_rules()
KW_FLAT = RULES.get("keywords", [])
SCREENED_THRESHOLD = RULES.get("rough_score_screened", 70)
CANDIDATE_THRESHOLD = RULES.get("rough_score_candidate", 40)


# ───────────────────────────────────────────────────────────
# 1. collect_rss
# ───────────────────────────────────────────────────────────
@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def collect_rss(self):
    return asyncio.run(_collect_rss())


async def _collect_rss():
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    results: list[dict] = []

    try:
        async with async_session_factory() as db:
            rss_sources = RULES.get("rss_sources", [])
            for src_cfg in rss_sources:
                if not src_cfg.get("enabled", True):
                    continue

                name = src_cfg["name"]
                fetcher = get_rss_fetcher(name, src_cfg)
                if fetcher is None:
                    results.append({"source": name, "error": "No fetcher registered"})
                    continue

                # ensure source record
                source_id = await _ensure_rss_source(db, name, src_cfg)
                task_log = ScheduledTask(source_id=source_id, status="running")
                db.add(task_log)
                await db.commit()

                try:
                    items = await fetcher.fetch()
                    await fetcher.aclose()

                    new_count = 0
                    for item in items:
                        content_hash = fetcher.compute_hash(item.title, item.url)
                        # dedup
                        exists = await redis.exists(f"dedup:{content_hash}")
                        if not exists:
                            from sqlalchemy import select as sa_select
                            r = await db.execute(sa_select(Article.id).where(Article.content_hash == content_hash).limit(1))
                            if r.scalar_one_or_none():
                                exists = True
                        if exists:
                            continue

                        await redis.setex(f"dedup:{content_hash}", 30 * 86400, "1")

                        article = Article(
                            id=uuid4(),
                            source_id=source_id,
                            title=item.title,
                            url=item.url,
                            authors=item.authors,
                            published_at=item.published_at,
                            content_hash=content_hash,
                            raw_text="",
                            summary=item.summary,
                            language="en",
                            timestamp_source=item.timestamp_source,
                            rss_tags=item.tags,
                            status="rss",
                        )
                        db.add(article)
                        new_count += 1

                    task_log.items_fetched = len(items)
                    task_log.items_new = new_count
                    task_log.status = "success"
                    task_log.completed_at = datetime.now(timezone.utc)
                    results.append({"source": name, "fetched": len(items), "new": new_count})

                except Exception as exc:
                    logger.error("RSS source %s failed: %s", name, exc)
                    task_log.status = "failure"
                    task_log.error_log = str(exc)[:2000]
                    task_log.completed_at = datetime.now(timezone.utc)
                    results.append({"source": name, "error": str(exc)})

                await db.commit()
    finally:
        await redis.aclose()

    logger.info("RSS collection done: %s", results)
    return results


async def _ensure_rss_source(db, name: str, cfg: dict) -> UUID:
    from sqlalchemy import select as sa_select
    result = await db.execute(sa_select(Source).where(Source.name == name).limit(1))
    existing = result.scalar_one_or_none()
    if existing:
        existing.type = "rss"
        existing.config = cfg or {}
    else:
        existing = Source(name=name, type="rss", config=cfg or {})
        db.add(existing)
    await db.flush()
    return existing.id


# ───────────────────────────────────────────────────────────
# 2. screen_phase1 — 规则初筛 + LLM 粗评分
# ───────────────────────────────────────────────────────────
@shared_task(bind=True, max_retries=2, default_retry_delay=300)
def screen_phase1(self):
    return asyncio.run(_screen_phase1())


async def _screen_phase1():
    llm = LLMClient()
    rough_scorer = RoughScorer(llm)

    async with async_session_factory() as db:
        result = await db.execute(
            select(Article)
            .options(selectinload(Article.source))
            .where(Article.status == "rss")
            .limit(50)
        )
        pending = result.scalars().all()

        if not pending:
            return {"total": 0}

        total = len(pending)
        screened, candidate, discarded = 0, 0, 0

        for article in pending:
            # Step 1: 规则初筛
            if not rules_check(article.title, article.language, KW_FLAT):
                article.status = "discarded"
                discarded += 1
                continue

            # Step 2: LLM 粗评分
            try:
                data = await rough_scorer.score(
                    article.title,
                    article.summary or "",
                    article.source.type if article.source else "",
                )

                rough = int(data.get("rough_score", 0))
                article.rough_score = rough
                article.rss_tags = list(set((article.rss_tags or []) + data.get("keywords", [])))

                if rough >= SCREENED_THRESHOLD:
                    article.status = "screened"
                    screened += 1
                elif rough >= CANDIDATE_THRESHOLD:
                    article.status = "candidate"
                    candidate += 1
                else:
                    article.status = "discarded"
                    discarded += 1
            except Exception:
                article.status = "discarded"
                discarded += 1

        await db.commit()

    logger.info("Phase 1: %d total, %d screened, %d candidate, %d discarded",
                total, screened, candidate, discarded)
    return {"total": total, "screened": screened, "candidate": candidate, "discarded": discarded}


# ───────────────────────────────────────────────────────────
# 3. fetch_phase2 — 正文抓取 (仅 screened)
# ───────────────────────────────────────────────────────────
@shared_task(bind=True, max_retries=2, default_retry_delay=300)
def fetch_phase2(self):
    return asyncio.run(_fetch_phase2())


async def _fetch_phase2():
    async with async_session_factory() as db:
        result = await db.execute(
            select(Article)
            .options(selectinload(Article.source))
            .where(Article.status == "screened")
            .limit(10)
        )
        pending = result.scalars().all()

        if not pending:
            return {"fetched": 0}

        fetched = 0
        for article in pending:
            try:
                scraper = get_scraper(article.source.type if article.source else "")
                scraped = await scraper.scrape(article)
                await scraper.aclose()

                if scraped and scraped.content:
                    article.content = scraped.content
                    article.content_type = scraped.content_type
                    article.page_tags = list(set((article.page_tags or []) + scraped.page_tags))
                    article.raw_metadata = {**(article.raw_metadata or {}), **scraped.raw_metadata}

                article.status = "fetched"
                fetched += 1
            except Exception as exc:
                logger.error("Scrape failed %s: %s", article.title[:60], exc)
                article.status = "fetched"
                fetched += 1

        await db.commit()

    logger.info("Phase 2 fetch: %d articles", fetched)
    return {"fetched": fetched}


# ───────────────────────────────────────────────────────────
# 4. analyze_phase2 — 深度 LLM 分析 (fetched)
# ───────────────────────────────────────────────────────────
@shared_task(bind=True, max_retries=2, default_retry_delay=600)
def analyze_phase2(self):
    return asyncio.run(_analyze_phase2())


async def _analyze_phase2():
    llm = LLMClient()
    classifier = Classifier(llm)
    summarizer = Summarizer(llm)
    scorer = Scorer(llm)

    async with async_session_factory() as db:
        result = await db.execute(
            select(Article)
            .options(selectinload(Article.source))
            .where(Article.status == "fetched")
            .limit(10)
        )
        pending = result.scalars().all()

        if not pending:
            return {"analyzed": 0}

        analyzed = 0
        for article in pending:
            try:
                text = article.content or article.summary or article.raw_text or ""
                from collector.base import BaseCollector

                # Build CleanedArticle for existing analyzer interface
                from api.app.schemas.contracts import CleanedArticle
                cleaned = CleanedArticle(
                    article_id=article.id,
                    source_id=article.source_id,
                    source_type=article.source.type if article.source else "",
                    title=article.title,
                    url=article.url,
                    authors=article.authors or [],
                    published_at=article.published_at,
                    fetched_at=article.fetched_at or datetime.now(timezone.utc),
                    timestamp_source=article.timestamp_source,
                    content_hash=article.content_hash,
                    raw_text=text,
                    cleaned_text=text,
                    language=article.language,
                    raw_metadata=article.raw_metadata or {},
                    is_new=True,
                )

                cat_result = await classifier.classify(cleaned)
                summary_text = await summarizer.summarize(cleaned)
                score_result = await scorer.score(cleaned, cat_result, summary_text)

                # final_tags
                llm_kw = cat_result.keywords or []
                rss_tags = article.rss_tags or []
                page_tags = article.page_tags or []

                final = _build_final_tags(llm_kw, rss_tags, page_tags)

                article.status = "evaluated"
                article.llm_tags = llm_kw
                article.final_tags = final

                cls_model = Classification(
                    article_id=article.id,
                    category=cat_result.category,
                    sub_category=cat_result.sub_category,
                    confidence=cat_result.confidence,
                    keywords=llm_kw,
                    reasoning=cat_result.reasoning,
                )
                db.add(cls_model)

                score_model = Score(
                    article_id=article.id,
                    technical_novelty=score_result.technical_novelty,
                    engineering_usability=score_result.engineering_usability,
                    lab_fitness=score_result.lab_fitness,
                    community_activity=score_result.community_activity,
                    risk_level=score_result.risk_level,
                    overall_score=score_result.overall,
                    reasoning=score_result.reasoning,
                )
                db.add(score_model)

                # translate EN → 中文
                if article.language == "en" and (article.title or article.content):
                    try:
                        from translator.translator import Translator
                        t = Translator(llm)
                        zh = await t.translate(
                            title=article.title,
                            summary=article.summary or "",
                            content=article.content[:3000],
                        )
                        article.title_zh = zh.get("title_zh", "") or ""
                        article.summary_zh = zh.get("summary_zh", "") or ""
                        article.content_zh = zh.get("content_zh", "") or ""
                    except Exception:
                        pass

                analyzed += 1
            except Exception as exc:
                logger.error("Phase 2 analyze failed %s: %s", article.title[:60], exc)

        await db.commit()

    logger.info("Phase 2 analyze: %d articles", analyzed)
    return {"analyzed": analyzed}


def _build_final_tags(llm_tags: list[str], rss_tags: list[str], page_tags: list[str]) -> list[str]:
    seen = set()
    result: list[str] = []

    for tag in llm_tags:
        t = tag.lower().strip()
        if t and t not in seen:
            seen.add(t)
            result.append(t)

    for tag in rss_tags + page_tags:
        t = tag.lower().strip()
        if t and t not in seen:
            seen.add(t)
            result.append(t)

    if len(result) > 8:
        result = result[:8]
    return result


# ───────────────────────────────────────────────────────────
# 5. generate_weekly — 周报 (不变)
# ───────────────────────────────────────────────────────────
@shared_task
def generate_weekly():
    return asyncio.run(_generate_weekly_report())


async def _generate_weekly_report():
    llm = LLMClient()
    reporter = Reporter(llm)

    now = datetime.now(timezone.utc)
    week_end = now
    week_start = week_end - timedelta(days=7)

    async with async_session_factory() as db:
        result = await db.execute(
            select(Article)
            .options(selectinload(Article.source))
            .where(
                Article.status == "evaluated",
                Article.fetched_at >= week_start,
                Article.fetched_at < week_end,
            )
        )
        articles = result.scalars().all()

        analyzed_list: list[AnalyzedArticle] = []
        for a in articles:
            cls_r = await db.execute(select(Classification).where(Classification.article_id == a.id))
            cls = cls_r.scalar_one_or_none()
            score_r = await db.execute(select(Score).where(Score.article_id == a.id))
            score = score_r.scalar_one_or_none()
            if cls is None or score is None:
                continue

            analyzed_list.append(AnalyzedArticle(
                article_id=a.id,
                title=a.title,
                url=a.url,
                title_zh=a.title_zh or "",
                summary=cls.reasoning or "",
                summary_zh=a.summary_zh or "",
                category=CategoryResult(
                    category=cls.category, sub_category=cls.sub_category,
                    confidence=cls.confidence, keywords=cls.keywords,
                    reasoning=cls.reasoning,
                ),
                score=ScoreResult(
                    overall=score.overall_score,
                    technical_novelty=score.technical_novelty,
                    engineering_usability=score.engineering_usability,
                    lab_fitness=score.lab_fitness,
                    community_activity=score.community_activity,
                    risk_level=score.risk_level, reasoning=score.reasoning,
                ),
                final_tags=a.final_tags or [],
                published_at=a.published_at,
                source_type=a.source.type if a.source else "",
            ))

        content = await reporter.generate_weekly(
            week_start=week_start.strftime("%Y-%m-%d"),
            week_end=week_end.strftime("%Y-%m-%d"),
            articles=analyzed_list,
            db=db,
        )

    return {"report": content.title, "articles": len(analyzed_list)}
