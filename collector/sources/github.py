"""GitHub Trending collector"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import httpx
from bs4 import BeautifulSoup

from collector.base import BaseCollector
from api.app.schemas.contracts import RawArticle


class GitHubTrendingCollector(BaseCollector):
    source_type = "web"

    def __init__(self, source_id: UUID, source_name: str, config: dict[str, Any]):
        self.source_id = source_id
        self.source_name = source_name
        self.config = config
        self.client = httpx.AsyncClient(timeout=30, follow_redirects=True)

    async def fetch(self) -> list[RawArticle]:
        language = self.config.get("language", "")
        since = self.config.get("since", "weekly")

        url = "https://github.com/trending"
        if language:
            url += f"/{language}"
        params = {"since": since}

        resp = await self.client.get(url, params=params, headers={
            "User-Agent": "TechRadar/0.1",
            "Accept": "text/html",
        })
        resp.raise_for_status()

        return self._parse(resp.text)

    def _parse(self, html: str) -> list[RawArticle]:
        soup = BeautifulSoup(html, "html.parser")
        articles: list[RawArticle] = []
        topics = set(self.config.get("topics", []))
        max_items = self.config.get("max_items", 30)

        for article_box in soup.select("article.Box-row"):
            if len(articles) >= max_items:
                break

            h2 = article_box.select_one("h2 a")
            if not h2:
                continue
            href = h2.get("href", "").strip()
            parts = href.strip("/").split("/")
            if len(parts) < 2:
                continue
            owner, repo = parts[0], parts[1]

            desc_el = article_box.select_one("p")
            description = desc_el.get_text(strip=True) if desc_el else ""

            language_el = article_box.select_one('[itemprop="programmingLanguage"]')
            repo_language = language_el.get_text(strip=True) if language_el else ""

            stars_el = article_box.select_one(f'a[href="/{owner}/{repo}/stargazers"]')
            stars = ""
            if stars_el:
                stars = stars_el.get_text(strip=True).replace(",", "")

            # topic-based filtering
            topic_els = article_box.select("a.topic-tag")
            repo_topics = [t.get_text(strip=True).lower() for t in topic_els]
            if topics and not any(t in repo_topics for t in topics):
                continue

            articles.append(RawArticle(
                source_id=self.source_id,
                source_type=self.source_type,
                source_name=self.source_name,
                title=f"{owner}/{repo}",
                url=f"https://github.com/{owner}/{repo}",
                authors=[owner],
                published_at=None,
                timestamp_source="unknown",
                raw_text=description,
                summary_raw=description,
                raw_metadata={
                    "language": repo_language,
                    "stars": stars,
                    "topics": repo_topics,
                },
            ))

        return articles

    async def aclose(self) -> None:
        await self.client.aclose()
