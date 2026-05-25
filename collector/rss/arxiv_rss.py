"""ArXiv RSS collector — Atom feed via feedparser"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import feedparser
import httpx

from collector.rss.base import BaseRssFetcher
from api.app.schemas.contracts import RssItem


class ArxivRssCollector(BaseRssFetcher):
    source_name = "arxiv-rss"

    def __init__(self, config: dict[str, Any]):
        super().__init__(config)
        self.client = httpx.AsyncClient(timeout=30)

    async def fetch(self) -> list[RssItem]:
        url = self.config.get("rss_url", "")
        if not url:
            return []

        resp = await self.client.get(url, headers={"User-Agent": "TechRadar/0.1"})
        resp.raise_for_status()

        feed = feedparser.parse(resp.text)
        articles: list[RssItem] = []

        for entry in feed.entries:
            title = (entry.get("title") or "").strip()
            link = (entry.get("link") or entry.get("id") or "").strip()
            summary = (entry.get("summary") or entry.get("description") or "").strip()

            authors = []
            if hasattr(entry, "authors"):
                authors = [a.get("name", "") for a in entry.authors]

            published_at = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                try:
                    published_at = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                except Exception:
                    pass

            tags = []
            if hasattr(entry, "tags"):
                tags = [t.get("term", "") for t in entry.tags if t.get("term")]

            articles.append(RssItem(
                title=title,
                url=link,
                source_name=self.config.get("name", self.source_name),
                summary=summary,
                authors=authors,
                published_at=published_at,
                timestamp_source="rss_pubDate",
                tags=tags,
                raw_metadata={"rss_source": url, "entry_id": entry.get("id", "")},
            ))

        return articles

    async def aclose(self) -> None:
        await self.client.aclose()
