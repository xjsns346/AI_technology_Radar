"""ArXiv abstract page scraper"""

import re

import httpx
from bs4 import BeautifulSoup

from collector.scraper.base import BaseScraper
from api.app.schemas.contracts import ScrapedContent
from api.app.models.db import Article


class ArxivScraper(BaseScraper):

    def __init__(self):
        self.client = httpx.AsyncClient(timeout=30)

    async def scrape(self, article: Article) -> ScrapedContent | None:
        arxiv_id = article.raw_metadata.get("arxiv_id") if article.raw_metadata else None
        if not arxiv_id and "arxiv.org" in article.url:
            arxiv_id = article.url.split("/")[-1].replace("v1", "").replace("v2", "")

        if not arxiv_id:
            return None

        abs_url = f"https://arxiv.org/abs/{arxiv_id}"
        resp = await self.client.get(abs_url, headers={"User-Agent": "TechRadar/0.1"})
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        abstract_el = soup.select_one("blockquote.abstract")
        content = abstract_el.get_text(strip=True) if abstract_el else ""

        subject_els = soup.select("td.tablecell.subjects")
        subjects = []
        if subject_els:
            subjects = [s.strip() for s in subject_els[0].get_text().split(";")]

        return ScrapedContent(
            article_id=article.id,
            content=content,
            content_type="paper_abstract",
            page_tags=subjects,
            raw_metadata={"abs_url": abs_url},
        )

    async def aclose(self) -> None:
        await self.client.aclose()
