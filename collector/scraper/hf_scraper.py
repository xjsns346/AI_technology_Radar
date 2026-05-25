"""HuggingFace model card scraper"""

import httpx

from collector.scraper.base import BaseScraper
from api.app.schemas.contracts import ScrapedContent
from api.app.models.db import Article


class HuggingFaceScraper(BaseScraper):

    def __init__(self):
        self.client = httpx.AsyncClient(timeout=30)

    async def scrape(self, article: Article) -> ScrapedContent | None:
        model_id = article.raw_metadata.get("modelId") if article.raw_metadata else None
        if not model_id and article.url:
            model_id = article.url.split("huggingface.co/")[-1]

        if not model_id:
            return None

        resp = await self.client.get(
            f"https://huggingface.co/api/models/{model_id}",
            headers={"User-Agent": "TechRadar/0.1"},
        )
        resp.raise_for_status()
        data = resp.json()

        card = data.get("card", "") or data.get("model_card", "") or ""
        tags = data.get("tags", [])
        pipeline_tag = data.get("pipeline_tag", "")
        if pipeline_tag:
            tags.append(pipeline_tag)

        metadata = {
            "downloads": data.get("downloads", 0),
            "likes": data.get("likes", 0),
            "pipeline_tag": pipeline_tag,
            "library_name": data.get("library_name", ""),
        }

        return ScrapedContent(
            article_id=article.id,
            content=str(card)[:5000],
            content_type="model_card",
            page_tags=tags,
            raw_metadata=metadata,
        )

    async def aclose(self) -> None:
        await self.client.aclose()
