"""Hacker News collector — Firebase API + keyword filtering"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import httpx

from collector.base import BaseCollector
from api.app.schemas.contracts import RawArticle


class HackerNewsCollector(BaseCollector):
    source_type = "web"

    def __init__(self, source_id: UUID, source_name: str, config: dict[str, Any]):
        self.source_id = source_id
        self.source_name = source_name
        self.config = config
        self.base_url = config.get("base_url", "https://hacker-news.firebaseio.com/v0")
        self.keywords: list[str] = [k.lower() for k in config.get("keywords", [])]
        self.max_items = config.get("max_items", 30)
        self.client = httpx.AsyncClient(timeout=30)

    async def fetch(self) -> list[RawArticle]:
        top_ids = await self._get_json(f"{self.base_url}/topstories.json")
        if not top_ids:
            return []

        sem = asyncio.Semaphore(10)

        async def fetch_one(item_id: int) -> RawArticle | None:
            async with sem:
                return await self._fetch_item(item_id)

        tasks = [fetch_one(item_id) for item_id in top_ids[:200]]
        results = await asyncio.gather(*tasks)

        articles = [r for r in results if r is not None]
        return articles[: self.max_items]

    async def _fetch_item(self, item_id: int) -> RawArticle | None:
        item = await self._get_json(f"{self.base_url}/item/{item_id}.json")
        if not item or item.get("type") != "story":
            return None

        title = (item.get("title") or "").lower()
        url = item.get("url") or f"https://news.ycombinator.com/item?id={item_id}"

        if self.keywords and not any(k in title for k in self.keywords):
            return None

        published_at = None
        if item.get("time"):
            published_at = datetime.fromtimestamp(item["time"], tz=timezone.utc)

        return RawArticle(
            source_id=self.source_id,
            source_type=self.source_type,
            source_name=self.source_name,
            title=item.get("title", ""),
            url=url,
            authors=[item.get("by", "")],
            published_at=published_at,
            timestamp_source="api_created_at",
            raw_text=item.get("text", "") or "",
            summary_raw=item.get("text", "") or "",
            raw_metadata={
                "score": item.get("score", 0),
                "descendants": item.get("descendants", 0),
                "hn_id": item_id,
            },
        )

    async def _get_json(self, url: str) -> Any:
        try:
            resp = await self.client.get(url)
            resp.raise_for_status()
            return resp.json()
        except Exception:
            return None

    async def aclose(self) -> None:
        await self.client.aclose()
