"""ArXiv API collector"""

from __future__ import annotations

import asyncio
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import httpx

from collector.base import BaseCollector
from api.app.schemas.contracts import RawArticle

ARXIV_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


class ArxivCollector(BaseCollector):
    source_type = "api"

    def __init__(self, source_id: UUID, source_name: str, config: dict[str, Any]):
        self.source_id = source_id
        self.source_name = source_name
        self.config = config
        self.client = httpx.AsyncClient(timeout=30)

    async def fetch(self) -> list[RawArticle]:
        params = {
            "search_query": self.config.get("query", "cat:cs.*"),
            "start": 0,
            "max_results": self.config.get("max_results", 30),
            "sortBy": self.config.get("sort_by", "submittedDate"),
            "sortOrder": self.config.get("sort_order", "descending"),
        }
        resp = await self.client.get(
            self.config.get("endpoint", "https://export.arxiv.org/api/query"),
            params=params,
            headers={"User-Agent": "TechRadar/0.1"},
        )
        resp.raise_for_status()
        return self._parse(resp.text)

    def _parse(self, xml_text: str) -> list[RawArticle]:
        root = ET.fromstring(xml_text)
        articles: list[RawArticle] = []

        for entry in root.findall("atom:entry", ARXIV_NS):
            title_el = entry.find("atom:title", ARXIV_NS)
            title = title_el.text.strip().replace("\n", " ") if title_el is not None and title_el.text else ""

            url_el = entry.find("atom:id", ARXIV_NS)
            url = url_el.text.strip() if url_el is not None and url_el.text else ""

            summary_el = entry.find("atom:summary", ARXIV_NS)
            summary = summary_el.text.strip() if summary_el is not None and summary_el.text else ""

            published_el = entry.find("atom:published", ARXIV_NS)
            published_at = None
            if published_el is not None and published_el.text:
                try:
                    published_at = datetime.fromisoformat(published_el.text.replace("Z", "+00:00"))
                except ValueError:
                    pass

            authors = [
                author.find("atom:name", ARXIV_NS).text.strip()
                for author in entry.findall("atom:author", ARXIV_NS)
                if author.find("atom:name", ARXIV_NS) is not None
            ]

            articles.append(RawArticle(
                source_id=self.source_id,
                source_type=self.source_type,
                source_name=self.source_name,
                title=title,
                url=url,
                authors=authors,
                published_at=published_at,
                timestamp_source="rss_pubDate",
                raw_text=summary,
                summary_raw=summary,
                raw_metadata={"arxiv_id": url.split("/")[-1] if url else ""},
            ))

        return articles

    async def aclose(self) -> None:
        await self.client.aclose()
