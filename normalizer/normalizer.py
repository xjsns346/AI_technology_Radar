"""Normalizer — 清洗 + 精确去重

流程：
  1. 文本清洗（HTML 标签、多余空白、emoji 统一）
  2. 精确去重：
     - Redis 热查重（最近 N 天）
     - PostgreSQL 兜底查重
  3. 标记 is_new → 非重复内容流入 Analyzer
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from api.app.schemas.contracts import CleanedArticle, NormalizeResult, RawArticle


class TextCleaner:
    @staticmethod
    def clean(raw: str) -> str:
        import re
        from bs4 import BeautifulSoup

        text = raw or ""
        text = BeautifulSoup(text, "html.parser").get_text(separator=" ")
        text = re.sub(r"\s+", " ", text).strip()
        return text


class ExactDedup:
    def __init__(self, redis_client, db_session):
        self.redis = redis_client
        self.db = db_session
        self.ttl_days = 30

    async def is_duplicate(self, content_hash: str) -> bool:
        if await self.redis.exists(f"dedup:{content_hash}"):
            return True
        from api.app.models.db import Article
        from sqlalchemy import select
        result = await self.db.execute(
            select(Article.id).where(Article.content_hash == content_hash).limit(1)
        )
        return result.scalar_one_or_none() is not None

    async def mark_seen(self, content_hash: str) -> None:
        await self.redis.setex(f"dedup:{content_hash}", self.ttl_days * 86400, "1")


class Normalizer:
    def __init__(self, redis_client, db_session):
        self.cleaner = TextCleaner()
        self.dedup = ExactDedup(redis_client, db_session)
        self.db = db_session

    async def process(self, articles: list[RawArticle]) -> NormalizeResult:
        """入口：批量清洗 + 去重，返回 NormalizeResult"""
        from api.app.schemas.contracts import CleanedArticle, NormalizeResult

        total = len(articles)
        duplicates = 0
        new_articles: list[CleanedArticle] = []

        for raw in articles:
            content_hash = self._compute_hash(raw.title, raw.url)

            if await self.dedup.is_duplicate(content_hash):
                duplicates += 1
                continue

            await self.dedup.mark_seen(content_hash)

            cleaned = CleanedArticle(
                article_id=uuid.uuid4(),
                source_id=raw.source_id,
                source_type=raw.source_type,
                title=self.cleaner.clean(raw.title),
                url=raw.url,
                authors=raw.authors,
                published_at=raw.published_at,
                fetched_at=datetime.now(timezone.utc),
                timestamp_source=raw.timestamp_source,
                content_hash=content_hash,
                raw_text=raw.raw_text,
                cleaned_text=self.cleaner.clean(raw.raw_text + " " + raw.summary_raw),
                language=self._detect_language(raw.title),
                raw_metadata=raw.raw_metadata,
                is_new=True,
            )
            new_articles.append(cleaned)

        return NormalizeResult(total=total, duplicates=duplicates, new_articles=new_articles)

    @staticmethod
    def _compute_hash(title: str, url: str) -> str:
        return hashlib.sha256(f"{title}|{url}".encode()).hexdigest()

    @staticmethod
    def _detect_language(text: str) -> str:
        # 简单启发式：CJK 字符 > 30% 判定为中文
        cjk_count = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
        return "zh" if len(text) > 0 and cjk_count / len(text) > 0.3 else "en"
