"""Hacker News RSS collector"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import feedparser
import httpx

from collector.rss.base import BaseRssFetcher
from api.app.schemas.contracts import RssItem


class HnRssCollector(BaseRssFetcher):
    source_name = "hn-rss"

    def __init__(self, config: dict[str, Any]):
        super().__init__(config)
        self.keywords: list[str] = [k.lower() for k in config.get("keywords", [])]
        self.client = httpx.AsyncClient(timeout=30)

    async def fetch(self) -> list[RssItem]:
        url = self.config.get("rss_url", "https://news.ycombinator.com/rss")
        resp = await self.client.get(url, headers={"User-Agent": "TechRadar/0.1"})
        resp.raise_for_status()

        feed = feedparser.parse(resp.text)
        articles: list[RssItem] = []

        for entry in feed.entries:
            title = (entry.get("title") or "").strip()
            title_lower = title.lower()

            if self.keywords and not any(k in title_lower for k in self.keywords):
                continue

            link = (entry.get("link") or "").strip()
            summary = (entry.get("summary") or entry.get("description") or "").strip()
            published_at = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                try:
                    published_at = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                except Exception:
                    pass

            articles.append(RssItem(
                title=title,
                url=link,
                source_name=self.config.get("name", self.source_name),
                summary=summary,
                published_at=published_at,
                timestamp_source="rss_pubDate",
                tags=["hn"],
                raw_metadata={
                    "rss_source": url,
                    "hn_link": entry.get("link", ""),
                },
            ))

        return articles

    async def aclose(self) -> None:
        await self.client.aclose()
