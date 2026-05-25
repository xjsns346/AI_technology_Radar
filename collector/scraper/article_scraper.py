"""Generic article body scraper — readability-style extraction"""

import re

import httpx
from bs4 import BeautifulSoup

from collector.scraper.base import BaseScraper
from api.app.schemas.contracts import ScrapedContent
from api.app.models.db import Article


class ArticleScraper(BaseScraper):

    def __init__(self):
        self.client = httpx.AsyncClient(timeout=30, follow_redirects=True)

    async def scrape(self, article: Article) -> ScrapedContent | None:
        url = article.url
        if not url or "news.ycombinator.com" in url:
            return None

        try:
            resp = await self.client.get(url, headers={"User-Agent": "TechRadar/0.1"})
            resp.raise_for_status()
        except Exception:
            return None

        soup = BeautifulSoup(resp.text, "html.parser")

        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        body = soup.find("article") or soup.find("main") or soup.find("body")
        text = body.get_text(separator="\n") if body else soup.get_text(separator="\n")
        text = re.sub(r"\n{3,}", "\n\n", text).strip()

        meta_kw = ""
        meta_el = soup.select_one('meta[name="keywords"]')
        if meta_el and meta_el.get("content"):
            meta_kw = meta_el["content"]

        tags = [t.strip().lower() for t in meta_kw.split(",") if t.strip()]

        return ScrapedContent(
            article_id=article.id,
            content=text[:10000],
            content_type="news_article",
            page_tags=tags,
            raw_metadata={"scraped_url": url},
        )

    async def aclose(self) -> None:
        await self.client.aclose()
