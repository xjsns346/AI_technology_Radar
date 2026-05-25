"""HuggingFace API collector — models + daily papers"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import httpx

from collector.base import BaseCollector
from api.app.schemas.contracts import RawArticle


class HuggingFaceCollector(BaseCollector):
    source_type = "api"

    def __init__(self, source_id: UUID, source_name: str, config: dict[str, Any]):
        self.source_id = source_id
        self.source_name = source_name
        self.config = config
        self.client = httpx.AsyncClient(timeout=30)

    async def fetch(self) -> list[RawArticle]:
        endpoint = self.config.get("endpoint", "")
        params = self.config.get("params", {})

        if "daily_papers" in endpoint:
            return await self._fetch_daily_papers(endpoint, params)
        else:
            return await self._fetch_models(endpoint, params)

    async def _fetch_models(self, endpoint: str, params: dict) -> list[RawArticle]:
        limit = self.config.get("limit", 30)
        resp = await self.client.get(endpoint, params={**params, "limit": limit})
        resp.raise_for_status()
        data = resp.json()

        articles: list[RawArticle] = []
        for model in data[:limit]:
            name = model.get("modelId") or model.get("id", "")
            pipeline_tag = model.get("pipeline_tag", "") or ""
            downloads = model.get("downloads", 0)
            likes = model.get("likes", 0)
            tags = model.get("tags", [])
            articles.append(RawArticle(
                source_id=self.source_id,
                source_type=self.source_type,
                source_name=self.source_name,
                title=name,
                url=f"https://huggingface.co/{name}",
                authors=([model["author"]] if model.get("author") and model["author"] is not None else []),
                published_at=self._parse_date(model.get("lastModified")),
                timestamp_source="api_created_at",
                raw_text=self._build_structured_text(pipeline_tag, downloads, likes, tags),
                summary_raw=pipeline_tag,
                raw_metadata={
                    "downloads": downloads,
                    "likes": likes,
                    "pipeline_tag": pipeline_tag,
                    "tags": tags,
                },
            ))

        return articles

    async def _fetch_daily_papers(self, endpoint: str, params: dict) -> list[RawArticle]:
        resp = await self.client.get(endpoint)
        resp.raise_for_status()
        data = resp.json()

        articles: list[RawArticle] = []
        for paper in data[:self.config.get("limit", 20)]:
            paper_data = paper.get("paper", {}) if isinstance(paper, dict) else {}
            title = paper_data.get("title", "") or paper.get("title", "")
            paper_id = paper_data.get("id", "") or paper.get("id", "")

            articles.append(RawArticle(
                source_id=self.source_id,
                source_type=self.source_type,
                source_name=self.source_name,
                title=title,
                url=f"https://huggingface.co/papers/{paper_id}" if paper_id else paper_data.get("url", ""),
                authors=[a.get("name", "") for a in paper_data.get("authors", [])],
                published_at=datetime.now(timezone.utc),
                timestamp_source="unknown",
                raw_text=paper_data.get("summary", "") or paper.get("summary", ""),
                summary_raw=paper_data.get("summary", "") or paper.get("summary", ""),
                raw_metadata={
                    "paper_id": paper_id,
                    "upvotes": paper.get("upvotes", 0),
                },
            ))

        return articles

    @staticmethod
    def _parse_date(date_str: str | None) -> datetime | None:
        if not date_str:
            return None
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        except ValueError:
            return None

    @staticmethod
    def _build_structured_text(
        pipeline_tag: str, downloads: int, likes: int, tags: list[str]
    ) -> str:
        parts = []
        if pipeline_tag:
            parts.append(f"Task: {pipeline_tag}.")
        parts.append(f"Downloads: {downloads}. Likes: {likes}.")
        if tags:
            parts.append(f"Tags: {', '.join(tags[:10])}.")
        return " ".join(parts)

    async def aclose(self) -> None:
        await self.client.aclose()
